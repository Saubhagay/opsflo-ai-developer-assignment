# Task 1: Maintenance Agent

Takes a maintenance complaint in plain language, assigns a category and a priority, prints JSON and stores it in SQLite.

```
complaint -> LLM (JSON schema) -> Pydantic check -> safety rule -> SQLite
                  |                     |
                  +--- on failure ------+--> keyword rules
```

## Usage

Setup is in the [main README](../README.md).

```bash
python main.py "Conveyor belt is making a squealing noise"
python main.py                              # interactive
python main.py --file samples/complaints.txt
python main.py --list --priority High       # read back from the database
```

```json
{
  "id": 1,
  "complaint": "Motor is overheating and there is a burning smell",
  "category": "Electrical",
  "priority": "High",
  "reason": "Motor overheating and burning smell suggests an electrical fault posing safety risk",
  "classified_by": "llm",
  "created_at": "2026-12-24T09:14:43+00:00"
}
```

## How it works

- `prompt.py` defines the categories and priorities.
- `classifier.py` calls the LLM. Invalid output is retried once. If that fails, or the LLM can't be reached, keyword rules classify the complaint so that it is never lost. `classified_by` records which one was used.
- Words such as "smoke" or "spark" always give High priority, even if the model says otherwise.
- `database.py` stores the record. The table has CHECK constraints on category and priority.

## Results

`python eval/evaluate.py` scores 30 labelled complaints, made up for this project:

| | Category | Priority |
|---|---|---|
| Keyword rules | 27/30 | 22/30 |
| LLM + safety rule | 29/30 | 29/30 |

The first LLM run got 26/30 on priority, because the prompt didn't say how to rate vague complaints. That was added, and the test was run again on the same complaints, so the second number is somewhat optimistic. The two misses are in [samples/evaluation.txt](samples/evaluation.txt).

The evaluation makes 30 requests. Groq's limit for this model was 10 a minute and 100 a day at the time, so it takes a few minutes.

## Samples

- [complaints.txt](samples/complaints.txt): input, including a vague complaint and one that tries to override the prompt
- [output.json](samples/output.json): the result, run with `GROQ_MODEL=openai/gpt-oss-20b` because the daily limit of the default model was used up
- [output_without_llm.json](samples/output_without_llm.json): the same input with no API key, using the rules only
