"""Memoria a lungo termine: cose sull'utente che Anri ricorda tra una sessione e l'altra.

I ricordi sono frasi brevi salvate in un file JSON sul PC (mai inviate altrove).
A ogni richiesta vengono aggiunti al system prompt, così l'LLM li conosce.
"""

import json
from pathlib import Path


class Memoria:
    """Un elenco di ricordi salvato su disco a ogni modifica."""

    def __init__(self, percorso: Path) -> None:
        self.percorso = percorso
        self._ricordi: list[str] = []
        if percorso.exists():
            self._ricordi = json.loads(percorso.read_text(encoding="utf-8"))

    def ricordi(self) -> list[str]:
        return list(self._ricordi)  # una copia: chi la riceve non può modificare la nostra

    def aggiungi(self, ricordo: str) -> bool:
        """Salva un ricordo. Restituisce False se era vuoto o già presente."""
        ricordo = ricordo.strip()
        if not ricordo or ricordo.lower() in (r.lower() for r in self._ricordi):
            return False
        self._ricordi.append(ricordo)
        self._salva()
        return True

    def dimentica(self, testo: str) -> list[str]:
        """Cancella i ricordi che contengono `testo` (maiuscole ignorate) e li restituisce."""
        testo = testo.strip().lower()
        if not testo:
            return []
        cancellati = [r for r in self._ricordi if testo in r.lower()]
        if cancellati:
            self._ricordi = [r for r in self._ricordi if r not in cancellati]
            self._salva()
        return cancellati

    def per_prompt(self) -> str:
        """I ricordi pronti da aggiungere al system prompt ("" se non ce ne sono)."""
        if not self._ricordi:
            return ""
        elenco = "\n".join(f"- {r}" for r in self._ricordi)
        return f"\n\nCose che sai sull'utente (le hai salvate tu in passato):\n{elenco}"

    def _salva(self) -> None:
        self.percorso.parent.mkdir(parents=True, exist_ok=True)
        # Scriviamo prima un file temporaneo e poi lo rinominiamo: se il programma
        # si chiudesse a metà scrittura, il file dei ricordi non resterebbe rovinato
        temporaneo = self.percorso.with_suffix(".tmp")
        temporaneo.write_text(json.dumps(self._ricordi, ensure_ascii=False, indent=2), "utf-8")
        temporaneo.replace(self.percorso)
