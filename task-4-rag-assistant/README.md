# Task 4: RAG Assistant

Answers maintenance questions from the files in `documents/`, shows the chunks it used, and refuses when the documents don't have the answer.

```
documents -> split by heading -> MiniLM embeddings -> ChromaDB
question  -> embedding -> top 6 chunks -> drop those under 0.25 similarity -> LLM -> check sources -> add safety notes -> answer
```

## Usage

Setup is in the [main README](../README.md). The first run downloads the embedding model (about 80 MB) and builds the index.

```bash
python main.py "How much sag should the conveyor belt have?"
python main.py                  # interactive
python main.py --ingest         # rebuild the index after editing documents
```

The retrieved chunks are printed with every answer, and each question is logged to `logs/retrieval_log.jsonl`.

## How it works

- `chunking.py` splits each document on its headings, so a chunk is one complete procedure. Sections over 800 characters would be split further. The headings stay in the chunk text, because a section called "Daily" means little alone.
- `vector_store.py` embeds the chunks locally and searches by cosine similarity.
- `llm.py` asks for JSON with `answerable`, `answer` and `sources`. Invalid output is retried once.
- `safety.py` quotes the safety sentences from the cited sections, word for word.
- `assistant.py` decides what to return. It refuses if nothing relevant was retrieved, if the model says the excerpts don't cover the question, or if the cited sources weren't among the retrieved chunks.

## Results

`python eval/evaluate.py` checks the retrieved section, the key facts in the answer, and refusals. Each run led to a change:

| Run | Model | Right section | Key facts | Refused |
|---|---|---|---|---|
| 1. First version | gpt-oss-120b | not measured | 12/14 | 6/6 |
| 2. 6 chunks instead of 4 | gpt-oss-120b | 14/14 | 14/14 | 6/6 |
| 3. LLM lists safety steps, one new question | gpt-oss-20b | 15/15 | 14/15 | 6/6 |
| 4. Code quotes safety steps | gpt-oss-20b | 15/15 | 14/15 | 6/6 |

- **Run 1:** "What must I do before starting a repair?" was answered with protective equipment and no lockout steps. The right section ranked 5th and only 4 chunks were used, so it was raised to 6. The check had only compared file names, so it reported the retrieval as correct. It now compares sections. The other miss was a bug in the check.
- **After run 2:** a new question, "How long do I wait before opening a drive panel?", got "10 minutes" without the instruction to confirm zero voltage first. The LLM was then told to list the safety steps in a separate field.
- **Run 3:** that fixed the question, but the answer about conveyor vibration said to check the rollers by hand and left out the lockout. The check hadn't covered this, so it passed. Safety steps no longer depend on the LLM: `safety.py` now quotes the safety sentences from the cited section. The one counted miss was invalid JSON from the model, which is now retried once.
- **Run 4:** the miss is a correct answer that said "dried" where the check expected "dry". The check now accepts both.

These changes were made using the same questions, so the scores show that the fixes work, not how the assistant would do on new ones. Runs 3 and 4 used the smaller model because of Groq's daily limit.

## Known limits

- Safety notes are found with a word list written for these documents. New documents may need more words, and if the LLM cites the wrong section, the notes come from the wrong section too.
- The similarity cutoff only stops clearly unrelated questions. "What is the working pressure of the HP-90 press?" scores 0.72 because the documents describe an HP-60, so refusing it depends on the LLM.
- Paraphrasing can drift. For finding a hydraulic leak, the document says to hold cardboard near the hose. One answer said to do it "to feel for escaping oil", which the document doesn't say. The source check can't catch this, so the retrieved text is always shown next to the answer.

## Samples

- [questions.txt](samples/questions.txt) and [output.json](samples/output.json): three answered and two refused questions, with the retrieved chunks
- [evaluation.txt](samples/evaluation.txt): full output of run 4
