"""Strumenti per la memoria a lungo termine: ricordare e dimenticare cose sull'utente."""

from anri import config
from anri.memoria import Memoria
from anri.tools.registry import tool

# Unica memoria condivisa da tutto il programma (la legge anche il Brain)
MEMORIA = Memoria(config.MEMORIA_FILE)


@tool
def ricorda(informazione: str) -> str:
    """Salva per sempre un'informazione sull'utente, da ricordare anche nei prossimi giorni.

    Usalo quando l'utente ti chiede di ricordare qualcosa, o ti dice qualcosa di sé
    che sarà utile anche in futuro (nome, gusti, persone care, studi, abitudini).
    Non usarlo per cose passeggere come l'umore del momento.

    Args:
        informazione: frase breve in terza persona, es. "Il suo colore preferito è il verde"
    """
    if MEMORIA.aggiungi(informazione):
        return f"Ricordo salvato: {informazione}"
    return "Lo sapevo già: nessun nuovo ricordo salvato."


@tool
def dimentica(informazione: str) -> str:
    """Cancella dalla memoria i ricordi su un argomento, quando l'utente lo chiede.

    Args:
        informazione: una parola o frase contenuta nei ricordi da cancellare, es. "colore"
    """
    cancellati = MEMORIA.dimentica(informazione)
    if not cancellati:
        return f"Non ho trovato ricordi su '{informazione}'."
    return "Ho dimenticato: " + "; ".join(cancellati)
