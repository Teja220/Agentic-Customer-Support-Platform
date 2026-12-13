"""Markdown -> chunk -> embed -> pgvector ingestion pipeline (blueprint section 16).

Run with:
    python -m app.rag.ingest

Chunks are kept small and structured: one chunk per markdown H2 section,
tagged with (document, section, version, effective_date) metadata so the
decision node can cite exactly what it relied on.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from app.database.connection import session_scope
from app.database.models import PolicyChunk
from app.rag.embeddings import embed_documents

KNOWLEDGE_BASE_DIR = Path(__file__).resolve().parent.parent.parent / "knowledge_base"

FRONT_MATTER_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)
SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


@dataclass
class Chunk:
    document: str
    section: str
    version: str
    effective_date: str | None
    content: str


def _parse_front_matter(raw: str) -> tuple[dict, str]:
    match = FRONT_MATTER_RE.match(raw)
    if not match:
        return {}, raw

    meta_block, body = match.groups()
    meta: dict[str, str] = {}
    for line in meta_block.strip().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, body


def _split_sections(document: str, body: str) -> list[tuple[str, str]]:
    """Split a markdown body into (section_title, section_text) by H2 headers."""

    headers = list(SECTION_RE.finditer(body))

    if not headers:
        return [("overview", body.strip())]

    sections: list[tuple[str, str]] = []

    intro = body[: headers[0].start()].strip()
    if intro:
        sections.append(("overview", intro))

    for i, header in enumerate(headers):
        title = header.group(1).strip().lower().replace(" ", "_")
        start = header.end()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(body)
        section_text = body[start:end].strip()
        sections.append((title, f"## {header.group(1).strip()}\n\n{section_text}"))

    return sections


def load_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []

    for path in sorted(KNOWLEDGE_BASE_DIR.glob("*.md")):
        document = path.stem
        raw = path.read_text(encoding="utf-8")
        meta, body = _parse_front_matter(raw)

        version = meta.get("version", "unversioned")
        effective_date = meta.get("effective_date")

        for section, text in _split_sections(document, body):
            if text.strip():
                chunks.append(
                    Chunk(
                        document=document,
                        section=section,
                        version=version,
                        effective_date=effective_date,
                        content=text.strip(),
                    )
                )

    return chunks


def ingest() -> int:
    chunks = load_chunks()
    if not chunks:
        return 0

    embeddings = embed_documents([c.content for c in chunks])

    documents = {c.document for c in chunks}

    with session_scope() as session:
        # Re-ingesting a document replaces all of its chunks so stale
        # sections from a previous version don't linger in the vector store.
        session.query(PolicyChunk).filter(PolicyChunk.document.in_(documents)).delete(
            synchronize_session=False
        )

        for chunk, embedding in zip(chunks, embeddings, strict=True):
            session.add(
                PolicyChunk(
                    document=chunk.document,
                    section=chunk.section,
                    version=chunk.version,
                    effective_date=chunk.effective_date,
                    content=chunk.content,
                    embedding=embedding,
                )
            )

    return len(chunks)


if __name__ == "__main__":
    count = ingest()
    print(f"Ingested {count} policy chunks from {KNOWLEDGE_BASE_DIR}")
