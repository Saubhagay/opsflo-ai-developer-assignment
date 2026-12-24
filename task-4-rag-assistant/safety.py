import re

# Quoting the document is more dependable than asking the LLM for safety steps. It sometimes
# left them out, for example the lockout before checking conveyor rollers by hand.
SAFETY_WORDS = re.compile(
    r"\b(lock(ed)? out|padlock|own lock|isolat\w+|electricians?|zero voltage|extinguishers?"
    r"|press the emergency stop|never|do not|stored energy|under pressure|switch it off"
    r"|stop the (motor|press|machine)|refit all guards|wear hearing|safety glasses)\b",
    re.IGNORECASE,
)
STEP = re.compile(r"^\d+\.\s+")


def safety_notes(chunk_text: str) -> list[str]:
    """Quote the sentences in a chunk that contain a safety word.

    Numbered steps are quoted all together or not at all, because half a lockout
    procedure looks like a complete one.
    """
    lines = [line.strip() for line in chunk_text.split("\n")[1:]]  # skip the heading
    steps = [line for line in lines if STEP.match(line)]
    quote_steps = any(SAFETY_WORDS.search(step) for step in steps)

    notes = []
    for line in lines:
        if STEP.match(line):
            if quote_steps:
                notes.append(line)
        else:
            notes += [s for s in re.split(r"(?<=\.)\s+", line) if SAFETY_WORDS.search(s)]
    return notes
