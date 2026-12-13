"""La "voce" di Anri: trasforma il testo in audio con Piper (text-to-speech)."""

import queue
import time
from collections.abc import Iterable
from contextlib import nullcontext

import numpy as np
import sounddevice as sd
from piper import PiperVoice
from piper.download_voices import download_voice

from anri import config
from anri.microfono import CAMPIONI_BLOCCO, DURATA_BLOCCO, volume


class Orecchio:
    """Tiene il microfono aperto mentre Anri parla, per capire se l'utente la interrompe.

    Si usa con `with`: il microfono si apre all'ingresso e si chiude all'uscita.
    """

    def __init__(self, soglia: float) -> None:
        self.soglia = soglia
        self.coda: queue.Queue[np.ndarray] = queue.Queue()
        self.blocchi_per_interrompere = int(config.DURATA_PER_INTERROMPERE / DURATA_BLOCCO)
        self.voce_sentita: list[np.ndarray] = []  # blocchi con voce, CONSECUTIVI

    def __enter__(self) -> "Orecchio":
        self.stream = sd.InputStream(
            samplerate=config.SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=CAMPIONI_BLOCCO,
            callback=lambda dati, *_: self.coda.put(dati[:, 0].copy()),
        )
        self.stream.__enter__()
        return self

    def __exit__(self, *errore) -> None:
        self.stream.__exit__(*errore)

    def senti_interruzione(self, attesa: float = 0.0) -> np.ndarray | None:
        """Esamina l'audio arrivato finora (aspettando al massimo `attesa` secondi).

        Restituisce la voce dell'utente se ha parlato abbastanza a lungo da
        interrompere Anri, altrimenti None.
        """
        blocchi = []
        try:
            blocchi.append(self.coda.get(timeout=attesa) if attesa else self.coda.get_nowait())
            while True:
                blocchi.append(self.coda.get_nowait())
        except queue.Empty:
            pass

        for i, blocco in enumerate(blocchi):
            if volume(blocco) <= self.soglia:
                self.voce_sentita.clear()  # un rumore isolato non basta: si ricomincia a contare
                continue
            self.voce_sentita.append(blocco)
            if len(self.voce_sentita) >= self.blocchi_per_interrompere:
                # Interruzione! Teniamo anche i blocchi successivi: sono il seguito della tua frase
                return np.concatenate(self.voce_sentita + blocchi[i + 1 :])
        return None


class Voce:
    """Carica la voce di Piper (scaricandola la prima volta) e la usa per parlare."""

    def __init__(self) -> None:
        cartella = config.VOICES_DIR
        file_voce = cartella / f"{config.PIPER_VOICE}.onnx"
        if not file_voce.exists():
            cartella.mkdir(exist_ok=True)
            download_voice(config.PIPER_VOICE, cartella)  # ~110 MB, solo la prima volta
        self.piper = PiperVoice.load(file_voce)
        self._sta_suonando = False

    def sintetizza(self, testo: str) -> tuple[np.ndarray, int]:
        """Trasforma il testo in audio. Restituisce (campioni, campioni al secondo)."""
        # Piper genera l'audio a pezzi: li uniamo in un unico array
        pezzi = list(self.piper.synthesize(testo))
        return np.concatenate([p.audio_float_array for p in pezzi]), pezzi[0].sample_rate

    def parla(self, testo: str, soglia: float | None = None) -> np.ndarray | None:
        """Pronuncia un testo. Vedi `parla_a_frasi` per il significato di soglia e risultato."""
        return self.parla_a_frasi([testo], soglia)

    def parla_a_frasi(self, frasi: Iterable[str], soglia: float | None = None) -> np.ndarray | None:
        """Pronuncia le frasi una dopo l'altra, appena sono pronte.

        `frasi` può essere un generatore collegato all'LLM: mentre Anri legge una
        frase, l'LLM scrive la successiva (sd.play non blocca), così inizia a
        parlare dopo la PRIMA frase invece di aspettare tutta la risposta.

        Se riceve la `soglia` del microfono, ascolta anche mentre parla: se
        l'utente inizia a parlare si zittisce e restituisce l'audio già sentito
        (l'inizio della frase dell'utente). Altrimenti restituisce None.
        """
        orecchio = (
            Orecchio(soglia * config.MOLTIPLICATORE_SOGLIA_INTERRUZIONE)
            if soglia is not None
            else None
        )
        with orecchio or nullcontext():
            for frase in frasi:
                if not frase.strip():
                    continue
                audio, sample_rate = self.sintetizza(frase)
                # Prima di iniziare questa frase, aspettiamo che finisca la precedente
                interruzione = self._aspetta_fine(orecchio)
                if interruzione is not None:
                    return interruzione
                sd.play(audio, samplerate=sample_rate)  # parte e ci restituisce subito il controllo
                self._sta_suonando = True
            interruzione = self._aspetta_fine(orecchio)
        if interruzione is None:
            self._aspetta_coda()
        return interruzione

    def _aspetta_coda(self) -> None:
        """Aspetta che l'ultimo pezzo di voce sia davvero uscito dalle cuffie.

        La riproduzione risulta "finita" quando l'audio è stato consegnato alla
        scheda audio, ma per qualche decimo di secondo sta ancora suonando. Se il
        microfono si riaccendesse subito, sentirebbe la coda della voce di Anri e
        la scambierebbe per l'utente che parla (bug trovato misurando: la voce
        nelle cuffie arriva al microfono sopra la soglia di ascolto).
        """
        try:
            ritardo = sd.get_stream().latency  # ritardo di uscita della scheda audio, in secondi
        except (RuntimeError, AttributeError):
            ritardo = 0.0  # nessuna riproduzione avviata (o casse finte nei test)
        if isinstance(ritardo, tuple):
            ritardo = ritardo[-1]
        time.sleep(float(ritardo) + config.MARGINE_DOPO_PARLATO)

    def _aspetta_fine(self, orecchio: Orecchio | None) -> np.ndarray | None:
        """Aspetta che finisca l'audio in riproduzione; se l'utente parla, la zittisce."""
        if orecchio is None:
            if self._sta_suonando:
                sd.wait()
            self._sta_suonando = False
            return None

        # get_stream() è la riproduzione avviata da sd.play: è "active" finché suona
        while self._sta_suonando and sd.get_stream().active:
            if (interruzione := orecchio.senti_interruzione(attesa=0.1)) is not None:
                sd.stop()  # zitta!
                self._sta_suonando = False
                return interruzione
        self._sta_suonando = False
        # Anche tra una frase e l'altra (mentre la successiva è in preparazione)
        # l'utente potrebbe aver iniziato a parlare
        return orecchio.senti_interruzione()
