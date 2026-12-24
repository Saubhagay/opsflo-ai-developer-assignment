import logging
import os
import re
from functools import lru_cache

from groq import BadRequestError, Groq, GroqError, RateLimitError
from pydantic import ValidationError

from models import Classification, MaintenanceRecord
from prompt import SYSTEM_PROMPT

log = logging.getLogger(__name__)

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_ATTEMPTS = 2


class LLMUnavailable(Exception):
    pass


class RateLimited(LLMUnavailable):
    pass


class InvalidOutput(Exception):
    pass


# Checked in order. Sensor goes first because "motor temperature sensor is dead"
# is a sensor fault, even though it also mentions a motor.
CATEGORY_KEYWORDS = {
    "Sensor": ["sensor", "reading", "gauge", "thermocouple", "calibration", "display"],
    "Electrical": ["wiring", "wire", "motor", "breaker", "fuse", "voltage", "power",
                   "short circuit", "control panel", "spark"],
    "Mechanical": ["belt", "bearing", "gear", "roller", "pump", "valve", "leak",
                   "vibrat", "shaft", "hydraulic", "grinding", "jam"],
}

SAFETY_KEYWORDS = ["smoke", "smoking", "spark", "fire", "burning", "electric shock",
                   "shocked", "gas leak", "exposed wire", "injur"]
STOPPED_KEYWORDS = ["stopped", "not working", "won't start", "will not start",
                    "shut down", "broke down", "dead"]
MINOR_KEYWORDS = ["minor", "slight", "small", "paint", "cosmetic", "faded", "label"]


def _find(keywords: list[str], text: str) -> str | None:
    """First keyword that starts a word in text, so "fire" doesn't match "misfire"."""
    for keyword in keywords:
        if re.search(rf"\b{re.escape(keyword)}", text, re.IGNORECASE):
            return keyword
    return None


def classify_with_rules(complaint: str) -> Classification:
    category, matched = "Unknown", None
    for name, keywords in CATEGORY_KEYWORDS.items():
        if matched := _find(keywords, complaint):
            category = name
            break

    if _find(SAFETY_KEYWORDS + STOPPED_KEYWORDS, complaint):
        priority = "High"
    elif _find(MINOR_KEYWORDS, complaint):
        priority = "Low"
    else:
        priority = "Medium"

    reason = f"Matched keyword '{matched}'." if matched else "No category keyword matched."
    return Classification(reason=reason, category=category, priority=priority)


@lru_cache
def _client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise LLMUnavailable("GROQ_API_KEY is not set, see .env.example")
    return Groq(api_key=api_key, timeout=30)


def _call_model(complaint: str, model: str, retries: int) -> Classification:
    try:
        response = _client().with_options(max_retries=retries).chat.completions.create(
            model=model,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Complaint: {complaint}"},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "classification",
                    "strict": True,
                    "schema": Classification.model_json_schema(),
                },
            },
        )
    except RateLimitError as err:
        raise RateLimited("Groq rate limit reached, try again later") from err
    except BadRequestError as err:
        # Groq answers 400 when the model's own output breaks the schema
        if "json_validate_failed" in str(err):
            raise InvalidOutput("model output did not match the schema") from err
        raise LLMUnavailable(str(err)) from err
    except GroqError as err:
        raise LLMUnavailable(str(err)) from err
    try:
        return Classification.model_validate_json(response.choices[0].message.content or "")
    except ValidationError as err:
        raise InvalidOutput(f"{err.error_count()} validation errors") from err


def classify_with_llm(complaint: str) -> Classification:
    """Use the first model in GROQ_MODEL that is not over its rate limit."""
    models = [m.strip() for m in os.getenv("GROQ_MODEL", DEFAULT_MODEL).split(",")]
    for model in models[:-1]:
        try:
            return _call_model(complaint, model, retries=0)
        except RateLimited:
            continue
    # nothing left to switch to, so let the client wait out a per-minute limit
    return _call_model(complaint, models[-1], retries=5)


def apply_safety_rule(complaint: str, result: Classification) -> Classification:
    """Smoke, sparks and the like are always High, whatever the model said."""
    keyword = _find(SAFETY_KEYWORDS, complaint)
    if keyword is None or result.priority == "High":
        return result
    return result.model_copy(update={
        "priority": "High",
        "reason": f"{result.reason} [Raised from {result.priority}: mentions '{keyword}']",
    })


def classify(complaint: str) -> MaintenanceRecord:
    complaint = complaint.strip()
    if not complaint:
        raise ValueError("Complaint is empty")

    result, source = None, "llm"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            result = classify_with_llm(complaint)
            break
        except InvalidOutput as err:
            log.warning("Attempt %d: invalid model output (%s)", attempt, err)
        except LLMUnavailable as err:
            # the client has already retried connection problems, so don't loop again
            log.warning("LLM unavailable: %s", err)
            break

    if result is None:
        log.warning("Using keyword rules instead")
        result, source = classify_with_rules(complaint), "rules"

    result = apply_safety_rule(complaint, result)
    return MaintenanceRecord(complaint=complaint, classified_by=source, **result.model_dump())
