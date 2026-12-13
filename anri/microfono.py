"""Registrazione dal microfono.

Come funziona l'audio digitale: il microfono misura la pressione dell'aria
migliaia di volte al secondo. Ogni misura è un numero (un "campione") tra -1 e 1.
Con SAMPLE_RATE = 16000, un secondo di voce è un array di 16000 numeri.
"""

import queue
from collections import deque
from collections.abc import Callable

import numpy as np
import sounddevice as sd

from anri import config

# L'ascolto continuo lavora a blocchi di 30 millisecondi
DURATA_BLOCCO = 0.03
CAMPIONI_BLOCCO = int(config.SAMPLE_RATE * DURATA_BLOCCO)


def registra() -> np.ndarray:
    """Registra dal microfono predefinito finché l'utente non preme Invio.

    Restituisce l'audio come array numpy di numeri decimali (float32).
    """
    blocchi: list[np.ndarray] = []

    def ricevi_blocco(dati: np.ndarray, *_) -> None:
        # sounddevice chiama questa funzione da un altro thread ogni pochi
        # millisecondi, passandole il nuovo pezzetto di audio. Lo mettiamo da parte.
        blocchi.append(dati.copy())

    # "with" apre il microfono e lo richiude da solo alla fine del blocco,
    # anche in caso di errore (come un distruttore in C++, il pattern RAII).
    with sd.InputStream(
        samplerate=config.SAMPLE_RATE, channels=1, dtype="float32", callback=ricevi_blocco
    ):
        input()  # il thread principale aspetta Invio, intanto la registrazione continua

    if not blocchi:
        return np.zeros(0, dtype=np.float32)
    # Uniamo i pezzetti in un solo array; [:, 0] prende l'unico canale (mono)
    return np.concatenate(blocchi)[:, 0]


def volume(audio: np.ndarray) -> float:
    """Il volume di un pezzo di audio (RMS: la radice della media dei quadrati).

    Elevare al quadrato rende positivi anche i campioni negativi: altrimenti
    la media di un'onda, che oscilla sopra e sotto lo zero, verrebbe circa 0.
    """
    return float(np.sqrt(np.mean(audio**2)))


def calibra_soglia(secondi: float = 1.5) -> float:
    """Misura il rumore di fondo della stanza e decide sopra quale volume c'è voce.

    Va chiamata quando l'utente è in silenzio. Ogni microfono e ogni stanza
    sono diversi: per questo la soglia si misura invece di scriverla fissa.
    """
    audio = sd.rec(int(secondi * config.SAMPLE_RATE), samplerate=config.SAMPLE_RATE,
                   channels=1, dtype="float32")  # fmt: skip
    sd.wait()
    rumore = volume(audio[:, 0])
    # La voce è molto più forte del rumore di fondo; il minimo evita una soglia
    # troppo bassa se la stanza è silenziosissima
    return max(rumore * 4, 0.01)


def ascolta_frase(
    soglia: float,
    attesa_max: float | None = None,
    inizio: np.ndarray | None = None,
    interrompi: Callable[[], bool] | None = None,
) -> np.ndarray:
    """Aspetta che l'utente parli e registra la frase fino alla pausa finale.

    Funziona come un interruttore automatico:
      - finché il volume resta sotto la soglia, ascolta senza registrare
      - quando lo supera, inizia a registrare
      - dopo SILENZIO_FINE_FRASE secondi sotto la soglia, la frase è finita

    Se `attesa_max` è un numero di secondi e in quel tempo nessuno inizia a
    parlare, si arrende e restituisce un audio vuoto. Con None aspetta per sempre.

    Se `inizio` contiene dell'audio, la frase è già iniziata (es. hai interrotto
    Anri mentre parlava): parte da lì e registra solo il seguito.

    `interrompi` è una funzione controllata di continuo: se restituisce True
    (es. hai chiuso la finestra o spento il microfono) l'ascolto finisce subito
    con un audio vuoto.
    """
    # Una "coda" thread-safe: il thread del microfono ci mette i blocchi,
    # il thread principale li prende uno alla volta (problema produttore-consumatore)
    coda: queue.Queue[np.ndarray] = queue.Queue()

    def ricevi_blocco(dati: np.ndarray, *_) -> None:
        coda.put(dati[:, 0].copy())

    # Teniamo sempre gli ultimi ~0.3 secondi: quando la voce supera la soglia,
    # l'inizio della parola (più debole) è già passato e andrebbe perso
    prima_della_voce: deque[np.ndarray] = deque(maxlen=10)
    frase: list[np.ndarray] = [] if inizio is None else [inizio]
    blocchi_di_silenzio = 0
    max_blocchi_silenzio = int(config.SILENZIO_FINE_FRASE / DURATA_BLOCCO)
    max_blocchi_frase = int(config.DURATA_MAX_FRASE / DURATA_BLOCCO)
    max_blocchi_attesa = None if attesa_max is None else int(attesa_max / DURATA_BLOCCO)
    blocchi_attesi = 0

    with sd.InputStream(
        samplerate=config.SAMPLE_RATE,
        channels=1,
        dtype="float32",
        blocksize=CAMPIONI_BLOCCO,
        callback=ricevi_blocco,
    ):
        while True:
            if interrompi is not None and interrompi():
                return np.zeros(0, dtype=np.float32)
            try:
                blocco = coda.get(timeout=0.1)  # aspetta il prossimo blocco dal microfono
            except queue.Empty:
                continue  # nessun blocco ancora: ricontrolliamo se dobbiamo interrompere
            c_e_voce = volume(blocco) > soglia

            if not frase:  # non hai ancora iniziato a parlare
                prima_della_voce.append(blocco)
                if c_e_voce:
                    frase.extend(prima_della_voce)
                    continue
                blocchi_attesi += 1
                if max_blocchi_attesa is not None and blocchi_attesi >= max_blocchi_attesa:
                    return np.zeros(0, dtype=np.float32)  # nessuno ha parlato: ci arrendiamo
                continue

            frase.append(blocco)
            blocchi_di_silenzio = 0 if c_e_voce else blocchi_di_silenzio + 1
            if blocchi_di_silenzio >= max_blocchi_silenzio or len(frase) >= max_blocchi_frase:
                break

    return np.concatenate(frase)
