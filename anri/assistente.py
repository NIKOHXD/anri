"""Il motore di Anri: collega microfono, udito, cervello, voce e memoria.

Non sa nulla di COME viene mostrato (terminale o finestra): comunica tutto con
degli "eventi", cioè chiamando la funzione `on_evento(tipo, testo)` ricevuta
all'inizio. Il terminale li stampa, la finestra li disegna. È il pattern
"observer": lo stesso motore può avere interfacce diverse senza cambiare.
"""

import threading
from collections.abc import Callable
from typing import Any

import numpy as np
import ollama

from anri import config
from anri.attivazione import estrai_comando, vuole_uscire
from anri.brain import Brain
from anri.microfono import ascolta_frase, calibra_soglia
from anri.pulizia import dividi_in_frasi, pulisci_per_voce, togli_emoji
from anri.udito import Udito
from anri.voce import Voce

# --- Tipi di evento ---
STATO = "stato"  # testo: uno degli stati qui sotto
TU = "tu"  # testo: quello che ha detto o scritto l'utente
IGNORATO = "ignorato"  # testo: una frase sentita ma non rivolta ad Anri
ANRI = "anri"  # testo: una frase della risposta (arrivano una alla volta)
FINE_RISPOSTA = "fine_risposta"  # la risposta è finita
INTERROTTA = "interrotta"  # l'utente ha interrotto Anri mentre parlava
STRUMENTO = "strumento"  # testo: lo strumento usato, es. "meteo(citta='Roma')"
RICORDI = "ricordi"  # testo: i nuovi ricordi salvati a fine conversazione
ERRORE = "errore"  # testo: cosa è andato storto

# --- Stati ---
CARICAMENTO = "caricamento"
CALIBRAZIONE = "calibrazione"
IN_ATTESA = "in attesa"  # aspetta di sentire "Anri"
CONVERSAZIONE = "conversazione"  # ascolta anche senza nome
PENSA = "pensa"
PARLA = "parla"
IN_PAUSA = "in pausa"  # microfono spento dall'utente
SPENTA = "spenta"

OnEvento = Callable[[str, str], None]


class Assistente:
    """Anri completa. Uso tipico: `carica()`, poi `ciclo_vocale()` in un thread."""

    def __init__(
        self,
        on_evento: OnEvento,
        crea_brain: Callable[..., Brain] = Brain,
        crea_udito: Callable[[], Udito] = Udito,
        crea_voce: Callable[[], Voce] = Voce,
    ) -> None:
        # I "crea_..." permettono ai test di passare componenti finti
        # (dependency injection): il motore non sa se sono veri o no
        self._on_evento = on_evento
        self._crea_brain, self._crea_udito, self._crea_voce = crea_brain, crea_udito, crea_voce
        self.voce_attiva = True  # se False, risponde solo per iscritto
        self._fermo = threading.Event()  # impostato quando Anri deve spegnersi
        self._in_pausa = threading.Event()  # impostato quando il microfono è spento
        # Cervello e voce non possono servire due richieste insieme (voce + tastiera)
        self._lock = threading.Lock()
        self._thread_ricordi: threading.Thread | None = None

    # --- Avvio e spegnimento ---

    def carica(self) -> None:
        """Carica i modelli e misura il rumore di fondo (qualche secondo)."""
        self._evento(STATO, CARICAMENTO)
        self.brain = self._crea_brain(on_tool_call=self._strumento_usato)
        self.udito = self._crea_udito()
        self.voce = self._crea_voce()
        self._evento(STATO, CALIBRAZIONE)
        self.soglia = calibra_soglia()

    def ferma(self) -> None:
        """Chiede ad Anri di spegnersi (si può chiamare da qualsiasi thread)."""
        self._fermo.set()

    def chiudi(self) -> None:
        """Salva i ricordi della conversazione in corso: da chiamare prima di uscire."""
        self.ferma()
        if self._thread_ricordi:
            self._thread_ricordi.join()
        self._estrai_ricordi()
        self._evento(STATO, SPENTA)

    def imposta_pausa(self, pausa: bool) -> None:
        """Spegne (True) o riaccende (False) il microfono."""
        if pausa:
            self._in_pausa.set()
        else:
            self._in_pausa.clear()

    # --- Il ciclo principale ---

    def ciclo_vocale(self) -> None:
        """Ascolta, capisce e risponde, finché non viene fermata o le dici "Anri, esci".

        È una macchina a stati con due stati principali:
          IN_ATTESA: risponde solo alle frasi che iniziano con "Anri"
          CONVERSAZIONE: risponde a tutto, finché non stai zitto per qualche secondo
        """
        in_conversazione = False
        interruzione: np.ndarray | None = None  # inizio di una tua frase che ha zittito Anri

        while not self._fermo.is_set():
            if self._in_pausa.is_set():
                self._evento(STATO, IN_PAUSA)
                while self._in_pausa.is_set() and not self._fermo.is_set():
                    self._fermo.wait(0.1)
                in_conversazione = False
                continue

            self._evento(STATO, CONVERSAZIONE if in_conversazione else IN_ATTESA)
            audio = ascolta_frase(
                self.soglia,
                config.FINESTRA_CONVERSAZIONE if in_conversazione else None,
                inizio=interruzione,
                interrompi=lambda: self._fermo.is_set() or self._in_pausa.is_set(),
            )
            interruzione = None
            testo = self.udito.trascrivi(audio) if len(audio) else ""

            if not testo:
                # La conversazione finisce solo per vero silenzio (audio vuoto: nessuno ha
                # iniziato a parlare entro la finestra). Un rumore in cui Whisper non trova
                # parole (audio pieno, testo vuoto) non deve chiuderla.
                if in_conversazione and not len(audio) and not self._in_pausa.is_set():
                    in_conversazione = False
                    self._estrai_ricordi_in_background()
                continue

            comando = estrai_comando(testo)
            if comando is None:
                if not in_conversazione:
                    self._evento(IGNORATO, testo)
                    continue
                comando = testo  # in conversazione il nome non serve

            self._evento(TU, testo)

            if not comando:  # hai detto solo "Anri"
                with self._lock:
                    self._evento(STATO, PARLA)
                    self.voce.parla("Dimmi.")
                in_conversazione = True
                continue

            if vuole_uscire(comando):
                with self._lock:
                    self.voce.parla("Ciao!")
                break

            interruzione = self.rispondi(comando, ascolta_mentre_parla=True)
            in_conversazione = True

        self.chiudi()

    # --- Rispondere ---

    def scrivi(self, testo: str) -> None:
        """Un messaggio scritto invece che detto (dalla finestra). Bloccante."""
        if testo.strip():
            self._evento(TU, testo)
            self.rispondi(testo, ascolta_mentre_parla=False)

    def rispondi(self, comando: str, ascolta_mentre_parla: bool) -> np.ndarray | None:
        """Fa rispondere Anri, a voce e a frasi. Restituisce l'interruzione, se c'è stata."""
        with self._lock:
            self._evento(STATO, PENSA)
            risposta = self.brain.ask(comando)
            soglia = self.soglia if ascolta_mentre_parla and config.INTERROMPIBILE else None
            interruzione = None
            try:
                if self.voce_attiva:
                    interruzione = self.voce.parla_a_frasi(self._frasi(risposta), soglia)
                else:
                    for _ in self._frasi(risposta):
                        pass
            except (ollama.ResponseError, ConnectionError) as errore:
                self._evento(ERRORE, f"Il modello non risponde ({errore}). Ollama è avviato?")
            finally:
                risposta.close()  # se interrotta, il Brain salva quanto detto finora
            self._evento(FINE_RISPOSTA, "")
            if interruzione is not None:
                self._evento(INTERROTTA, "")
            return interruzione

    def _frasi(self, risposta):
        """Le frasi della risposta, pulite per la voce; intanto le mostra a schermo."""
        prima = True
        for frase in dividi_in_frasi(risposta):
            frase = togli_emoji(frase).strip()
            if not frase:
                continue
            if prima:
                self._evento(STATO, PARLA if self.voce_attiva else PENSA)
                prima = False
            self._evento(ANRI, frase)
            yield pulisci_per_voce(frase)

    # --- Memoria ---

    def _estrai_ricordi_in_background(self) -> None:
        """A fine conversazione salva i ricordi, senza bloccare l'ascolto."""
        self._thread_ricordi = threading.Thread(target=self._estrai_ricordi, daemon=True)
        self._thread_ricordi.start()

    def _estrai_ricordi(self) -> None:
        if not hasattr(self, "brain"):
            return  # chiusa prima ancora di aver caricato i modelli
        with self._lock:
            try:
                nuovi = self.brain.estrai_ricordi()
            except (ollama.ResponseError, ConnectionError):
                return  # pazienza: i ricordi di questa conversazione andranno persi
        if nuovi:
            self._evento(RICORDI, "; ".join(nuovi))

    # --- Varie ---

    def _strumento_usato(self, nome: str, argomenti: dict[str, Any]) -> None:
        testo_argomenti = ", ".join(f"{k}={v!r}" for k, v in argomenti.items())
        self._evento(STRUMENTO, f"{nome}({testo_argomenti})")

    def _evento(self, tipo: str, testo: str) -> None:
        self._on_evento(tipo, testo)
