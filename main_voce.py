"""Anri in modalità vocale: la chiami per nome e ti risponde a voce.

Avvio:  python main_voce.py
Uso:    "Anri, che ore sono?"   oppure   "Anri" ... "Dimmi." ... "che ore sono?"
        Dopo ogni risposta puoi continuare a parlare senza ripetere il nome:
        la conversazione resta aperta finché non stai zitto per qualche secondo.
"""

from rich.console import Console

from anri import config
from anri.attivazione import estrai_comando, vuole_uscire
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

    # Macchina a stati con due stati:
    #   False = IN ATTESA: risponde solo alle frasi che iniziano con "Anri"
    #   True  = CONVERSAZIONE: risponde a tutto, finché non stai zitto per
    #           FINESTRA_CONVERSAZIONE secondi
    in_conversazione = False

    while True:
        # 1. Dalla voce al testo. In attesa ascolta per sempre; in conversazione
        #    si arrende dopo qualche secondo di silenzio
        attesa = config.FINESTRA_CONVERSAZIONE if in_conversazione else None
        testo = udito.trascrivi(ascolta_frase(soglia, attesa))

        if not testo:
            if in_conversazione:
                # Silenzio (o solo rumore): la conversazione è finita
                in_conversazione = False
                console.print("[dim]  (fine conversazione: chiamami per nome)[/]\n")
            continue

        comando = estrai_comando(testo)
        if comando is None:
            if not in_conversazione:
                # Frase non rivolta ad Anri: la mostriamo in grigio e la ignoriamo
                console.print(f"[dim]  (ignorato) {testo}[/]")
                continue
            comando = testo  # in conversazione il nome non serve

        console.print(f"[bold green]Tu >[/] {testo}")

        if not comando:
            # Hai detto solo "Anri": risponde e apre la conversazione, così la
            # frase successiva è il comando senza bisogno di ripetere il nome
            voce.parla("Dimmi.")
            in_conversazione = True
            continue

        if vuole_uscire(comando):
            voce.parla("Ciao!")
            break

        # 2. Anri ragiona e usa gli strumenti. Per parlare serve la risposta completa,
        #    quindi uniamo i pezzi che brain.ask() restituisce man mano
        risposta = "".join(brain.ask(comando))
        console.print(f"[bold cyan]Anri >[/] {risposta}")

        # 3. Dal testo alla voce, poi resta in ascolto della tua risposta
        voce.parla(pulisci_per_voce(risposta))
        in_conversazione = True

    console.print("[dim]Ciao![/]")


if __name__ == "__main__":
    main()
