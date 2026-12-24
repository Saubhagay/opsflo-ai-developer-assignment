"""Compare the LLM classifier with the keyword rules on hand-labelled complaints."""
import csv
import sys
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from classifier import classify, classify_with_rules  # noqa: E402


def score(name, predict, rows):
    category_hits = priority_hits = 0
    misses = []
    for row in rows:
        result = predict(row["complaint"])
        category_ok = result.category == row["category"]
        priority_ok = result.priority == row["priority"]
        category_hits += category_ok
        priority_hits += priority_ok
        if not (category_ok and priority_ok):
            misses.append(f"  {row['complaint']}\n"
                          f"    expected {row['category']}/{row['priority']}, "
                          f"got {result.category}/{result.priority}")
    print(f"{name}: category {category_hits}/{len(rows)}, priority {priority_hits}/{len(rows)}")
    print("\n".join(misses), end="\n\n")


def predict_llm(complaint):
    record = classify(complaint)
    if record.classified_by != "llm":
        sys.exit("The LLM did not answer, so this would score the rules twice. See the warning above.")
    return record


if __name__ == "__main__":
    load_dotenv(find_dotenv())
    sys.stdout.reconfigure(encoding="utf-8")
    with open(HERE / "labelled_complaints.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    score("Rules", classify_with_rules, rows)
    score("LLM + safety rule", predict_llm, rows)
