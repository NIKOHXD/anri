"""Riconosce la parola di attivazione "Anri" nel testo trascritto da Whisper.

═══════════════════════════ ESERCIZIO 6 ═════════════════════════════════════
Implementa `estrai_comando(testo)`. Restituisce:
  - il COMANDO, se la frase inizia con la parola di attivazione
        "Anri, che ore sono?"           -> "che ore sono?"
        "Ehi Anri, apri Spotify"        -> "apri Spotify"   (il saluto si ignora)
  - una stringa VUOTA "", se hai detto solo la parola di attivazione
        "Anri."                         -> ""
  - None, se la frase NON è rivolta ad Anri
        "Andiamo al cinema domani."     -> None
        "Ho parlato con Anri ieri."     -> None   (deve essere all'INIZIO)

I passi li vediamo insieme in chat, uno alla volta.

Verifica:  python -m pytest tests/test_attivazione.py
══════════════════════════════════════════════════════════════════════════════
"""

# Come Whisper può scrivere "Anri" (dai tuoi test: senza suggerimento usciva
# "Henri" o "Enri"; li accettiamo per sicurezza)
PAROLE_ATTIVAZIONE = {"anri", "henri", "enri"}

# Saluti che possono precedere il nome: "Ehi Anri, ..."
SALUTI = {"ehi", "hey", "ei"}


def pulisci_parola(parola: str) -> str:
    """Minuscolo e senza punteggiatura ai bordi: "Anri," -> "anri"."""
    return parola.lower().strip(",.!?;:")


def estrai_comando(testo: str) -> str | None:
    """Restituisce il comando rivolto ad Anri, "" se c'è solo il nome, None se non è per lei."""
    parole = testo.split()
    if parole and pulisci_parola(parole[0]) in SALUTI:
        parole = parole[1:]  # Ignora il saluto iniziale

    if not parole or pulisci_parola(parole[0]) not in PAROLE_ATTIVAZIONE:
        return None  # Nessun nome all'inizio: la frase non è per Anri

    return " ".join(parole[1:])  # Comando dopo il nome
