"""Keyword index storage and lookup for local notes.

The index lives in a single SQLite file with two tables: one row per note
and one row per (term, note) pair. Scoring is a small tf-idf variant that
keeps the whole thing readable and dependency free.
"""

from __future__ import annotations

import math
import re
import sqlite3
from pathlib import Path

TOKEN_RE = re.compile(r"[a-z0-9]+")
SUFFIXES = ("notes", "note", "ing", "ed", "es", "s")
NOTE_SUFFIXES = (".md", ".txt", ".rst")

STOPWORDS = frozenset(
    {
        "the", "a", "an", "and", "or", "of", "to", "in", "is", "it",
        "for", "on", "with", "as", "at", "by", "this", "that", "be",
    }
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    body TEXT NOT NULL,
    length INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS postings (
    term TEXT NOT NULL,
    doc_id INTEGER NOT NULL,
    tf INTEGER NOT NULL,
    PRIMARY KEY (term, doc_id)
);
CREATE INDEX IF NOT EXISTS postings_term_idx ON postings (term);
"""


def iter_notes(root: Path):
    """Yield note paths below root in a stable order."""
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in NOTE_SUFFIXES:
            yield path


def stem(token: str) -> str:
    """Trim a few common English suffixes so forms collapse together."""
    for suffix in SUFFIXES:
        if len(token) > len(suffix) + 2 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def tokenize(text: str):
    """Lowercase, split, drop stopwords and short tokens, then stem."""
    tokens = []
    for raw in TOKEN_RE.findall(text.lower()):
        if raw in STOPWORDS or len(raw) < 2:
            continue
        tokens.append(stem(raw))
    return tokens


def connect(db_path: Path) -> sqlite3.Connection:
    """Open the index file, creating parent directories and tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def reset(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM postings")
    conn.execute("DELETE FROM documents")
    conn.commit()


def index_note(conn: sqlite3.Connection, path: Path, root: Path) -> int:
    """Store one note and its term counts, returning the distinct term count."""
    body = path.read_text(encoding="utf-8", errors="replace")
    tokens = tokenize(body)
    rel = path.relative_to(root).as_posix()
    cur = conn.execute(
        "INSERT OR REPLACE INTO documents (path, body, length) VALUES (?, ?, ?)",
        (rel, body, max(len(tokens), 1)),
    )
    doc_id = cur.lastrowid
    counts = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    conn.executemany(
        "INSERT OR REPLACE INTO postings (term, doc_id, tf) VALUES (?, ?, ?)",
        [(term, doc_id, tf) for term, tf in sorted(counts.items())],
    )
    return len(counts)


def build(root: Path, db_path: Path) -> dict:
    """Rebuild the index for every note under root."""
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    conn = connect(db_path)
    try:
        reset(conn)
        notes = 0
        terms = 0
        for path in iter_notes(root):
            terms += index_note(conn, path, root)
            notes += 1
        conn.commit()
        return {"notes": notes, "terms": terms, "db": str(db_path)}
    finally:
        conn.close()


def document_count(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()
    return int(row["n"])


def preview(body: str, width: int = 80) -> str:
    """Flatten a note body into a single short preview line."""
    flat = " ".join(body.split())
    return flat if len(flat) <= width else flat[: width - 3] + "..."


def search(conn: sqlite3.Connection, query: str, limit: int = 5):
    """Return the top-k notes for a free text query, best score first."""
    terms = sorted(set(tokenize(query)))
    total = document_count(conn)
    if not terms or total == 0:
        return []
    lengths = {
        row["id"]: row["length"]
        for row in conn.execute("SELECT id, length FROM documents")
    }
    scores = {}
    for term in terms:
        rows = conn.execute(
            "SELECT doc_id, tf FROM postings WHERE term = ?", (term,)
        ).fetchall()
        if not rows:
            continue
        idf = math.log(1.0 + total / len(rows))
        for row in rows:
            weight = idf * (1.0 + math.log(row["tf"]))
            normaliser = math.sqrt(lengths[row["doc_id"]])
            scores[row["doc_id"]] = scores.get(row["doc_id"], 0.0) + weight / normaliser
    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[: max(limit, 1)]
    results = []
    for doc_id, score in ranked:
        row = conn.execute(
            "SELECT path, body FROM documents WHERE id = ?", (doc_id,)
        ).fetchone()
        results.append(
            {
                "path": row["path"],
                "score": round(score, 4),
                "preview": preview(row["body"]),
            }
        )
    return results
