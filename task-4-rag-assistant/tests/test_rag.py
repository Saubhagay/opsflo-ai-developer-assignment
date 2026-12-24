import json

import pytest

import assistant
from chunking import chunk_document, load_chunks
from config import CHUNK_SIZE, DOCUMENTS_DIR
from llm import InvalidOutput, LLMAnswer
from safety import safety_notes
from vector_store import RetrievedChunk, VectorStore

CHUNK = RetrievedChunk(id="manual.md#1", text="Sag is 10 mm.", similarity=0.8)


class FakeStore:
    def __init__(self, *chunks):
        self.chunks = list(chunks)

    def search(self, _question):
        return self.chunks


def fake_reply(monkeypatch, **fields):
    monkeypatch.setattr(assistant.llm, "generate", lambda _q, _c: LLMAnswer(**fields))


def test_chunks_follow_headings_and_keep_them_in_the_text():
    chunks = chunk_document("m.md", "# Pump\n\n## Daily\nCheck oil.\n\n## Weekly\nClean it.")
    assert [c.section for c in chunks] == ["Daily", "Weekly"]
    assert chunks[0].text == "Pump - Daily\nCheck oil."


def test_long_sections_are_split():
    chunks = chunk_document("m.md", "# Pump\n\n## Daily\n" + "Check the oil level. " * 100)
    assert len(chunks) > 1
    assert all(len(c.text) <= CHUNK_SIZE + len("Pump - Daily\n") for c in chunks)


def test_no_llm_call_when_nothing_is_retrieved(monkeypatch, tmp_path):
    monkeypatch.setattr(assistant.llm, "generate", lambda *_: pytest.fail("LLM was called"))
    assert assistant.ask("q", FakeStore(), tmp_path / "log").status == "not_found"


def test_made_up_sources_are_dropped(monkeypatch, tmp_path):
    fake_reply(monkeypatch, answerable=True, answer="10 mm", sources=["manual.md#1", "other.md#9"])
    result = assistant.ask("q", FakeStore(CHUNK), tmp_path / "log")
    assert (result.status, result.sources) == ("answered", ["manual.md#1"])


def test_safety_notes_are_quoted_from_cited_chunks_only(monkeypatch, tmp_path):
    cited = RetrievedChunk("a.md#1", "Belt - Vibration\nLock out the conveyor. Spin each roller.", 0.8)
    other = RetrievedChunk("b.md#1", "Motor - Heat\nNever use water.", 0.5)
    fake_reply(monkeypatch, answerable=True, answer="Spin each roller.", sources=["a.md#1"])
    result = assistant.ask("q", FakeStore(cited, other), tmp_path / "log")
    assert result.safety == ["Lock out the conveyor."]


def test_numbered_safety_steps_are_quoted_as_a_whole():
    text = "Safety - Before repair\n1. Tell the operator.\n2. Fit your own padlock.\n3. Try to start it."
    assert len(safety_notes(text)) == 3
    assert safety_notes("Belt - Tracking\n1. Clean the pulley.\n2. Run the belt.") == []


def test_answer_without_a_real_source_is_refused(monkeypatch, tmp_path):
    fake_reply(monkeypatch, answerable=True, answer="42", sources=["other.md#9"])
    assert assistant.ask("q", FakeStore(CHUNK), tmp_path / "log").status == "not_found"


def test_llm_failure_still_returns_and_logs_the_chunks(monkeypatch, tmp_path):
    def fail(*_):
        raise assistant.llm.LLMUnavailable("down")

    monkeypatch.setattr(assistant.llm, "generate", fail)
    log = tmp_path / "log"
    assert assistant.ask("q", FakeStore(CHUNK), log).status == "error"
    entry = json.loads(log.read_text(encoding="utf-8"))
    assert entry["retrieved"][0]["id"] == "manual.md#1"


def test_invalid_output_is_retried_once(monkeypatch):
    good = LLMAnswer(answerable=True, answer="10 mm", sources=["manual.md#1"])
    outputs = [InvalidOutput("bad json"), good]

    def once(*_):
        output = outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return output

    monkeypatch.setattr(assistant.llm, "_generate_once", once)
    assert assistant.llm.generate("q", [CHUNK]) is good


def test_next_model_is_used_when_one_is_rate_limited(monkeypatch):
    good = LLMAnswer(answerable=True, answer="10 mm", sources=["manual.md#1"])
    tried = []

    def call(_question, _chunks, model, retries):
        tried.append(model)
        if model == "first":
            raise assistant.llm.RateLimited("limit")
        return good

    monkeypatch.setattr(assistant.llm, "GROQ_MODEL", "first, second")
    monkeypatch.setattr(assistant.llm, "_call_model", call)
    assert assistant.llm.generate("q", [CHUNK]) is good
    assert tried == ["first", "second"]


def test_search_finds_the_right_document(tmp_path):
    """Uses the real embedding model, so the first run downloads it (about 80 MB)."""
    store = VectorStore(tmp_path / "db")
    store.rebuild(load_chunks(DOCUMENTS_DIR))
    assert store.search("belt sag limits")[0].id.startswith("conveyor_belt_manual.md")
    assert store.search("Who invented the telephone?") == []
