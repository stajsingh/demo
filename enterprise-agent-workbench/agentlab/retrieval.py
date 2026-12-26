"""FAISS demonstration plus a parameterized, prefiltered pgvector alternative."""
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import faiss
import numpy as np
from langchain_core.embeddings import Embeddings

from .security import Principal, allowed, require_safe


class FixtureEmbeddings(Embeddings):
    """Deterministic token hashing for offline tests. This is not a semantic model."""
    dimensions = 128

    def embed_query(self, text: str) -> list[float]:
        values = [0.0] * self.dimensions
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            index = int.from_bytes(sha256(token.encode()).digest()[:4], "big") % self.dimensions
            values[index] += 1
        norm = math.sqrt(sum(v * v for v in values)) or 1
        return [v / norm for v in values]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    text: str
    tenant: str
    roles: list[str]


class Retriever:
    def __init__(self, embeddings: Embeddings, path: Path | None = None):
        self.embeddings = embeddings
        path = path or Path(__file__).parents[1] / "data" / "knowledge.json"
        self.chunks = [Chunk(**row) for row in json.loads(path.read_text())]
        self.indexes = {}
        for chunk in self.chunks:
            require_safe(chunk.text)

    def search(self, question: str, principal: Principal, limit: int = 3) -> list[Chunk]:
        # Filter before embedding or indexing to keep unauthorized text out of retrieval.
        visible = [c for c in self.chunks if allowed(principal, c.tenant, c.roles)]
        if not visible:
            return []
        key = tuple(c.id for c in visible)
        if key not in self.indexes:
            matrix = np.asarray(self.embeddings.embed_documents([c.text for c in visible]), dtype="float32")
            faiss.normalize_L2(matrix)
            index = faiss.IndexFlatIP(matrix.shape[1])
            index.add(matrix)
            self.indexes[key] = index
        index = self.indexes[key]
        query = np.asarray([self.embeddings.embed_query(question)], dtype="float32")
        faiss.normalize_L2(query)
        scores, ids = index.search(query, min(limit, len(visible)))
        return [visible[i] for score, i in zip(scores[0], ids[0]) if score > 0.05]


class PgRetriever:
    """Use a migrated database populated with the same embedding model as queries."""
    def __init__(self, connection, embeddings: Embeddings):
        self.connection = connection
        self.embeddings = embeddings

    def search(self, question: str, principal: Principal, limit: int = 3) -> list[Chunk]:
        vector = self.embeddings.embed_query(question)
        with self.connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, source, text, tenant, roles FROM knowledge "
                "WHERE tenant = %s AND roles && %s::text[] "
                "ORDER BY embedding <=> %s::vector LIMIT %s",
                (principal.tenant, list(principal.roles), str(vector), limit),
            )
            return [Chunk(*row) for row in cursor.fetchall()]
