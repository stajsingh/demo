"""Load the synthetic knowledge corpus into an operator-provided PostgreSQL database."""
import os
from pathlib import Path
import psycopg
from .retrieval import FixtureEmbeddings, Retriever


def main():
    embeddings = FixtureEmbeddings()
    corpus = Retriever(embeddings)
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute((Path(__file__).parents[1] / "schema.sql").read_text())
        for chunk in corpus.chunks:
            connection.execute(
                "INSERT INTO knowledge VALUES (%s,%s,%s,%s,%s,%s::vector) "
                "ON CONFLICT (id) DO UPDATE SET source=excluded.source,text=excluded.text,"
                "tenant=excluded.tenant,roles=excluded.roles,embedding=excluded.embedding",
                (chunk.id, chunk.source, chunk.text, chunk.tenant, chunk.roles,
                 str(embeddings.embed_query(chunk.text))),
            )


if __name__ == "__main__":
    main()
