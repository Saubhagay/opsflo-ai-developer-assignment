"""Check retrieval, answers and refusals on a fixed set of questions."""
import json
import sys
import tempfile
import unicodedata
from pathlib import Path

HERE = Path(__file__).parent
LOG_FILE = HERE.parent / "logs" / "eval_log.jsonl"
sys.path.insert(0, str(HERE.parent))

from assistant import ask  # noqa: E402
from chunking import load_chunks  # noqa: E402
from config import DOCUMENTS_DIR  # noqa: E402
from vector_store import VectorStore  # noqa: E402


def plain(text):
    """Models like to put no-break spaces between numbers and units."""
    return unicodedata.normalize("NFKC", text).lower()


def has_fact(fact, reply):
    """A fact like "dry|dried" lists accepted wordings."""
    return any(plain(option) in plain(reply) for option in fact.split("|"))


def main():
    cases = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    store = VectorStore(tempfile.mkdtemp())  # leaves the app's own index alone
    store.rebuild(load_chunks(DOCUMENTS_DIR))
    LOG_FILE.unlink(missing_ok=True)

    retrieved = answered = refused = 0
    in_scope = [c for c in cases if c["source"]]
    out_of_scope = [c for c in cases if not c["source"]]

    # unfiltered scores, to judge whether MIN_SIMILARITY is sensible
    for case in cases:
        case["top"] = store.search(case["question"], k=1, min_similarity=-1)[0].similarity

    for case in in_scope:
        result = ask(case["question"], store, LOG_FILE)
        found = any(c.id == case["source"] for c in result.retrieved)
        reply = " ".join([result.answer, *result.safety])
        missing = [f for f in case["facts"] if not has_fact(f, reply)]
        correct = result.status == "answered" and not missing
        retrieved += found
        answered += correct
        print(f"{'ok  ' if found and correct else 'MISS'} {case['top']:.3f}  {case['question']}")
        if not (found and correct):
            print(f"       {result.status}, missing {missing}: {reply}")

    for case in out_of_scope:
        result = ask(case["question"], store, LOG_FILE)
        correct = result.status == "not_found"
        refused += correct
        stage = "before LLM" if not result.retrieved else "by LLM"
        print(f"{'ok  ' if correct else 'MISS'} {case['top']:.3f}  {case['question']}"
              f"  ({'refused ' + stage if correct else result.status + ': ' + result.answer})")

    print(f"\nRight section retrieved:  {retrieved}/{len(in_scope)}")
    print(f"Answer has the key facts: {answered}/{len(in_scope)}")
    print(f"Out-of-scope refused:     {refused}/{len(out_of_scope)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
