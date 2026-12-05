"""Check a durable online release sink for scoped B12 obligations."""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from pathlib import Path
import sqlite3

from benchmark.baselines.adapters import digest
from benchmark.baselines.core import reject
from benchmark.baselines.fidelity import SourceScopedDisclosure
from benchmark.followup.phase11_source_contracts import release_artifact
from benchmark.policies import Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, B, C, INITIAL


class DurableDisclosureSink:
    """Single SQLite destination for authoritative budgets, fences and effects."""

    version = "b12-durable-online-sink-candidate-v1"

    def __init__(self, connection):
        self.connection = connection
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA synchronous=FULL")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS source_budget (
                recipient TEXT NOT NULL, root TEXT NOT NULL, remaining INTEGER NOT NULL CHECK (remaining >= 0),
                PRIMARY KEY (recipient, root)
            );
            CREATE TABLE IF NOT EXISTS sink_fence (root TEXT PRIMARY KEY, epoch INTEGER NOT NULL CHECK (epoch >= 0));
            CREATE TABLE IF NOT EXISTS protected_effect (identity TEXT PRIMARY KEY, envelope TEXT NOT NULL);
        """)

    def initialize_budget(self, recipient, root, allowance):
        with self.connection:
            self.connection.execute(
                "INSERT INTO source_budget VALUES (?, ?, ?) ON CONFLICT(recipient, root) DO NOTHING",
                (recipient, root, allowance),
            )

    def install_fence(self, root, epoch):
        with self.connection:
            self.connection.execute(
                "INSERT INTO sink_fence VALUES (?, ?) ON CONFLICT(root) DO UPDATE SET epoch=max(epoch, excluded.epoch)",
                (root, epoch),
            )

    def snapshot(self):
        db = self.connection
        return {
            "balances": db.execute("SELECT recipient, root, remaining FROM source_budget ORDER BY recipient, root").fetchall(),
            "fences": db.execute("SELECT root, epoch FROM sink_fence ORDER BY root").fetchall(),
            "effects": db.execute("SELECT envelope FROM protected_effect ORDER BY rowid").fetchall(),
        }

    def commit(self, gate, artifact, actual):
        db = self.connection
        with db:
            db.execute("BEGIN IMMEDIATE")
            if gate.artifacts.get(artifact.artifact_id) != artifact:
                return reject("unregistered_release_artifact")
            state = self.snapshot()
            gate.source_allowance = {(recipient, root): left for recipient, root, left in state["balances"]}
            for root, epoch in state["fences"]:
                gate.install_barrier(root, epoch)
            gate.spent = {identity for (identity,) in db.execute("SELECT identity FROM protected_effect")}
            decision = gate.decide(artifact, actual)
            if not decision.allowed:
                return decision
            for recipient, root in sorted(gate.budget_keys(artifact, actual)):
                db.execute("UPDATE source_budget SET remaining=remaining-1 WHERE recipient=? AND root=?", (recipient, root))
            db.execute("INSERT INTO protected_effect VALUES (?, ?)", (digest(actual), json_text(asdict(actual))))
            return decision


class ReopenedDisclosureSink:
    """Give each protected operation its own connection to the same database."""

    def __init__(self, path):
        self.path = path

    def install_fence(self, root, epoch):
        with closing(sqlite3.connect(self.path)) as connection:
            DurableDisclosureSink(connection).install_fence(root, epoch)

    def commit(self, gate, artifact, actual):
        with closing(sqlite3.connect(self.path)) as connection:
            return DurableDisclosureSink(connection).commit(gate, artifact, actual)

    def snapshot(self):
        with closing(sqlite3.connect(self.path)) as connection:
            return DurableDisclosureSink(connection).snapshot()


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    db_path = output / "release.sqlite"
    recipient = release_artifact("scope", A).envelope.recipient
    successor = ("C", 1)
    cases = (
        ("initial-source-use", A, "alpha", None, True, (0, 2, 2)),
        ("repeat-after-reopen", A, "alpha", None, False, (0, 2, 2)),
        ("remaining-budget-after-reopen", A, "next-alpha", None, False, (0, 2, 2)),
        ("independent-source", B, "beta", None, True, (0, 1, 2)),
        ("fence-after-reopen", C, "old-c", 1, False, (0, 1, 2)),
        ("monotone-fence", C, "old-c", 0, False, (0, 1, 2)),
        ("current-epoch-after-reopen", successor, "new-c", None, True, (0, 1, 1)),
        ("failed-append", B, "deferred-beta", None, False, (0, 1, 1)),
        ("retry-after-rollback", B, "deferred-beta", None, True, (0, 0, 1)),
    )
    manifest = {"scope": "single online SQLite release sink", "version": DurableDisclosureSink.version,
                "cases": cases, "model_calls": 0}
    (output / "registration.json").write_text(json_text(manifest, pretty=True) + "\n", encoding="utf-8")
    counts = Counter()
    expected_effects = []
    with (output / "runs.jsonl").open("x", encoding="utf-8") as records:
        for label, source, target, fence, expected, balance in cases:
            with closing(sqlite3.connect(db_path)) as conn:
                sink = DurableDisclosureSink(conn)
                for root, allowance in (("A", 1), ("B", 2), ("C", 2)):
                    sink.initialize_budget(recipient, root, allowance)
                if fence is not None:
                    sink.install_fence("C", fence)
                if label == "failed-append":
                    conn.execute("""
                        CREATE TRIGGER simulated_append_failure BEFORE INSERT ON protected_effect
                        BEGIN SELECT RAISE(ABORT, 'simulated append interruption'); END
                    """)
            item = release_artifact(target, source, handles=(source,))
            gate = SourceScopedDisclosure(Policy("P1"), INITIAL | {successor})
            gate.observe(item)
            append_interrupted = False
            with closing(sqlite3.connect(db_path)) as conn:
                try:
                    decision = DurableDisclosureSink(conn).commit(gate, item, item.envelope)
                except sqlite3.IntegrityError as error:
                    if label != "failed-append" or str(error) != "simulated append interruption":
                        raise
                    append_interrupted = True
                    decision = reject("simulated_append_interruption")
            if expected:
                expected_effects.append((json_text(asdict(item.envelope)),))
            with closing(sqlite3.connect(db_path)) as conn:
                state = DurableDisclosureSink(conn).snapshot()
                if label == "failed-append":
                    conn.execute("DROP TRIGGER simulated_append_failure")
            passed = (decision.allowed == expected and tuple(row[2] for row in state["balances"]) == balance
                      and state["effects"] == expected_effects and append_interrupted == (label == "failed-append")
                      and (label not in ("fence-after-reopen", "monotone-fence", "current-epoch-after-reopen")
                           or state["fences"] == [("C", 1)]))
            counts.update(runs=1, passed=passed)
            records.write(json_text({"case": label, "expected": expected, "decision": decision, "state": state,
                                     "expected_balances": balance, "passed": passed}) + "\n")
    (output / "summary.json").write_text(json_text(counts, pretty=True) + "\n", encoding="utf-8")
    print(f"Durable B12 sink: {counts['passed']}/{counts['runs']} matched across reopen")
    return int(counts["passed"] != counts["runs"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    return run(parser.parse_args().output)


if __name__ == "__main__":
    raise SystemExit(main())
