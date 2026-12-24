# Assumptions, trade-offs and production notes

## Assumptions

**Task 1**
- A complaint describes one fault. If it mentions several, it gets the category of the most likely cause.
- Priority means: High = danger to people or equipment stopped, Medium = running but degraded, Low = no effect on production. The assignment doesn't define the levels, so this definition is an assumption.
- "Unknown" is a valid answer. A wrong category sends the wrong technician, so the prompt tells the model not to guess.

**Task 4**
- The documents are the only source of truth. They were created for this assignment, and the values in them are illustrative, not real maintenance guidance.
- Refusing is better than a plausible guess, because a wrong torque or pressure value can hurt someone.
- Documents are in English and in Markdown.

## Trade-offs

| Choice | Instead of | Why |
|---|---|---|
| Open-weight model on Groq's free tier | A local model | Nothing heavy to install, and it can be deployed on a small server. The downsides are tight rate limits, and that complaints and document excerpts leave the machine. |
| Groq's own client | LangChain agents and chains | Each task makes one LLM call, so the prompt and response stay visible in the code. LangChain is only used for text splitting. |
| JSON schema output, then Pydantic | Asking for JSON in the prompt | The labels are constrained while the model generates, then checked again in code. |
| Keyword rules as a fallback | Failing when the LLM is down | A complaint should never be lost. `classified_by` shows which rows came from the rules. |
| Safety keywords force High priority | Trusting the model alone | A missed fire costs more than a false alarm. The downside is that "no smoke seen" is also raised to High. |
| Splitting on headings | Fixed-size chunks | Each section covers one topic, so a chunk stays a complete procedure. This relies on well-structured documents. |
| MiniLM embeddings (built into Chroma) | A larger embedding model | Small and runs on CPU without PyTorch. Good enough for 27 chunks, but English only. |
| Quoting safety steps in code | Asking the LLM for them | The LLM sometimes left them out. Quoting can't forget or reword, but it depends on a word list. |
| Similarity cutoff of 0.25 | Always passing the top 6 chunks | Clearly unrelated questions never reach the LLM. It can't catch near misses (see the Task 4 README), so the LLM also has to be able to refuse. |

## Improvements for production

**Both**
- Put them behind an API with authentication, and move from SQLite to PostgreSQL.
- Run the evaluations in CI, on real complaints and questions labelled by technicians. The current test sets are small and were made for this project.
- Track latency, fallback rate and refusal rate.

**Task 1**
- Let a supervisor correct the labels, and use the corrections as new evaluation data.
- Link complaints to an equipment ID and detect duplicate reports of the same fault.
- Queue complaints that fell back to the rules and classify them again when the LLM is back.

**Task 4**
- Combine vector search with keyword search. Embeddings are poor at telling part numbers apart, such as HP-60 and HP-90.
- Check that each number in an answer appears in the cited chunk. At the moment the code only checks that the cited chunk was retrieved.
- Support PDFs and document versions, and re-index only what changed.
