"""Anri in modalità vocale: la chiami per nome e ti risponde a voce.

Avvio:  python main_voce.py
Uso:    "Anri, che ore sono?"   oppure   "Anri" ... "Dimmi." ... "che ore sono?"
"""

from rich.console import Console

from anri.attivazione import estrai_comando
from anri.brain import Brain
from anri.microfono import ascolta_frase, calibra_soglia
from anri.pulizia import pulisci_per_voce
from anri.udito import Udito
from anri.voce import Voce
from main import show_tool_call

console = Console()


def main() -> None:
    # Caricare i modelli richiede qualche secondo: lo facciamo UNA volta sola,
    # prima del ciclo, non a ogni frase.
    with console.status("Caricamento dei modelli..."):
        brain = Brain(on_tool_call=show_tool_call)
        udito = Udito()
        voce = Voce()

    with console.status("Resta in silenzio un attimo, misuro il rumore di fondo..."):
        soglia = calibra_soglia()

    console.print('[bold cyan]Anri[/] in ascolto. Chiamala per nome, o dì [bold]"Anri, esci"[/].\n')

    while True:
        # 1. Dalla voce al testo: il microfono è sempre acceso e la frase
        #    inizia e finisce da sola, in base al volume
        testo = udito.trascrivi(ascolta_frase(soglia))
        if not testo:
            continue  # era solo un rumore

        comando = estrai_comando(testo)
        if comando is None:
            # Frase non rivolta ad Anri: la mostriamo in grigio e la ignoriamo
            console.print(f"[dim]  (ignorato) {testo}[/]")
            continue

        console.print(f"[bold green]Tu >[/] {testo}")

        if not comando:
            # Hai detto solo "Anri": risponde e la frase successiva è il comando,
            # senza bisogno di ripetere il nome
            voce.parla("Dimmi.")
            comando = udito.trascrivi(ascolta_frase(soglia))
            if not comando:
                continue
            console.print(f"[bold green]Tu >[/] {comando}")

        # Confronto esatto, non `in`: "riesci a..." non deve chiudere il programma
        if comando.lower().strip(" .?!") == "esci":
            voce.parla("Ciao!")
            break

        # 2. Anri ragiona e usa gli strumenti. Per parlare serve la risposta completa,
        #    quindi uniamo i pezzi che brain.ask() restituisce man mano
        risposta = "".join(brain.ask(comando))
        console.print(f"[bold cyan]Anri >[/] {risposta}")

        # 3. Dal testo alla voce
        voce.parla(pulisci_per_voce(risposta))

    console.print("[dim]Ciao![/]")


if __name__ == "__main__":
    main()
