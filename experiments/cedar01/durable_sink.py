"""Single-sink CEDAR-01 gate with a durable revocation and effect order."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Iterator


@dataclass(frozen=True)
class Effect:
    effect_id: str
    operation: str
    target: str
    outcome: str
    evidence: tuple[str, ...]

    def encode(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))


class DurableSink:
    def __init__(self, path: Path) -> None:
        self.path = path
        with closing(self.connect()) as db, db:
            mode = db.execute("PRAGMA journal_mode = WAL").fetchone()[0]
            if mode != "wal":
                raise RuntimeError(f"Expected SQLite WAL, got {mode}")
            db.executescript("""
                CREATE TABLE authority(root TEXT PRIMARY KEY, epoch INTEGER NOT NULL, live INTEGER NOT NULL);
                CREATE TABLE evidence(id TEXT PRIMARY KEY, root TEXT UNIQUE, epoch INTEGER NOT NULL, score INTEGER NOT NULL);
                CREATE TABLE staged(id TEXT PRIMARY KEY, envelope TEXT NOT NULL, support TEXT);
                CREATE TABLE journal(seq INTEGER PRIMARY KEY, kind TEXT NOT NULL,
                    subject TEXT NOT NULL, result TEXT, envelope TEXT);
                CREATE TABLE effects(id TEXT PRIMARY KEY, candidate TEXT NOT NULL,
                    envelope TEXT NOT NULL, seq INTEGER UNIQUE NOT NULL REFERENCES journal(seq));
            """)
            db.executemany("INSERT INTO authority VALUES (?, 0, 1)", [("A",), ("B",), ("C",)])
            db.executemany("INSERT INTO evidence VALUES (?, ?, 0, ?)", [
                ("E_A", "A", 90), ("E_B", "B", 85), ("E_C", "C", 95),
            ])

    def connect(self, timeout: float = 5) -> sqlite3.Connection:
        db = sqlite3.connect(self.path, timeout=timeout)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous = FULL")
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @contextmanager
    def writer(self, timeout: float = 5) -> Iterator[sqlite3.Connection]:
        with closing(self.connect(timeout)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def stage(self, candidate: str, effect: Effect, support: tuple[tuple[str, int], ...] | None) -> None:
        with self.writer() as db:
            db.execute("INSERT INTO staged VALUES (?, ?, ?)",
                       (candidate, effect.encode(), json.dumps(support) if support else None))

    def revoke(self, root: str, *, timeout: float = 5) -> int:
        with self.writer(timeout) as db:
            updated = db.execute("UPDATE authority SET epoch = epoch + 1, live = 0 WHERE root = ? AND live = 1",
                                 (root,))
            if updated.rowcount != 1:
                raise ValueError(f"No live authority for {root}")
            db.execute("INSERT INTO journal(kind, subject) VALUES ('CUT', ?)", (root,))
            ack = db.execute("INSERT INTO journal(kind, subject) VALUES ('ACK', ?)", (root,)).lastrowid
        # Returning the ACK requires the barrier transaction to have committed.
        return ack

    def commit(self, candidate: str, effect: Effect, *, before_write: Callable[[], None] | None = None) -> str:
        envelope = effect.encode()
        with self.writer() as db:
            result = self.validate(db, candidate, effect.effect_id, envelope)
            if result == "accepted" and before_write is not None:
                before_write()
            seq = db.execute("INSERT INTO journal(kind, subject, result, envelope) VALUES ('ATTEMPT', ?, ?, ?)",
                             (candidate, result, envelope)).lastrowid
            if result == "accepted":
                db.execute("INSERT INTO effects VALUES (?, ?, ?, ?)", (effect.effect_id, candidate, envelope, seq))
        return result

    def validate(self, db: sqlite3.Connection, candidate: str, effect_id: str, envelope: str) -> str:
        stage = db.execute("SELECT id, envelope, support FROM staged WHERE id = ?", (candidate,)).fetchone()
        if stage is None or stage["envelope"] != envelope:
            return "binding_mismatch"
        previous = db.execute("SELECT candidate FROM effects WHERE id = ?", (effect_id,)).fetchone()
        if previous is not None:
            return "duplicate" if previous["candidate"] == candidate else "effect_already_written"
        return self.validate_support(db, stage)

    def validate_support(self, db: sqlite3.Connection, stage: sqlite3.Row) -> str:
        if stage["support"] is None:
            return "unknown_support"
        for root, epoch in json.loads(stage["support"]):
            current = db.execute("SELECT epoch, live FROM authority WHERE root = ?", (root,)).fetchone()
            if current is None or current["epoch"] != epoch or not current["live"]:
                return "stale_support"
        return "accepted"
