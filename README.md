# OpsFlo AI Developer Assessment

Two command-line tools for industrial maintenance:

- **[Task 1: Maintenance Agent](task-1-maintenance-agent/)** classifies a complaint by category and priority, returns JSON and stores it in SQLite.
- **[Task 4: RAG Assistant](task-4-rag-assistant/)** answers questions from a set of maintenance documents, shows the chunks it used, and refuses when the answer isn't there.

The LLM is `gpt-oss-120b`, an open-weight model, on Groq's free tier. Embeddings run locally. Assumptions, trade-offs and production improvements are in [DESIGN.md](DESIGN.md).

## Setup

You need Python 3.11+ and a free API key from [Groq](https://console.groq.com).

```bash
python -m venv venv
venv\Scripts\activate         # Windows
source venv/bin/activate      # macOS / Linux
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and put your key in it. Without a key, Task 1 falls back to keyword rules and Task 4 shows only the retrieved chunks.

The free tier allowed 100 requests a day for the default model when this was written. If you reach the limit, set `GROQ_MODEL=openai/gpt-oss-20b` in `.env`, which has its own limit.

Then:

```bash
cd task-1-maintenance-agent
python main.py "Motor is overheating and there is a burning smell"

cd ../task-4-rag-assistant
python main.py "How much sag should the conveyor belt have?"
```

## Tests

Run these inside either task folder:

```bash
python -m pytest              # unit tests, no LLM needed
python eval/evaluate.py       # quality check against the real LLM
```
