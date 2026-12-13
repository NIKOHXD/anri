"""Test del cervello con un finto Ollama: nessun modello vero viene usato."""

from types import SimpleNamespace

import pytest
from ollama import Message

from anri import brain as brain_module
from anri.brain import Brain


def pezzo(testo: str = "", strumenti: list | None = None) -> SimpleNamespace:
    """Un pezzo di risposta in streaming, nella forma che restituisce ollama.chat."""
    return SimpleNamespace(message=SimpleNamespace(content=testo, tool_calls=strumenti))


def chiamata(nome: str, **argomenti) -> Message.ToolCall:
    return Message.ToolCall(function=Message.ToolCall.Function(name=nome, arguments=argomenti))


@pytest.fixture
def finto_ollama(monkeypatch):
    """Ogni chiamata a ollama.chat restituisce la prossima risposta preparata."""

    def prepara(*risposte):
        risposte = list(risposte)
        monkeypatch.setattr(brain_module.ollama, "chat", lambda **_: iter(risposte.pop(0)))

    return prepara


def test_risposta_semplice(finto_ollama):
    finto_ollama([pezzo("Ciao! "), pezzo("Tutto bene.")])
    brain = Brain()
    assert "".join(brain.ask("ciao")) == "Ciao! Tutto bene."
    assert [m.role for m in brain.history] == ["user", "assistant"]
    assert brain.history[-1].content == "Ciao! Tutto bene."


def test_usa_uno_strumento_e_poi_risponde(finto_ollama, monkeypatch):
    usati = []
    monkeypatch.setattr(brain_module, "esegui", lambda nome, args: f"risultato di {nome}")
    finto_ollama(
        [pezzo(strumenti=[chiamata("ora_e_data")])],  # 1° giro: l'LLM chiede uno strumento
        [pezzo("Sono le dieci.")],  # 2° giro: risponde usando il risultato
    )
    brain = Brain(on_tool_call=lambda nome, args: usati.append(nome))
    assert "".join(brain.ask("che ore sono?")) == "Sono le dieci."
    assert usati == ["ora_e_data"]
    assert [m.role for m in brain.history] == ["user", "assistant", "tool", "assistant"]
    assert brain.history[2].content == "risultato di ora_e_data"


def test_interrotta_a_meta_ricorda_cosa_aveva_detto(finto_ollama):
    finto_ollama([pezzo("Allora, "), pezzo("la storia "), pezzo("è lunga...")])
    brain = Brain()
    risposta = brain.ask("raccontami una storia")
    assert next(risposta) == "Allora, "
    assert next(risposta) == "la storia "
    risposta.close()  # l'utente la interrompe: smettiamo di leggere
    assert brain.history[-1].role == "assistant"
    assert brain.history[-1].content == "Allora, la storia  [interrotta dall'utente]"


def test_i_ricordi_finiscono_nel_system_prompt(monkeypatch, memoria_temporanea):
    memoria_temporanea.aggiungi("Ha un gatto di nome Pippo")
    inviati = []

    def finto_chat(messages, **_):
        inviati.append(messages[0].content)
        return iter([pezzo("Ok.")])

    monkeypatch.setattr(brain_module.ollama, "chat", finto_chat)
    "".join(Brain().ask("come si chiama il mio gatto?"))
    assert inviati[0].startswith("Sei Anri")
    assert "Ha un gatto di nome Pippo" in inviati[0]


def test_estrai_ricordi_a_fine_conversazione(monkeypatch, memoria_temporanea):
    memoria_temporanea.aggiungi("Il suo colore preferito è il verde")
    brain = Brain()
    brain.history = [
        Message(role="user", content="Studio ingegneria e ho un gatto, Pippo."),
        Message(role="assistant", content="Che bello!"),
    ]
    prompt_ricevuti = []

    def finto_chat(messages, **_):
        prompt_ricevuti.append(messages[0].content)
        testo = "\n".join(
            [
                "- Studia ingegneria",
                "- Ha un gatto di nome Pippo",
                "- Il suo colore preferito è il verde",
            ]
        )
        return SimpleNamespace(message=SimpleNamespace(content=testo))

    monkeypatch.setattr(brain_module.ollama, "chat", finto_chat)
    # Il ricordo già presente non viene duplicato
    assert brain.estrai_ricordi() == ["Studia ingegneria", "Ha un gatto di nome Pippo"]
    assert "Studio ingegneria e ho un gatto" in prompt_ricevuti[0]
    assert "Il suo colore preferito è il verde" in prompt_ricevuti[0]  # ricordi esistenti

    # Una seconda chiamata senza nuovi messaggi non rilegge la stessa conversazione
    assert brain.estrai_ricordi() == []
    assert len(prompt_ricevuti) == 1


def test_estrai_ricordi_niente(monkeypatch, memoria_temporanea):
    brain = Brain()
    brain.history = [Message(role="user", content="Che ore sono?")]
    monkeypatch.setattr(
        brain_module.ollama,
        "chat",
        lambda **_: SimpleNamespace(message=SimpleNamespace(content="NIENTE")),
    )
    assert brain.estrai_ricordi() == []
    assert memoria_temporanea.ricordi() == []


def test_reset(finto_ollama):
    finto_ollama([pezzo("Ok.")])
    brain = Brain()
    "".join(brain.ask("ciao"))
    brain.reset()
    assert brain.history == []
