"""Web demo for both tasks. Run with: streamlit run app.py"""
import os
import sys
import tempfile
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError

ROOT = Path(__file__).parent
for folder in ("task-1-maintenance-agent", "task-4-rag-assistant"):
    if str(ROOT / folder) not in sys.path:
        sys.path.append(str(ROOT / folder))

# Settings come from .env locally and from the app's secrets when deployed.
# This has to happen before the imports below, because config.py reads them.
load_dotenv(ROOT / ".env")
try:
    for name in ("GROQ_API_KEY", "GROQ_MODEL"):
        if name in st.secrets:
            os.environ[name] = st.secrets[name]
except StreamlitSecretNotFoundError:
    pass

import database  # noqa: E402
from assistant import ask  # noqa: E402
from chunking import load_chunks  # noqa: E402
from classifier import classify  # noqa: E402
from config import DOCUMENTS_DIR  # noqa: E402
from vector_store import VectorStore  # noqa: E402

MAX_INPUT = 500


@st.cache_resource(show_spinner="Indexing the documents...")
def get_store() -> VectorStore:
    store = VectorStore()
    store.rebuild(load_chunks(DOCUMENTS_DIR))
    return store


def session_db() -> Path:
    """One database per visitor, so nobody sees complaints typed by someone else."""
    if "db" not in st.session_state:
        st.session_state.db = Path(tempfile.mkdtemp()) / "maintenance.db"
    return st.session_state.db


def maintenance_agent() -> None:
    st.write("Describe a problem with a machine. It gets a category and a priority, "
             "and is saved to a SQL database.")
    with st.form("complaint"):
        complaint = st.text_area("Complaint", max_chars=MAX_INPUT,
                                 placeholder="Motor is overheating and there is a burning smell")
        submitted = st.form_submit_button("Classify")

    if submitted and complaint.strip():
        with st.spinner("Classifying..."):
            record = database.save(classify(complaint), session_db())
        left, right = st.columns(2)
        left.metric("Category", record.category)
        right.metric("Priority", record.priority)
        if record.classified_by == "rules":
            st.info("The LLM was not available, so keyword rules were used.")
        st.json(record.model_dump())
    elif submitted:
        st.warning("Enter a complaint first.")

    if saved := database.fetch(db_path=session_db()):
        st.subheader("Saved in this session")
        st.dataframe([r.model_dump() for r in reversed(saved)], hide_index=True)


def rag_assistant() -> None:
    st.write("Ask about the conveyor, motors, sensors, hydraulic press, lockout procedure or "
             "maintenance schedule. Answers come only from the sample documents.")
    with st.form("question"):
        question = st.text_input("Question", max_chars=MAX_INPUT,
                                 placeholder="Why is my conveyor belt vibrating?")
        submitted = st.form_submit_button("Ask")

    if not submitted:
        return
    if not question.strip():
        st.warning("Enter a question first.")
        return

    store = get_store()
    with st.spinner("Searching the documents..."):
        result = ask(question.strip(), store)

    if result.status == "answered":
        st.write(result.answer)
        if result.safety:
            st.warning("**Safety notes from the cited sections**\n\n" + "\n\n".join(result.safety))
        st.caption("Sources: " + ", ".join(result.sources))
    elif result.status == "not_found":
        st.info(result.answer)
    else:
        st.error("The LLM is not available right now. The sections found are shown below.")

    st.subheader("Retrieved chunks")
    if not result.retrieved:
        st.write("None above the similarity threshold.")
    for chunk in result.retrieved:
        with st.expander(f"{chunk.id} (similarity {chunk.similarity:.2f})"):
            st.text(chunk.text)


st.set_page_config(page_title="Maintenance tools")
st.title("Maintenance tools")
agent_tab, rag_tab = st.tabs(["Maintenance agent", "Document assistant"])
with agent_tab:
    maintenance_agent()
with rag_tab:
    rag_assistant()
