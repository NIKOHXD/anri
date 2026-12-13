"""Test dell'esercizio 6."""

import pytest

from anri.attivazione import estrai_comando


@pytest.mark.parametrize(
    ("testo", "comando"),
    [
        ("Anri, che ore sono?", "che ore sono?"),
        ("Anri apri Spotify", "apri Spotify"),
        ("Henri, che tempo fa a Roma?", "che tempo fa a Roma?"),  # trascrizione sbagliata
    ],
)
def test_comando_dopo_il_nome(testo, comando):
    assert estrai_comando(testo) == comando


@pytest.mark.parametrize(
    "testo", ["Ehi Anri, apri Spotify", "Ehi, Anri, apri Spotify", "Hey Anri apri Spotify"]
)
def test_ignora_il_saluto(testo):
    assert estrai_comando(testo) == "apri Spotify"


@pytest.mark.parametrize("testo", ["Anri.", "Anri", "Ehi Anri!"])
def test_solo_il_nome(testo):
    assert estrai_comando(testo) == ""


@pytest.mark.parametrize(
    "testo",
    [
        "Andiamo al cinema domani.",
        "Ho parlato con Anri ieri.",  # il nome c'è, ma non all'inizio
        "Ehi, come stai?",
        "Ehi",
        "",
    ],
)
def test_frase_non_rivolta_ad_anri(testo):
    assert estrai_comando(testo) is None
