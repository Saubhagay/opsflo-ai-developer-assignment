import sqlite3

import pytest
from pydantic import ValidationError

import classifier
import database
from models import Classification, MaintenanceRecord


def fake_llm(monkeypatch, *outputs):
    """Each call returns the next output, or raises it if it is an exception."""
    remaining = list(outputs)

    def call(_complaint):
        output = remaining.pop(0)
        if isinstance(output, Exception):
            raise output
        return Classification.model_validate(output)

    monkeypatch.setattr(classifier, "classify_with_llm", call)


GOOD = {"reason": "Belt noise.", "category": "Mechanical", "priority": "Medium"}
BAD = {"reason": "Belt noise.", "category": "Belt", "priority": "Urgent"}
INVALID = classifier.InvalidOutput("bad json")


def test_unlisted_labels_are_rejected():
    with pytest.raises(ValidationError):
        Classification.model_validate(BAD)


def test_bad_output_is_retried(monkeypatch):
    fake_llm(monkeypatch, INVALID, GOOD)
    record = classifier.classify("belt is noisy")
    assert (record.category, record.classified_by) == ("Mechanical", "llm")


@pytest.mark.parametrize("outputs", [(INVALID, INVALID), (classifier.LLMUnavailable("down"),)])
def test_falls_back_to_rules(monkeypatch, outputs):
    fake_llm(monkeypatch, *outputs)
    record = classifier.classify("conveyor belt is noisy")
    assert (record.category, record.classified_by) == ("Mechanical", "rules")


def test_safety_words_override_a_low_priority(monkeypatch):
    fake_llm(monkeypatch, {**GOOD, "priority": "Low"})
    record = classifier.classify("a bit of smoke from the gearbox")
    assert record.priority == "High"
    assert "Raised from Low" in record.reason


def test_empty_complaint_is_rejected():
    with pytest.raises(ValueError):
        classifier.classify("   ")


def test_save_and_filter(tmp_path):
    db = tmp_path / "test.db"
    text = "'); DROP TABLE maintenance_complaints; --"
    for priority in ("Low", "High"):
        database.save(MaintenanceRecord(complaint=text, category="Unknown", priority=priority,
                                        reason="x", classified_by="rules"), db)
    assert len(database.fetch(db_path=db)) == 2
    [high] = database.fetch("High", db)
    assert (high.id, high.complaint) == (2, text)


def test_database_rejects_unknown_category(tmp_path):
    record = MaintenanceRecord.model_construct(
        id=None, complaint="x", category="Plumbing", priority="Low", reason="x",
        classified_by="llm", created_at="2026-01-01")
    with pytest.raises(sqlite3.IntegrityError):
        database.save(record, tmp_path / "test.db")
