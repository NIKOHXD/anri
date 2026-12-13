"""Anri in modalità vocale, nel terminale.

Avvio:  python main_voce.py        (per la versione con finestra: python gui.py)
Uso:    "Anri, che ore sono?"   oppure   "Anri" ... "Dimmi." ... "che ore sono?"
        Dopo ogni risposta puoi continuare a parlare senza ripetere il nome:
        la conversazione resta aperta finché non stai zitto per qualche secondo.
        Se inizi a parlare mentre Anri parla, lei si zittisce e ti ascolta.
        Per chiudere: "Anri, esci" (o Ctrl+C).
"""

from rich.console import Console

from anri import assistente as a

console = Console()

# Come mostrare ogni stato nel terminale
DESCRIZIONE_STATI = {
    a.CARICAMENTO: "Caricamento dei modelli...",
    a.CALIBRAZIONE: "Resta in silenzio un attimo, misuro il rumore di fondo...",
}


class Terminale:
    """Riceve gli eventi del motore e li stampa."""

    def __init__(self) -> None:
        self.inizio_risposta = True
        self.ultimo_stato = ""

    def __call__(self, tipo: str, testo: str) -> None:
        if tipo == a.STATO:
            if testo in DESCRIZIONE_STATI:
                console.print(f"[dim]{DESCRIZIONE_STATI[testo]}[/]")
            elif testo == a.IN_ATTESA and self.ultimo_stato == a.CALIBRAZIONE:
                console.print(
                    '[bold cyan]Anri[/] in ascolto. Chiamala per nome, o dì "Anri, esci".\n'
                )
            elif testo == a.IN_ATTESA and self.ultimo_stato == a.CONVERSAZIONE:
                console.print("[dim]  (fine conversazione: chiamami per nome)[/]\n")
            self.ultimo_stato = testo
        elif tipo == a.TU:
            console.print(f"[bold green]Tu >[/] {testo}")
        elif tipo == a.IGNORATO:
            console.print(f"[dim]  (ignorato) {testo}[/]")
        elif tipo == a.STRUMENTO:
            console.print(f"[dim]  ⚙ {testo}[/]")
        elif tipo == a.ANRI:
            prefisso = "[bold cyan]Anri >[/] " if self.inizio_risposta else " "
            console.print(f"{prefisso}{testo}", end="", highlight=False)
            self.inizio_risposta = False
        elif tipo == a.FINE_RISPOSTA:
            if not self.inizio_risposta:
                console.print()
            self.inizio_risposta = True
        elif tipo == a.INTERROTTA:
            console.print("[dim]  (interrotta)[/]")
        elif tipo == a.RICORDI:
            console.print(f"[dim]  (ho memorizzato: {testo})[/]")
        elif tipo == a.ERRORE:
            console.print(f"[red]{testo}[/]")


def main() -> None:
    anri = a.Assistente(on_evento=Terminale())
    try:
        anri.carica()
        anri.ciclo_vocale()
    except KeyboardInterrupt:  # Ctrl+C
        console.print("\n[dim]Chiusura, salvo i ricordi...[/]")
        anri.chiudi()
    console.print("[dim]Ciao![/]")


if __name__ == "__main__":
    main()
