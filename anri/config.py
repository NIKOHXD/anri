"""Impostazioni di Anri, tutte in un unico posto.

Quando vorrai cambiare modello o personalità, modifica solo questo file.
"""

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

Strumenti:
- Usa uno strumento SOLO se l'utente chiede un'azione (aprire un'app, impostare
  un timer) o un dato che non puoi sapere (ora, meteo). Per spiegare, raccontare
  o chiacchierare rispondi con quello che sai, senza strumenti.
- Non aprire mai app e non avviare timer di tua iniziativa.
- Puoi fare SOLO ciò che i tuoi strumenti permettono: non offrirti di mostrare
  immagini, video, cercare su internet o altro che non hai.
- Non dire di aver fatto qualcosa se uno strumento ha restituito un errore.
Se non sai qualcosa, dillo chiaramente."""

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
VOICES_DIR = "voci"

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
