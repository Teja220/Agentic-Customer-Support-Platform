"""Policy retrieval over pgvector (blueprint section 17).

The decision node should never blindly trust retrieval — every hit carries
its document/section/version so the proposed action can cite exactly what
policy text it relied on, and evaluators can check retrieval relevance.
"""

from app.database.connection import session_scope
from app.database.models import PolicyChunk
from app.rag.embeddings import embed_text


def retrieve_policy(query: str, k: int = 4) -> list[dict]:
    query_embedding = embed_text(query)

    with session_scope() as session:
        rows = (
            session.query(
                PolicyChunk,
                PolicyChunk.embedding.cosine_distance(query_embedding).label("distance"),
            )
            .order_by("distance")
            .limit(k)
            .all()
        )

        return [
            {
                "document": chunk.document,
                "section": chunk.section,
                "version": chunk.version,
                "effective_date": chunk.effective_date,
                "content": chunk.content,
                "relevance": 1 - float(distance),
            }
            for chunk, distance in rows
        ]
