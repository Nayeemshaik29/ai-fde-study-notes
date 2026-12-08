"""PostgreSQL + pgvector storage. Every search is filtered by the caller's groups."""
import re

import psycopg
from psycopg import sql


def vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


class Store:
    def __init__(self, database_url: str, schema: str = "kb"):
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
            raise ValueError("bad schema name")
        self.database_url, self.schema = database_url, schema

    def connect(self) -> psycopg.Connection:
        db = psycopg.connect(self.database_url, autocommit=True, connect_timeout=5)
        db.execute(sql.SQL("SET search_path TO {}, public").format(sql.Identifier(self.schema)))
        return db

    def migrate(self, dimensions: int) -> None:
        with self.connect() as db:
            db.execute("CREATE EXTENSION IF NOT EXISTS vector")
            db.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self.schema)))
            db.execute(f"""CREATE TABLE IF NOT EXISTS documents (
                source text PRIMARY KEY, content_hash text NOT NULL, allowed_groups text[] NOT NULL)""")
            db.execute(f"""CREATE TABLE IF NOT EXISTS chunks (
                id bigserial PRIMARY KEY,
                source text NOT NULL REFERENCES documents(source) ON DELETE CASCADE,
                section text NOT NULL, content text NOT NULL, embedding vector({int(dimensions)}) NOT NULL,
                tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED)""")
            db.execute("CREATE INDEX IF NOT EXISTS chunks_embedding ON chunks USING hnsw (embedding vector_cosine_ops)")
            db.execute("CREATE INDEX IF NOT EXISTS chunks_tsv ON chunks USING gin (tsv)")

    def search(self, query_text: str, query_vector: list[float], groups: list[str], k: int = 4) -> list[dict]:
        """Hybrid search with reciprocal rank fusion. The ACL condition is inside BOTH queries."""
        words = " OR ".join(re.findall(r"[A-Za-z0-9-]+", query_text)) or "nothing"
        vec = vector_literal(query_vector)
        acl = "FROM chunks c JOIN documents d USING (source) WHERE d.allowed_groups && %(groups)s::text[]"
        params = {"groups": groups, "vec": vec, "words": words}
        with self.connect() as db:
            by_vector = db.execute(
                f"SELECT c.id, c.source, c.section, c.content, 1 - (c.embedding <=> %(vec)s::vector) {acl} "
                "ORDER BY c.embedding <=> %(vec)s::vector LIMIT 10", params).fetchall()
            by_words = db.execute(
                f"SELECT c.id, c.source, c.section, c.content, 1 - (c.embedding <=> %(vec)s::vector) {acl} "
                "AND c.tsv @@ websearch_to_tsquery('english', %(words)s) "
                "ORDER BY ts_rank(c.tsv, websearch_to_tsquery('english', %(words)s)) DESC LIMIT 10",
                params).fetchall()
        fused: dict[int, float] = {}
        rows = {}
        for results in (by_vector, by_words):
            for rank, row in enumerate(results, 1):
                fused[row[0]] = fused.get(row[0], 0.0) + 1 / (60 + rank)
                rows[row[0]] = row
        top = sorted(fused, key=fused.get, reverse=True)[:k]
        return [{"source": rows[i][1], "section": rows[i][2], "content": rows[i][3],
                 "similarity": float(rows[i][4])} for i in top]
