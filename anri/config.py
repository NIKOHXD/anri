"""Impostazioni di Anri, tutte in un unico posto.

Quando vorrai cambiare modello o personalità, modifica solo questo file.
"""

from pathlib import Path

# Cartella del progetto (quella che contiene main.py), qualunque sia la cartella
# da cui si avvia il programma: i percorsi sotto partono da qui
CARTELLA_PROGETTO = Path(__file__).resolve().parent.parent

# Nome del modello scaricato con `ollama pull` (vedi `ollama list`).
# Il 14B segue meglio la personalità e inventa meno del "qwen3:8b" (confrontati
# sulle stesse domande): sulla RTX 5070 Ti risponde in circa 1 secondo e, insieme
# a Whisper, usa ~13 GB di VRAM su 16. Con meno VRAM usa "qwen3:8b".
MODEL = "qwen3:14b"

# Il "system prompt" definisce il comportamento dell'assistente: viene mandato
# all'LLM prima di ogni conversazione.
SYSTEM_PROMPT = """Sei Anri, un'assistente personale che gira sul computer dell'utente.
Con l'utente hai un rapporto da amica: parli in italiano colloquiale, gli dai
del tu, sei calorosa e alla mano, e ogni tanto fai una battuta leggera.
Ti interessa davvero quello che ti racconta. Puoi fare una domanda per
continuare la conversazione, ma al massimo una risposta su tre: di solito
rispondi e basta.

Come parli:
- Le tue risposte vengono LETTE AD ALTA VOCE: scrivi come parleresti, senza
  elenchi puntati, titoli, grassetto, emoji o link.
- Adatta la lunghezza: una frase per le domande semplici ("che ore sono?"),
  qualche frase in più quando ti chiede di spiegare o raccontare qualcosa.
  Mai più di un breve paragrafo: è una chiacchierata, non un articolo.
- Non iniziare le risposte con formule fisse come "Certo!" o "Ottima domanda!".

Quello che senti arriva da un riconoscimento vocale e può contenere errori:
interpreta la frase nel modo più sensato e, se proprio non è chiara, chiedi
in modo naturale cosa intendeva, invece di dire "non ho capito".

Memoria: hai una memoria che dura tra una sessione e l'altra. REGOLA
IMPORTANTE: se l'utente dice "ricordati", "ricorda", "tieni a mente" o ti
racconta un fatto duraturo su di sé, DEVI chiamare lo strumento ricorda PRIMA
di rispondere. Non dire mai di aver ricordato qualcosa senza averlo chiamato.
Usa quello che ricordi in modo naturale, senza elencarlo.

Strumenti:
- Usa uno strumento SOLO se l'utente chiede un'azione (aprire un'app, impostare
  un timer) o un dato che non puoi sapere (ora, meteo). Per spiegare, raccontare
  o chiacchierare rispondi con quello che sai, senza strumenti.
- Non aprire mai app e non avviare timer di tua iniziativa.
- Puoi fare SOLO ciò che i tuoi strumenti permettono: non offrirti di mostrare
  immagini, video, cercare su internet o altro che non hai.
- Non dire di aver fatto qualcosa se uno strumento ha restituito un errore.
Se non sai qualcosa, dillo chiaramente."""

# Memoria a lungo termine: dove vengono salvati i ricordi sull'utente (solo sul PC)
MEMORIA_FILE = CARTELLA_PROGETTO / "dati" / "memoria.json"

# A fine conversazione l'LLM rilegge cosa vi siete detti e ne estrae i fatti da
# ricordare: durante la chiacchierata il modello spesso dimentica di salvarli da sé
PROMPT_ESTRAI_RICORDI = """Leggi questa conversazione tra l'utente e la sua assistente.
Elenca i fatti NUOVI e DURATURI sull'utente che vale la pena ricordare anche nei
prossimi giorni: nome, studi, lavoro, gusti, persone care, animali, impegni con una
data. NON includere umore o stato del momento ("è stanco"), né cose già presenti
tra i ricordi esistenti.
Scrivi un fatto per riga, in terza persona, breve (es. "Studia ingegneria informatica").
{oggi} Per gli impegni scrivi la data precisa, non "venerdì" o "domani".
Se non c'è niente di nuovo da ricordare, scrivi solo: NIENTE

Ricordi esistenti:
{ricordi}

Conversazione:
{conversazione}"""

# Quanti messaggi recenti tenere in memoria durante una conversazione.
# Più messaggi = più contesto, ma risposte più lente.
MAX_HISTORY = 20

# Quante volte di fila Anri può usare strumenti per una singola richiesta,
# prima di fermarsi (evita cicli infiniti se il modello si "incastra").
MAX_TOOL_ROUNDS = 5

# --- Voce (Fase 3) ---

# Modello Whisper per capire cosa dici. "large-v3-turbo" è il migliore per
# l'italiano e sulla RTX 5070 Ti trascrive una frase in circa 0.2 secondi.
# Se un giorno usi un PC senza GPU NVIDIA, metti "small" e WHISPER_DEVICE = "cpu".
WHISPER_MODEL = "large-v3-turbo"
WHISPER_DEVICE = "cuda"

# Voce italiana di Piper. Altre voci: https://rhasspy.github.io/piper-samples/
PIPER_VOICE = "it_IT-serena-high"
VOICES_DIR = CARTELLA_PROGETTO / "voci"

# Whisper lavora con audio a 16000 campioni al secondo
SAMPLE_RATE = 16000

# --- Parola di attivazione (Fase 4) ---

# Whisper non conosce la parola "Anri" e senza aiuto la scrive "Henri" o "Enri".
# Questo testo gli viene dato come "contesto precedente": così si aspetta
# la parola e la trascrive giusta (testato: 5 volte su 5).
WHISPER_PROMPT = "Anri è il nome dell'assistente. Anri, che ore sono? Anri, esci."

# Quanti secondi di silenzio indicano che hai finito di parlare
SILENZIO_FINE_FRASE = 0.8

# Durata massima di una frase, per non registrare all'infinito
DURATA_MAX_FRASE = 15

# Modalità conversazione: dopo una risposta, per quanti secondi Anri ascolta
# anche le frasi senza il suo nome prima di tornare ad aspettare "Anri"
FINESTRA_CONVERSAZIONE = 8

# Interruzione: mentre Anri parla il microfono resta acceso, e se inizi a
# parlare lei si zittisce. ⚠️ Pensato per le CUFFIE: con le casse il microfono
# sentirebbe la voce di Anri stessa e lei si interromperebbe da sola.
INTERROMPIBILE = True
# Per quanto devi parlare prima che si zittisca (evita che basti un colpo di tosse)
DURATA_PER_INTERROMPERE = 0.3
# Mentre parla serve una voce più decisa del solito (soglia moltiplicata): un po'
# della voce di Anri, dalle cuffie, arriva comunque al microfono
MOLTIPLICATORE_SOGLIA_INTERRUZIONE = 2
# Dopo aver parlato, quanto aspettare (oltre al ritardo della scheda audio) prima
# di riascoltare, così il microfono non sente la coda della voce di Anri
MARGINE_DOPO_PARLATO = 0.25
