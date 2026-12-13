"""Test del motore di Anri con componenti finti: niente microfono, modelli o casse veri."""

import numpy as np
import pytest

from anri import assistente as modulo
from anri.assistente import (
    ANRI,
    CONVERSAZIONE,
    IGNORATO,
    IN_ATTESA,
    RICORDI,
    SPENTA,
    STATO,
    TU,
    Assistente,
)


class FintoBrain:
    def __init__(self, on_tool_call=None):
        self.domande: list[str] = []
        self.estrazioni = 0

    def ask(self, testo):
        self.domande.append(testo)
        yield "Ok, "
        yield f"hai detto: {testo}. 😊"

    def estrai_ricordi(self):
        self.estrazioni += 1
        return ["Ha un gatto"] if self.estrazioni == 1 else []


class FintoUdito:
    """Restituisce, una alla volta, le frasi 'sentite' preparate dal test."""

    def __init__(self, frasi):
        self.frasi = frasi  # la stessa lista (non una copia): il finto microfono la riempie

    def trascrivi(self, audio):
        return self.frasi.pop(0)


class FintaVoce:
    def __init__(self):
        self.dette: list[str] = []

    def parla(self, testo, soglia=None):
        self.dette.append(testo)

    def parla_a_frasi(self, frasi, soglia=None):
        self.dette.extend(frasi)


SILENZIO = None  # nessuno inizia a parlare: ascolta_frase si arrende con un audio vuoto
RUMORE = ""  # c'è un suono (audio pieno), ma Whisper non ci trova parole


@pytest.fixture
def crea(monkeypatch):
    """Crea un Assistente con componenti finti che 'sente' le frasi date, in ordine.

    Ogni frase è un testo, RUMORE o SILENZIO.
    """
    monkeypatch.setattr(modulo, "calibra_soglia", lambda: 0.01)

    def prepara(*frasi_sentite):
        eventi = []
        brain, voce = FintoBrain(), FintaVoce()
        da_sentire = list(frasi_sentite)
        trascrizioni = []

        def finto_ascolta(*_, **__):
            frase = da_sentire.pop(0)
            if frase is SILENZIO:
                return np.zeros(0, dtype=np.float32)
            trascrizioni.append(frase)
            return np.ones(10, dtype=np.float32)

        monkeypatch.setattr(modulo, "ascolta_frase", finto_ascolta)
        anri = Assistente(
            on_evento=lambda tipo, testo: eventi.append((tipo, testo)),
            crea_brain=lambda **_: brain,
            crea_udito=lambda: FintoUdito(trascrizioni),
            crea_voce=lambda: voce,
        )
        anri.carica()
        return anri, eventi, brain, voce

    return prepara


def test_una_conversazione_completa(crea):
    anri, eventi, brain, voce = crea(
        "Che freddo oggi.",  # non rivolta ad Anri: ignorata
        "Anri, ho un gatto.",  # la chiami: risponde e apre la conversazione
        "Si chiama Pippo.",  # in conversazione il nome non serve
        SILENZIO,  # fine conversazione, si salvano i ricordi
        "Ciao a tutti.",  # di nuovo in attesa: ignorata
        "Anri, esci.",
    )
    anri.ciclo_vocale()

    assert brain.domande == ["ho un gatto.", "Si chiama Pippo."]
    assert (IGNORATO, "Che freddo oggi.") in eventi
    assert (IGNORATO, "Ciao a tutti.") in eventi
    assert (TU, "Anri, ho un gatto.") in eventi
    assert (STATO, CONVERSAZIONE) in eventi
    assert (RICORDI, "Ha un gatto") in eventi
    assert eventi[-1] == (STATO, SPENTA)
    assert voce.dette[-1] == "Ciao!"


def test_un_rumore_non_chiude_la_conversazione(crea):
    # Il bug trovato dal vivo: dopo la risposta il microfono sentiva la coda della voce
    # di Anri, Whisper non ci trovava parole e la conversazione si chiudeva subito
    anri, eventi, brain, voce = crea(
        "Anri, che tempo fa?",
        RUMORE,  # la coda della voce di Anri
        "E domani?",  # senza nome: deve essere ancora in conversazione
        "Anri, esci.",
    )
    anri.ciclo_vocale()
    assert brain.domande == ["che tempo fa?", "E domani?"]
    assert not any(tipo == IGNORATO for tipo, _ in eventi)


def test_le_risposte_arrivano_a_frasi_senza_emoji(crea):
    anri, eventi, brain, voce = crea("Anri, ciao.", "Anri, esci.")
    anri.ciclo_vocale()
    assert [t for tipo, t in eventi if tipo == ANRI] == ["Ok, hai detto: ciao.."]
    assert "😊" not in "".join(voce.dette)


def test_solo_il_nome_risponde_dimmi(crea):
    anri, eventi, brain, voce = crea("Anri.", "che ore sono?", "Anri, esci.")
    anri.ciclo_vocale()
    assert voce.dette[0] == "Dimmi."
    assert brain.domande == ["che ore sono?"]  # la frase dopo "Dimmi." non serve il nome


def test_scrivi_senza_voce(crea):
    anri, eventi, brain, voce = crea()
    anri.voce_attiva = False
    anri.scrivi("Come stai?")
    assert brain.domande == ["Come stai?"]
    assert voce.dette == []  # niente voce
    assert (TU, "Come stai?") in eventi
    assert any(tipo == ANRI for tipo, _ in eventi)


def test_ferma_dall_esterno(crea):
    anri, eventi, brain, voce = crea()
    anri.ferma()
    anri.ciclo_vocale()  # esce subito senza ascoltare niente
    assert eventi[-1] == (STATO, SPENTA)
    assert (STATO, IN_ATTESA) not in eventi
