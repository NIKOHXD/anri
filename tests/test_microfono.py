"""Test dell'ascolto continuo, con un microfono finto al posto di quello vero."""

import threading

import numpy as np
import pytest

from anri import config, microfono

SR = config.SAMPLE_RATE


def tono(secondi: float, ampiezza: float) -> np.ndarray:
    """Un suono a 300 Hz: fa le veci della voce."""
    t = np.arange(int(secondi * SR)) / SR
    return (ampiezza * np.sin(2 * np.pi * 300 * t)).astype(np.float32)


def silenzio(secondi: float) -> np.ndarray:
    return np.zeros(int(secondi * SR), dtype=np.float32)


class FintoMicrofono:
    """Imita sd.InputStream: passa alla callback l'audio preparato, a blocchi."""

    def __init__(self, audio: np.ndarray):
        self.audio = audio

    def __call__(self, *, blocksize, callback, **_):
        self.blocksize, self.callback = blocksize, callback
        return self

    def __enter__(self):
        self.fermo = threading.Event()

        def suona():
            # Dopo l'audio preparato continua a "registrare" silenzio, come un microfono vero
            fine = np.concatenate([self.audio, silenzio(5)])
            for i in range(0, len(fine) - self.blocksize + 1, self.blocksize):
                if self.fermo.is_set():
                    return
                self.callback(fine[i : i + self.blocksize].reshape(-1, 1))

        threading.Thread(target=suona, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.fermo.set()


@pytest.fixture
def microfono_finto(monkeypatch):
    def installa(audio):
        monkeypatch.setattr(microfono.sd, "InputStream", FintoMicrofono(audio))

    return installa


def test_volume():
    assert microfono.volume(silenzio(1)) == 0
    assert microfono.volume(tono(1, 0.5)) == pytest.approx(0.5 / np.sqrt(2), rel=0.01)


def test_registra_solo_la_frase(microfono_finto):
    # 1 s di silenzio, 1 s di "voce", poi silenzio
    microfono_finto(np.concatenate([silenzio(1), tono(1, 0.3)]))
    frase = microfono.ascolta_frase(soglia=0.05)
    durata = len(frase) / SR
    # voce (1 s) + pausa finale (0.8 s) + inizio conservato (0.3 s), circa
    assert 1.8 < durata < 2.3


def test_le_pause_brevi_non_interrompono_la_frase(microfono_finto):
    # Una pausa di 0.4 s a metà frase (come tra due parole) non deve tagliarla
    microfono_finto(np.concatenate([tono(1, 0.3), silenzio(0.4), tono(1, 0.3)]))
    frase = microfono.ascolta_frase(soglia=0.05)
    assert len(frase) / SR > 2.4


def test_si_arrende_se_nessuno_parla(microfono_finto):
    microfono_finto(silenzio(3))
    assert len(microfono.ascolta_frase(soglia=0.05, attesa_max=0.5)) == 0


def test_attesa_max_non_taglia_una_frase_iniziata_in_tempo(microfono_finto):
    # Inizia a parlare dopo 0.3 s e parla per 2 s: più dell'attesa massima, ma va bene
    microfono_finto(np.concatenate([silenzio(0.3), tono(2, 0.3)]))
    frase = microfono.ascolta_frase(soglia=0.05, attesa_max=0.5)
    assert len(frase) / SR > 2.5


def test_continua_una_frase_gia_iniziata(microfono_finto):
    # Hai interrotto Anri: 0.3 s della tua frase sono già stati sentiti, il resto arriva ora
    inizio = tono(0.3, 0.3)
    microfono_finto(tono(1, 0.3))
    frase = microfono.ascolta_frase(soglia=0.05, inizio=inizio)
    assert np.array_equal(frase[: len(inizio)], inizio)  # l'inizio non va perso
    assert 1.9 < len(frase) / SR < 2.4  # 0.3 + 1 di voce + 0.8 di pausa finale


def test_si_ferma_quando_richiesto(microfono_finto):
    microfono_finto(silenzio(5))
    fermo = threading.Event()
    threading.Timer(0.3, fermo.set).start()  # dopo 0.3 s "chiudiamo la finestra"
    assert len(microfono.ascolta_frase(soglia=0.05, interrompi=fermo.is_set)) == 0


def test_ignora_il_rumore_sotto_soglia(microfono_finto):
    # Un ronzio debole all'inizio non deve far partire la registrazione
    microfono_finto(np.concatenate([tono(2, 0.01), tono(1, 0.3)]))
    frase = microfono.ascolta_frase(soglia=0.05)
    assert len(frase) / SR < 2.3
