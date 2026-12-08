"""Incremental ingestion: add new files, re-embed changed ones, delete removed ones.

Each Markdown file starts with a line:  groups: staff, hr
Run: python -m kb.ingest data
"""
import hashlib
import pathlib
import re
import sys

from kb.config import Settings
from kb.models import Models, OpenAICompatibleModels
from kb.store import Store, vector_literal


def parse(text: str) -> tuple[list[str], list[tuple[str, str]]]:
    first, _, body = text.partition("\n")
    if not first.startswith("groups:"):
        raise ValueError("file must start with 'groups: ...' so nothing is public by accident")
    groups = [g.strip() for g in first.removeprefix("groups:").split(",") if g.strip()]
    title, chunks = "", []
    for block in re.split(r"(?m)^(?=#)", body):
        if not block.strip():
            continue
        heading, _, rest = block.partition("\n")
        name = heading.lstrip("#").strip()
        if heading.startswith("# "):
            title = name
        words = rest.split()
        for start in range(0, len(words), 100):
            piece = " ".join(words[max(start - 20, 0):start + 100])      # 20 words of overlap
            chunks.append((name, f"{title} > {name}: {piece}"))
    return groups, chunks


def ingest(folder: pathlib.Path, store: Store, models: Models) -> dict:
    files = {p.name: p.read_text() for p in sorted(folder.glob("*.md"))}
    store.migrate(len(models.embed_query("dimension probe")))
    stats = {"added_or_updated": 0, "unchanged": 0, "deleted": 0}
    with store.connect() as db:
        known = dict(db.execute("SELECT source, content_hash FROM documents").fetchall())
        for source in set(known) - set(files):
            db.execute("DELETE FROM documents WHERE source = %s", (source,))      # chunks cascade
            stats["deleted"] += 1
        for source, text in files.items():
            digest = hashlib.sha256(text.encode()).hexdigest()
            if known.get(source) == digest:
                stats["unchanged"] += 1
                continue
            groups, chunks = parse(text)
            vectors = models.embed_documents([c[1] for c in chunks])   # embed BEFORE deleting anything
            with db.transaction():                                     # readers never see half a document
                db.execute("DELETE FROM documents WHERE source = %s", (source,))
                db.execute("INSERT INTO documents VALUES (%s, %s, %s)", (source, digest, groups))
                for (section, content), vector in zip(chunks, vectors):
                    db.execute("INSERT INTO chunks (source, section, content, embedding) "
                               "VALUES (%s, %s, %s, %s::vector)",
                               (source, section, content, vector_literal(vector)))
            stats["added_or_updated"] += 1
    return stats


if __name__ == "__main__":
    settings = Settings()
    folder = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "data")
    print(ingest(folder, Store(settings.database_url, settings.schema), OpenAICompatibleModels(settings)))
