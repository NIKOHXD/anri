# Anri — assistente vocale AI, 100% locale

Assistente vocale che gira interamente sul tuo PC: la chiami per nome, ci parli in
modo naturale, esegue azioni sul computer e si ricorda di te tra una sessione e
l'altra. Niente cloud, niente abbonamenti: voce, modelli e ricordi restano sul tuo PC.

<p align="center"><img src="docs/screenshot.png" alt="L'interfaccia di Anri" width="420"></p>

## Cosa sa fare

- **Si attiva col nome**: ascolta sempre, ma risponde solo a *"Anri, ..."*
- **Conversazione naturale**: dopo una risposta puoi continuare senza ripetere il nome
- **Si può interrompere**: se inizi a parlare mentre parla, si zittisce e ti ascolta
- **Risponde subito**: inizia a parlare appena ha scritto la prima frase della risposta
- **Memoria a lungo termine**: *"Anri, ricordati che..."*, e a fine conversazione
  salva da sola i fatti importanti che le hai raccontato
- **Strumenti**: apre qualsiasi app installata, ora e data, timer e promemoria,
  meteo in tempo reale
- **Interfaccia grafica** in Qt: una sfera luminosa che cambia colore e movimento
  con lo stato (in attesa, ascolta, pensa, parla), chat, scrittura da tastiera e
  gestione dei ricordi; oppure modalità terminale

## Come funziona

```
🎤 "Anri, ..." → Whisper (voce → testo) → Qwen3 14B + strumenti + memoria → Piper (testo → voce) → 🔊
```

| Componente | Tecnologia | Dove gira |
|---|---|---|
| Riconoscimento vocale | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `large-v3-turbo` | GPU |
| Cervello | Qwen3 14B via [Ollama](https://ollama.com), con tool calling | GPU |
| Sintesi vocale | [Piper](https://github.com/OHF-Voice/piper1-gpl), voce italiana `serena-high` | CPU |
| Interfaccia | Qt (PySide6), sfera animata disegnata con QPainter | — |

Alcune scelte tecniche, con le misure che le hanno motivate:

- **Parola di attivazione con Whisper**, senza un modello dedicato: un `initial_prompt`
  insegna a Whisper la parola "Anri" (senza, la trascriveva "Henri" o "Enri"; con il
  prompt, 5 volte su 5 giusta). Il filtro VAD è indispensabile: senza, sul rumore
  Whisper "ripete" il prompt e Anri si attiverebbe da sola.
- **Inizio e fine frase in base al volume**, con soglia calibrata all'avvio sul
  rumore di fondo della stanza.
- **Qwen3 14B invece di 8B**: confrontati sulle stesse domande, stessi tempi (~1 s)
  ma molte meno invenzioni (l'8B "prevedeva" il meteo di domani senza averne i dati).
- **Memoria in due modi**: una regola esplicita nel prompt fa usare lo strumento
  `ricorda` alle richieste dirette (da 0 a 6 volte su 6 nei test); i fatti detti di
  passaggio li estrae una chiamata separata a fine conversazione, che non rallenta
  le risposte. Le date le riceve già calcolate, perché il modello le sbagliava.

### Struttura del codice

| File | Ruolo |
|---|---|
| `anri/assistente.py` | Il motore: macchina a stati (in attesa / conversazione) che collega tutto e comunica con l'interfaccia tramite eventi |
| `anri/brain.py` | Dialogo con l'LLM, ciclo di tool calling, estrazione dei ricordi |
| `anri/microfono.py` | Ascolto continuo con rilevamento di inizio e fine frase |
| `anri/udito.py` · `anri/voce.py` | Speech-to-text (Whisper) · text-to-speech (Piper) con interruzione |
| `anri/attivazione.py` · `anri/pulizia.py` | Parola di attivazione · preparazione del testo per la voce |
| `anri/memoria.py` · `anri/tools/` | Memoria a lungo termine · gli strumenti (`@tool`) |
| `gui.py` · `main_voce.py` · `main.py` | Interfaccia grafica (Qt) · terminale vocale · chat testuale |

## Requisiti

- Windows, Python 3.12
- [Ollama](https://ollama.com) con il modello `qwen3:14b`
- GPU NVIDIA consigliata (sviluppato su RTX 5070 Ti, 16 GB: con Whisper usa ~13 GB).
  Con meno VRAM: in `anri/config.py` usa `MODEL = "qwen3:8b"`; senza GPU anche
  `WHISPER_MODEL = "small"` e `WHISPER_DEVICE = "cpu"`
- Microfono e **cuffie** (con le casse Anri sentirebbe la propria voce e si interromperebbe)

## Installazione

```bash
ollama pull qwen3:14b
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Al primo avvio vengono scaricati in automatico il modello Whisper (~1.6 GB) e la
voce di Piper (~110 MB).

## Uso

```bash
python gui.py         # interfaccia grafica
python main_voce.py   # modalità vocale nel terminale
python main.py        # chat testuale
python gui.py --demo  # solo grafica, con una conversazione finta (niente modelli)
```

- *"Anri, che tempo fa a Roma?"* → risponde a voce
- *"e domani?"* → in conversazione il nome non serve
- *"Anri"* → risponde "Dimmi." e ascolta
- *"Anri, ricordati che il mio colore preferito è il verde"*
- *"Anri, esci"* → chiude

I ricordi sono salvati in `dati/memoria.json`, solo sul tuo PC; si possono vedere
e cancellare dal pulsante **Ricordi** dell'interfaccia.

## Sviluppo

```bash
pip install -r requirements-dev.txt
python -m pytest      # 89 test: microfono, voce, LLM e motore sono simulati
ruff check .          # controllo del codice
```

## Stato del progetto

- [x] **Fase 1** — Chat testuale con un LLM locale
- [x] **Fase 2** — Strumenti: app, ora, meteo, timer (tool calling)
- [x] **Fase 3** — Voce: speech-to-text e text-to-speech
- [x] **Fase 4** — Attivazione con la parola "Anri", conversazione naturale, interruzione
- [x] **Fase 5** — Memoria a lungo termine
- [x] **Fase 6** — Interfaccia grafica
