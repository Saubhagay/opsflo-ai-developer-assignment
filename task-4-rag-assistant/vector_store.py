from dataclasses import dataclass

import chromadb
from chromadb.config import Settings
from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

from chunking import Chunk
from config import MIN_SIMILARITY, TOP_K, VECTOR_DB_DIR

COLLECTION = "maintenance_docs"


@dataclass
class RetrievedChunk:
    id: str
    text: str
    similarity: float


class VectorStore:
    def __init__(self, path=VECTOR_DB_DIR):
        self._client = chromadb.PersistentClient(
            path=str(path), settings=Settings(anonymized_telemetry=False))
        self._open()

    def _open(self) -> None:
        self._collection = self._client.get_or_create_collection(
            COLLECTION,
            embedding_function=DefaultEmbeddingFunction(),  # all-MiniLM-L6-v2, runs locally
            configuration={"hnsw": {"space": "cosine"}},
        )

    def count(self) -> int:
        return self._collection.count()

    def rebuild(self, chunks: list[Chunk]) -> None:
        """Start from empty, so text removed from the documents doesn't linger."""
        self._client.delete_collection(COLLECTION)
        self._open()
        self._collection.add(
            ids=[c.id for c in chunks],
            documents=[c.text for c in chunks],
            metadatas=[{"source": c.source, "section": c.section} for c in chunks],
        )

    def search(self, question: str, k: int = TOP_K,
               min_similarity: float = MIN_SIMILARITY) -> list[RetrievedChunk]:
        found = self._collection.query(query_texts=[question], n_results=k)
        hits = [
            RetrievedChunk(id=id_, text=text, similarity=round(1 - distance, 3))
            for id_, text, distance in zip(
                found["ids"][0], found["documents"][0], found["distances"][0])
        ]
        return [h for h in hits if h.similarity >= min_similarity]
