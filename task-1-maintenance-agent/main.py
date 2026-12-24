import argparse
import json
import logging
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

import database
from classifier import classify
from models import MaintenanceRecord


def show(records: list[MaintenanceRecord]) -> None:
    print(json.dumps([r.model_dump() for r in records], indent=2, ensure_ascii=False))


def process(complaint: str) -> MaintenanceRecord:
    return database.save(classify(complaint))


def interactive() -> None:
    print("Describe the problem (empty line to quit).")
    while complaint := input("> ").strip():
        print(process(complaint).model_dump_json(indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Classify maintenance complaints and store them.")
    parser.add_argument("complaint", nargs="?", help="leave out for interactive mode")
    parser.add_argument("--file", type=Path, help="text file with one complaint per line")
    parser.add_argument("--list", action="store_true", help="show stored complaints")
    parser.add_argument("--priority", choices=["Low", "Medium", "High"], help="filter for --list")
    args = parser.parse_args()

    if args.list:
        show(database.fetch(args.priority))
    elif args.file:
        lines = args.file.read_text(encoding="utf-8").splitlines()
        show([process(line) for line in lines if line.strip()])
    elif args.complaint is not None:
        if not args.complaint.strip():
            parser.error("complaint is empty")
        print(process(args.complaint).model_dump_json(indent=2))
    else:
        interactive()


if __name__ == "__main__":
    load_dotenv(find_dotenv())
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    main()
