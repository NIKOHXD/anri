from datetime import datetime

from anri.tools.tempo import calendario, formatta_data


def test_calendario():
    testo = calendario(datetime(2026, 12, 13, 23, 0), giorni=7)
    assert testo.startswith("Oggi è domenica 13 dicembre 2026.")
    assert "venerdì 18 dicembre" in testo
    assert testo.endswith("domenica 20 dicembre.")


def test_calendario_cambio_anno():
    assert "venerdì 1 gennaio" in calendario(datetime(2026, 12, 30), giorni=3)


def test_formatta_data():
    momento = datetime(2026, 9, 28, 18, 5)
    assert formatta_data(momento) == "Sono le 18:05 di lunedì 28 settembre 2026."


def test_formatta_data_domenica_e_dicembre():
    # Casi limite: ultimo elemento di entrambe le liste
    momento = datetime(2026, 12, 27, 9, 0)
    assert formatta_data(momento) == "Sono le 09:00 di domenica 27 dicembre 2026."
