"""Test della pulizia del testo prima della sintesi vocale."""

import pytest

from anri.pulizia import dividi_in_frasi, pulisci_per_voce, togli_emoji


def test_dividi_in_frasi_con_pezzi_spezzati():
    pezzi = ["Ciao! Co", "me stai", "? Io be", "ne."]
    assert list(dividi_in_frasi(pezzi)) == ["Ciao!", "Come stai?", "Io bene."]


def test_dividi_in_frasi_non_spezza_i_numeri():
    pezzi = ["Costa 10.5 euro, cioè 1.000 centesimi", " circa. Ok?"]
    assert list(dividi_in_frasi(pezzi)) == ["Costa 10.5 euro, cioè 1.000 centesimi circa.", "Ok?"]


def test_dividi_in_frasi_ultima_frase_senza_punto():
    assert list(dividi_in_frasi(["Sono le 10", " e mezza"])) == ["Sono le 10 e mezza"]


def test_dividi_in_frasi_a_capo_e_puntini():
    pezzi = ["Allora…  vediamo\n\nPrima cosa", ": niente."]
    assert list(dividi_in_frasi(pezzi)) == ["Allora…", "vediamo", "Prima cosa: niente."]


def test_dividi_in_frasi_vuoto():
    assert list(dividi_in_frasi([])) == []
    assert list(dividi_in_frasi(["", "  "])) == []


def test_unita_di_misura():
    testo = "A Milano ci sono 24°C, vento a 6 km/h."
    assert pulisci_per_voce(testo) == "A Milano ci sono 24 gradi, vento a 6 chilometri orari."


def test_gradi_senza_c():
    assert pulisci_per_voce("Fuori ci sono 10°.") == "Fuori ci sono 10 gradi."


def test_toglie_il_markdown():
    assert pulisci_per_voce("Ecco **la risposta** che cercavi") == "Ecco la risposta che cercavi"


def test_toglie_spazi_ai_bordi():
    assert pulisci_per_voce("## Titolo  ") == "Titolo"


def test_testo_normale_non_cambia():
    assert pulisci_per_voce("Ciao, come stai?") == "Ciao, come stai?"


@pytest.mark.parametrize(
    ("testo", "pulito"),
    [
        ("Ti avviso io! 😊", "Ti avviso io! "),
        ("Che bello ❤️ davvero", "Che bello  davvero"),
        ("Ottimo lavoro 👍🏽", "Ottimo lavoro "),
        ("Programmatore 👨‍💻", "Programmatore "),
        ("✨ Fatto ✓", " Fatto "),
    ],
)
def test_togli_emoji(testo, pulito):
    assert togli_emoji(testo) == pulito


def test_togli_emoji_lascia_accenti_e_punteggiatura():
    testo = "Perché sì: «ciao» — 3€, così è più facile… vero?"
    assert togli_emoji(testo) == testo


def test_pulisci_per_voce_senza_emoji_e_spazi_doppi():
    assert pulisci_per_voce("Che bello ❤️ davvero! 😊") == "Che bello davvero!"
