from functools import lru_cache

from groq import BadRequestError, Groq, GroqError, RateLimitError
from pydantic import BaseModel, ConfigDict, ValidationError

from config import GROQ_API_KEY, GROQ_MODEL
from vector_store import RetrievedChunk

SYSTEM_PROMPT = """\
You answer maintenance questions for plant technicians, using only the excerpts
you are given.

- If the excerpts do not contain the answer, set answerable to false and leave
  answer and sources empty. Do not use general knowledge, even if you are sure.
- Keep numbers, units and limits exactly as written.
- Be brief and direct.
"""


class LLMUnavailable(Exception):
    pass


class InvalidOutput(Exception):
    pass


class LLMAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answerable: bool
    answer: str
    sources: list[str]


@lru_cache
def _client() -> Groq:
    if not GROQ_API_KEY:
        raise LLMUnavailable("GROQ_API_KEY is not set, see .env.example")
    # the free tier has a per-minute limit; the client waits and retries on 429
    return Groq(api_key=GROQ_API_KEY, timeout=30, max_retries=5)


def _generate_once(question: str, chunks: list[RetrievedChunk]) -> LLMAnswer:
    excerpts = "\n\n".join(f"[{c.id}]\n{c.text}" for c in chunks)
    try:
        response = _client().chat.completions.create(
            model=GROQ_MODEL,
            temperature=0,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Excerpts:\n\n{excerpts}\n\nQuestion: {question}"},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "answer",
                    "strict": True,
                    "schema": LLMAnswer.model_json_schema(),
                },
            },
        )
    except RateLimitError as err:
        raise LLMUnavailable("Groq rate limit reached, try again later") from err
    except BadRequestError as err:
        # Groq answers 400 when the model's own output breaks the schema
        if "json_validate_failed" in str(err):
            raise InvalidOutput("model output did not match the schema") from err
        raise LLMUnavailable(str(err)) from err
    except GroqError as err:
        raise LLMUnavailable(str(err)) from err
    try:
        return LLMAnswer.model_validate_json(response.choices[0].message.content or "")
    except ValidationError as err:
        raise InvalidOutput(f"{err.error_count()} validation errors") from err


def generate(question: str, chunks: list[RetrievedChunk]) -> LLMAnswer:
    try:
        return _generate_once(question, chunks)
    except InvalidOutput:
        return _generate_once(question, chunks)  # usually fine the second time
