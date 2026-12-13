# Anri — assistente AI personale, 100% locale

Assistente vocale che gira interamente sul tuo PC: capisce cosa gli chiedi ed esegue
azioni sul computer. Niente cloud, niente abbonamenti, i tuoi dati restano tuoi.

## Come funziona

```
🎤 "Anri, ..." → Whisper (speech-to-text) → Qwen3 + strumenti → Piper (text-to-speech) → 🔊
```

Anri ascolta sempre, ma risponde solo alle frasi che iniziano con il suo nome.
Il microfono rileva da solo inizio e fine di ogni frase in base al volume, con una
soglia calibrata sul rumore di fondo della stanza.

| Componente | Tecnologia | Dove gira |
|---|---|---|
| Riconoscimento vocale | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) `large-v3-turbo` | GPU |
| Cervello | Qwen3 14B via [Ollama](https://ollama.com), con tool calling | GPU |
| Sintesi vocale | [Piper](https://github.com/OHF-Voice/piper1-gpl), voce italiana `serena-high` | CPU |

**Strumenti disponibili:** apre qualsiasi app installata, ora e data, timer e
promemoria, meteo in tempo reale (Open-Meteo).

## Stato del progetto

- [x] **Fase 1** — Chat testuale con un LLM locale (Qwen3 14B via Ollama)
- [x] **Fase 2** — Strumenti: apre app, ora/meteo, timer (tool calling)
- [x] **Fase 3** — Voce: speech-to-text (Whisper) e text-to-speech (Piper)
- [x] **Fase 4** — Attivazione vocale con la parola "Anri"
- [ ] **Fase 5** — Memoria a lungo termine
- [ ] **Fase 6** — Interfaccia grafica

## Requisiti

- Windows, Python 3.12
- [Ollama](https://ollama.com) con il modello `qwen3:14b`
- GPU NVIDIA consigliata (sviluppato su RTX 5070 Ti, 16 GB).
  Senza GPU: in `anri/config.py` imposta `WHISPER_MODEL = "small"` e `WHISPER_DEVICE = "cpu"`
- Microfono e cuffie/casse per la modalità vocale

## Installazione

```bash
ollama pull qwen3:14b
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Uso

```bash
python main_voce.py   # modalità vocale
python main.py        # modalità testuale
```

In modalità vocale:
- *"Anri, che tempo fa a Roma?"* → risponde a voce
- *"Anri"* → risponde "Dimmi." e ascolta il comando
- *"Anri, esci"* → chiude il programma

Al primo avvio vengono scaricati in automatico il modello Whisper (~1.6 GB) e la
voce di Piper (~110 MB).

## Sviluppo

```bash
pip install -r requirements-dev.txt
python -m pytest      # test automatici
ruff check .          # controllo del codice
```
