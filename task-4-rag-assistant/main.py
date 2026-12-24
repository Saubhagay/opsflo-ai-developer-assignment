import argparse
import sys

from assistant import Result, ask
from chunking import load_chunks
from config import DOCUMENTS_DIR
from vector_store import VectorStore


def show(result: Result) -> None:
    print(f"\nQuestion: {result.question}\n\nRetrieved chunks:")
    for chunk in result.retrieved:
        print(f"\n  [{chunk.id}] similarity {chunk.similarity:.3f}")
        print("    " + chunk.text.replace("\n", "\n    "))
    if not result.retrieved:
        print("  none above the similarity threshold")
    print(f"\nAnswer: {result.answer}")
    if result.safety:
        print("Safety notes from the cited sections:")
        for note in result.safety:
            print(f"  - {note}")
    if result.sources:
        print(f"Sources: {', '.join(result.sources)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about the maintenance documents.")
    parser.add_argument("question", nargs="?", help="leave out for interactive mode")
    parser.add_argument("--ingest", action="store_true",
                        help="rebuild the index (needed after editing the documents)")
    args = parser.parse_args()

    store = VectorStore()
    if args.ingest or store.count() == 0:
        chunks = load_chunks(DOCUMENTS_DIR)
        store.rebuild(chunks)
        print(f"Indexed {len(chunks)} chunks.")
        if args.ingest and not args.question:
            return

    if args.question:
        show(ask(args.question, store))
    else:
        print("Ask a maintenance question (empty line to quit).")
        while question := input("\n> ").strip():
            show(ask(question, store))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    main()
