"""Transactional local storage for originals, derived text and provenance."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from document_intelligence.ingestion import Document, IngestionError, ingest


class StorageError(Exception):
    """The local registry is unavailable or unreadable."""


class Summary(BaseModel):
    id: str
    name: str
    ingested_at: datetime
    pages: int
    chunks: int
    warnings: dict[int, str]


class Registry:
    def __init__(self, directory: Path) -> None:
        self.path = directory / "documents.sqlite3"

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
                db.execute(
                    """CREATE TABLE IF NOT EXISTS documents (
                        id TEXT PRIMARY KEY,
                        summary TEXT NOT NULL,
                        evidence TEXT NOT NULL,
                        original BLOB NOT NULL
                    )"""
                )
                db.execute("PRAGMA foreign_keys=ON")
                db.execute(
                    """CREATE TABLE IF NOT EXISTS features (
                        document_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
                        kind TEXT, fingerprint TEXT, payload TEXT, built_at TEXT,
                        PRIMARY KEY (document_id, kind)
                    )"""
                )
                yield db
        except (sqlite3.Error, OSError, ValidationError) as exc:
            raise StorageError("storage_unavailable") from exc

    def add(self, data: bytes, name: str) -> Summary:
        """Refresh the complete record on duplicate content, keeping a single row."""
        if (
            not name.lower().endswith(".pdf")
            or "/" in name
            or "\\" in name
            or not name.isprintable()
            or not 5 <= len(name) <= 160
        ):
            raise IngestionError("invalid_name")
        doc = ingest(data)
        summary = Summary(
            id=doc.id,
            name=name,
            ingested_at=datetime.now(UTC),
            pages=len(doc.pages),
            chunks=sum(len(p.chunks) for p in doc.pages),
            warnings={p.number: p.warning for p in doc.pages if p.warning},
        )
        with self._connection() as db:
            db.execute("DELETE FROM features WHERE document_id=?", (doc.id,))
            db.execute(
                """INSERT INTO documents VALUES (?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET summary=excluded.summary,
                                                 evidence=excluded.evidence""",
                (doc.id, summary.model_dump_json(), doc.model_dump_json(), data),
            )
        return summary

    def recent(self) -> list[Summary]:
        with self._connection() as db:
            rows = db.execute(
                """SELECT summary FROM documents
                   ORDER BY json_extract(summary, '$.ingested_at') DESC, id LIMIT 50"""
            )
            return [Summary.model_validate_json(row[0]) for row in rows]

    def get(self, document_id: str) -> Document | None:
        with self._connection() as db:
            row = db.execute("SELECT evidence FROM documents WHERE id=?", (document_id,)).fetchone()
            return Document.model_validate_json(row[0]) if row else None

    def selected(self, ids: list[str]) -> list[Document]:
        """Take one SQLite snapshot, without loading original PDF bytes."""
        if not 2 <= len(ids) <= 5 or len(set(ids)) != len(ids):
            raise IngestionError("invalid_selection")
        with self._connection() as db:
            rows = db.execute(
                "SELECT evidence FROM documents "
                "WHERE id IN (SELECT value FROM json_each(?)) ORDER BY id",
                (json.dumps(ids),),
            )
            docs = [Document.model_validate_json(row[0]) for row in rows]
        if len(docs) != len(ids):
            raise IngestionError("document_not_found")
        return docs

    def original(self, document_id: str) -> bytes | None:
        with self._connection() as db:
            row = db.execute("SELECT original FROM documents WHERE id=?", (document_id,)).fetchone()
            return row[0] if row else None

    def feature(self, doc_id: str, kind: str, fingerprint: str) -> str | None:
        with self._connection() as db:
            row = db.execute(
                "SELECT payload FROM features WHERE document_id=? AND kind=? AND fingerprint=?",
                (doc_id, kind, fingerprint),
            ).fetchone()
            return row[0] if row else None

    def save_feature(self, doc_id: str, kind: str, fingerprint: str, data: str) -> None:
        with self._connection() as db:
            db.execute(
                "INSERT OR REPLACE INTO features VALUES (?, ?, ?, ?, ?)",
                (doc_id, kind, fingerprint, data, datetime.now(UTC).isoformat()),
            )

    def delete(self, document_id: str) -> bool:
        """Remove one PDF and its evidence in the same transaction."""
        with self._connection() as db:
            return db.execute("DELETE FROM documents WHERE id=?", (document_id,)).rowcount == 1
