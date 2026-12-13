"""Test della voce: parlare frase per frase e zittirsi se l'utente la interrompe.

Piper, casse e microfono sono finti: si controlla solo la logica.
"""

import time

import numpy as np
import pytest

from anri import config, voce
from tests.test_microfono import SR, FintoMicrofono, silenzio, tono

DURATA_FRASE = 0.3  # ogni frase finta dura 0.3 secondi


class FintaRiproduzione:
    """Imita la riproduzione di sd.play: resta "active" finché l'audio non è finito o sd.stop()."""

    def __init__(self, durata: float):
        self.fine = time.monotonic() + durata
        self.fermata = False

    @property
    def active(self) -> bool:
        return not self.fermata and time.monotonic() < self.fine


class FinteCasse:
    """Sostituisce sd.play / get_stream / stop / wait e registra cosa è stato riprodotto."""

    def __init__(self):
        self.suonate: list[str] = []
        self.attuale = FintaRiproduzione(0)

    def play(self, audio, samplerate):
        self.suonate.append(audio.testo)
        self.attuale = FintaRiproduzione(len(audio) / samplerate)

    def stop(self):
        self.attuale.fermata = True

    def wait(self):
        while self.attuale.active:
            time.sleep(0.01)


class AudioConTesto(np.ndarray):
    """Un array audio che si ricorda da quale frase è stato generato (per i controlli)."""


@pytest.fixture
def anri(monkeypatch):
    """Una Voce con Piper e casse finte; restituisce (voce, casse, installa_microfono)."""
    casse = FinteCasse()
    monkeypatch.setattr(voce.sd, "play", casse.play)
    monkeypatch.setattr(voce.sd, "stop", casse.stop)
    monkeypatch.setattr(voce.sd, "wait", casse.wait)
    monkeypatch.setattr(voce.sd, "get_stream", lambda: casse.attuale)

    v = voce.Voce.__new__(voce.Voce)  # senza __init__: niente modello Piper vero
    v._sta_suonando = False

    def sintetizza_finto(testo):
        audio = np.zeros(int(DURATA_FRASE * SR), dtype=np.float32).view(AudioConTesto)
        audio.testo = testo
        return audio, SR

    v.sintetizza = sintetizza_finto

    def installa_microfono(audio):
        monkeypatch.setattr(voce.sd, "InputStream", FintoMicrofono(audio))

    return v, casse, installa_microfono


def test_parla_tutte_le_frasi_in_ordine(anri):
    v, casse, microfono = anri
    microfono(silenzio(2))
    assert v.parla_a_frasi(["Ciao!", "Come stai?", "Io bene."], soglia=0.05) is None
    assert casse.suonate == ["Ciao!", "Come stai?", "Io bene."]


def test_senza_soglia_non_ascolta(anri):
    v, casse, _ = anri  # nessun microfono installato: se lo aprisse, fallirebbe
    assert v.parla_a_frasi(["Una.", "Due."]) is None
    assert casse.suonate == ["Una.", "Due."]


def test_inizia_a_parlare_prima_che_la_risposta_sia_finita(anri):
    v, casse, microfono = anri
    microfono(silenzio(2))

    def risposta_lenta():  # come l'LLM: la seconda frase arriva dopo un po'
        yield "Prima frase."
        # Mentre l'LLM scrive la seconda frase, la prima sta GIÀ suonando
        assert casse.suonate == ["Prima frase."]
        time.sleep(0.1)
        yield "Seconda frase."

    v.parla_a_frasi(risposta_lenta(), soglia=0.05)
    assert casse.suonate == ["Prima frase.", "Seconda frase."]


def test_si_zittisce_se_parli(anri):
    v, casse, microfono = anri
    # Inizi a parlare dopo 0.1 s, durante la prima frase
    microfono(np.concatenate([silenzio(0.1), tono(1, 0.3)]))
    lette = []

    def frasi():
        for f in ["Prima.", "Seconda.", "Terza.", "Quarta."]:
            lette.append(f)
            yield f

    sentito = v.parla_a_frasi(frasi(), soglia=0.05)
    assert sentito is not None
    # restituisce l'inizio della tua frase, così non va perso
    assert len(sentito) / SR >= config.DURATA_PER_INTERROMPERE - 0.05
    assert len(casse.suonate) < 4  # non ha detto tutto
    assert len(lette) < 4  # e non ha chiesto all'LLM le frasi che non avrebbe detto


def test_un_colpo_di_tosse_non_basta(anri):
    v, casse, microfono = anri
    # 0.1 s di rumore forte: meno di DURATA_PER_INTERROMPERE
    microfono(np.concatenate([silenzio(0.1), tono(0.1, 0.3), silenzio(2)]))
    assert v.parla_a_frasi(["Prima.", "Seconda."], soglia=0.05) is None
    assert casse.suonate == ["Prima.", "Seconda."]
