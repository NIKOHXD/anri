"""Riconosce la parola di attivazione "Anri" e il comando per uscire nel testo di Whisper."""

# Come Whisper può scrivere "Anri" (dai tuoi test: senza suggerimento usciva
# "Henri" o "Enri"; li accettiamo per sicurezza)
PAROLE_ATTIVAZIONE = {"anri", "henri", "enri"}

# Saluti che possono precedere il nome: "Ehi Anri, ..."
SALUTI = {"ehi", "hey", "ei"}

# Frasi che chiudono il programma. Oltre a "esci" ci sono le trascrizioni
# sbagliate viste nei test dal vivo ("Anri esce.", "Anri è sci.") e alcuni sinonimi
COMANDI_USCITA = {"esci", "esce", "è sci", "e sci", "basta", "spegniti", "chiuditi"}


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


def vuole_uscire(comando: str) -> bool:
    """True se il comando chiede di chiudere Anri.

    Confronto esatto (dopo la pulizia), non `in`: "riesci a..." non deve chiudere.
    """
    return pulisci_parola(comando) in COMANDI_USCITA
