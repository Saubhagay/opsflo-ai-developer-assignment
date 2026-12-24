from dataclasses import dataclass
from pathlib import Path

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from config import CHUNK_OVERLAP, CHUNK_SIZE


@dataclass
class Chunk:
    id: str
    source: str
    section: str
    text: str


def chunk_document(source: str, markdown: str) -> list[Chunk]:
    """Split on headings first, then by length if a section is too long."""
    by_heading = MarkdownHeaderTextSplitter([("#", "title"), ("##", "section")])
    by_length = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

    chunks = []
    for part in by_length.split_documents(by_heading.split_text(markdown)):
        title = part.metadata.get("title", source)
        section = part.metadata.get("section", "")
        chunks.append(Chunk(
            id=f"{source}#{len(chunks) + 1}",
            source=source,
            section=section,
            # A section like "Daily" means little alone, so keep its headings with it.
            text=f"{title} - {section}\n{part.page_content}",
        ))
    return chunks


def load_chunks(folder: Path) -> list[Chunk]:
    files = sorted(folder.glob("*.md"))
    if not files:
        raise FileNotFoundError(f"No .md files in {folder}")
    return [c for f in files for c in chunk_document(f.name, f.read_text(encoding="utf-8"))]
