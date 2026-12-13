"""Impostazioni comuni a tutti i test (pytest legge questo file da solo)."""

import pytest

from anri import brain
from anri.memoria import Memoria
from anri.tools import ricordi


@pytest.fixture(autouse=True)
def memoria_temporanea(tmp_path, monkeypatch):
    """Ogni test usa una memoria vuota in una cartella temporanea, mai quella vera."""
    memoria = Memoria(tmp_path / "memoria.json")
    monkeypatch.setattr(ricordi, "MEMORIA", memoria)
    monkeypatch.setattr(brain, "MEMORIA", memoria)
    return memoria
