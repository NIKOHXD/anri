"""Test della memoria a lungo termine e degli strumenti ricorda / dimentica."""

from anri.memoria import Memoria
from anri.tools import ricordi


def test_ricordi_sopravvivono_al_riavvio(tmp_path):
    file = tmp_path / "memoria.json"
    Memoria(file).aggiungi("Il suo colore preferito è il verde")
    # Un nuovo oggetto, come al prossimo avvio del programma, rilegge il file
    assert Memoria(file).ricordi() == ["Il suo colore preferito è il verde"]


def test_niente_doppioni_ne_ricordi_vuoti(memoria_temporanea):
    assert memoria_temporanea.aggiungi("Studia ingegneria informatica")
    assert not memoria_temporanea.aggiungi("studia ingegneria informatica")
    assert not memoria_temporanea.aggiungi("   ")
    assert memoria_temporanea.ricordi() == ["Studia ingegneria informatica"]


def test_dimentica(memoria_temporanea):
    memoria_temporanea.aggiungi("Il suo colore preferito è il verde")
    memoria_temporanea.aggiungi("Ha un gatto di nome Pippo")
    assert memoria_temporanea.dimentica("COLORE") == ["Il suo colore preferito è il verde"]
    assert memoria_temporanea.ricordi() == ["Ha un gatto di nome Pippo"]
    assert memoria_temporanea.dimentica("cane") == []
    assert memoria_temporanea.dimentica("") == []  # stringa vuota: non cancella tutto!


def test_per_prompt(memoria_temporanea):
    assert memoria_temporanea.per_prompt() == ""
    memoria_temporanea.aggiungi("Ha un gatto di nome Pippo")
    assert "- Ha un gatto di nome Pippo" in memoria_temporanea.per_prompt()


def test_strumenti_ricorda_e_dimentica(memoria_temporanea):
    assert "salvato" in ricordi.ricorda("Ha un gatto di nome Pippo")
    assert "sapevo già" in ricordi.ricorda("Ha un gatto di nome Pippo")
    assert "Pippo" in ricordi.dimentica("gatto")
    assert "Non ho trovato" in ricordi.dimentica("gatto")
    assert memoria_temporanea.ricordi() == []
