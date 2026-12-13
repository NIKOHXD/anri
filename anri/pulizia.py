"""Prepara il testo scritto da Anri per essere letto ad alta voce.

L'LLM a volte scrive simboli che, letti dalla voce sintetica, suonano male:
"24°C" diventerebbe "ventiquattro C", "**ciao**" "asterisco asterisco ciao".
"""

import re
import unicodedata
from collections.abc import Iterable, Iterator

# Cosa cercare -> con cosa sostituirlo (in ordine: "°C" prima di "°")
SOSTITUZIONI = {
    "°C": " gradi",
    "°": " gradi",
    "km/h": "chilometri orari",
    "*": "",  # grassetto e corsivo in Markdown
    "#": "",  # titoli in Markdown
}

# Caratteri "invisibili" che accompagnano le emoji composte: ❤️ è ❤ + U+FE0F,
# 👨‍💻 sono più emoji unite da U+200D, 👍🏽 ha un modificatore per il colore della pelle
CARATTERI_EMOJI_INVISIBILI = {"️", "︎", "‍", *map(chr, range(0x1F3FB, 0x1F400))}


def togli_emoji(testo: str) -> str:
    """Toglie emoji e simboli grafici (😊 ✨ ★ ✓...), lasciando lettere e punteggiatura.

    Ogni carattere Unicode ha una "categoria": le emoji e i simboli grafici sono
    nella categoria "So" (Symbol, other). Teniamo tutti gli altri caratteri.
    """
    return "".join(
        c for c in testo if unicodedata.category(c) != "So" and c not in CARATTERI_EMOJI_INVISIBILI
    )


# Fine di una frase: . ! ? … oppure un a capo, SEGUITI da uno spazio o da un a capo.
# Lo spazio dopo è importante: "10.5" o "1.000" non sono fine frase.
FINE_FRASE = re.compile(r"[.!?…]+[\s]+|\n+")


def dividi_in_frasi(pezzi: Iterable[str]) -> Iterator[str]:
    """Riceve il testo a pezzi (come arriva dall'LLM) e restituisce frasi intere, una alla volta.

    Esempio: ["Ciao! Co", "me stai", "? Io bene."] -> "Ciao!", "Come stai?", "Io bene."
    Così la voce può iniziare a leggere la prima frase mentre l'LLM scrive la seconda.
    """
    buffer = ""
    for pezzo in pezzi:
        buffer += pezzo
        # Finché nel buffer c'è una fine frase, stacchiamo la frase completa
        while fine := FINE_FRASE.search(buffer):
            frase = buffer[: fine.end()].strip()
            buffer = buffer[fine.end() :]
            if frase:
                yield frase
    if buffer.strip():
        yield buffer.strip()  # l'ultima frase, magari senza punto finale


def pulisci_per_voce(testo: str) -> str:
    """Restituisce il testo pronto per la sintesi vocale."""
    for vecchio, nuovo in SOSTITUZIONI.items():
        testo = testo.replace(vecchio, nuovo)
    testo = togli_emoji(testo)
    # Togliere un'emoji può lasciare due spazi di fila: " ".join(split()) li riduce a uno
    return " ".join(testo.split())
