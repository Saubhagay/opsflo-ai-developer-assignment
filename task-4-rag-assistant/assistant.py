import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

import llm
from config import LOG_FILE
from safety import safety_notes
from vector_store import RetrievedChunk, VectorStore

NOT_FOUND = "The maintenance documents don't contain enough information to answer this."


@dataclass
class Result:
    question: str
    status: str  # answered, not_found or error
    answer: str
    safety: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    retrieved: list[RetrievedChunk] = field(default_factory=list)


def _answer(question: str, chunks: list[RetrievedChunk]) -> Result:
    if not chunks:  # nothing relevant, so don't give the LLM a chance to improvise
        return Result(question, "not_found", NOT_FOUND)

    try:
        reply = llm.generate(question, chunks)
    except (llm.LLMUnavailable, llm.InvalidOutput) as err:
        return Result(question, "error", f"No usable answer from the LLM: {err}",
                      retrieved=chunks)

    # Only accept sources that were really retrieved. An answer without any is unsupported.
    retrieved_ids = {c.id for c in chunks}
    sources = [s for s in dict.fromkeys(s.strip("[] ") for s in reply.sources)
               if s in retrieved_ids]
    if not reply.answerable or not reply.answer.strip() or not sources:
        return Result(question, "not_found", NOT_FOUND, retrieved=chunks)
    safety = [note for c in chunks if c.id in sources for note in safety_notes(c.text)]
    return Result(question, "answered", reply.answer.strip(), safety, sources, chunks)


def ask(question: str, store: VectorStore, log_file=LOG_FILE) -> Result:
    result = _answer(question, store.search(question))
    log_file.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **asdict(result)}
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return result
