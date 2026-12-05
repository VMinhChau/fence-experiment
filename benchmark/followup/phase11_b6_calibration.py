"""Check durable B6 memory recovery in the registered serial benchmark."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import gzip
import json
from itertools import product
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier

from benchmark.baselines.original import MemTxnRecovery
from benchmark.followup.b7_reader_conformance import policy_for
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.suite import simulate
from benchmark.model import Artifact, Envelope
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, C, INITIAL
from benchmark.scheduler import execute


class StaleMemoryRevision(Exception):
    """Another transaction changed the active map after it was observed."""


class SQLiteMemory:
    """Persist each active map preimage and its version update atomically."""

    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            mode, = db.execute("PRAGMA journal_mode=WAL").fetchone()
            if mode != "wal":
                raise ValueError("the B6 durable profile requires SQLite WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS revision (singleton INTEGER PRIMARY KEY CHECK(singleton = 1), value INTEGER NOT NULL);
                INSERT OR IGNORE INTO revision VALUES (1, 0);
                CREATE TABLE IF NOT EXISTS memory_write (
                    seq INTEGER PRIMARY KEY, version TEXT NOT NULL UNIQUE, key TEXT NOT NULL, preimage TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS active_memory (
                    key TEXT PRIMARY KEY, version TEXT NOT NULL REFERENCES memory_write(version)
                );
            """)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @staticmethod
    def active(db):
        return dict(db.execute("SELECT key, version FROM active_memory"))

    @staticmethod
    def advance(db, revision):
        changed = db.execute("UPDATE revision SET value=value+1 WHERE singleton=1 AND value=?", (revision,))
        if changed.rowcount != 1:
            raise StaleMemoryRevision(revision)

    def append(self, revision, key, version):
        with closing(self.connect()) as db, db:
            self.advance(db, revision)
            db.execute("INSERT INTO memory_write (version, key, preimage) VALUES (?, ?, ?)",
                       (version, key, json_text(self.active(db))))
            db.execute("INSERT INTO active_memory VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET version=excluded.version",
                       (key, version))
            return self.active(db)

    def restore_before(self, revision, version):
        with closing(self.connect()) as db, db:
            self.advance(db, revision)
            row = db.execute("SELECT seq, preimage FROM memory_write WHERE version=?", (version,)).fetchone()
            if row is None:
                raise KeyError(version)
            seq, preimage = row
            db.execute("DELETE FROM active_memory")
            db.execute("DELETE FROM memory_write WHERE seq>=?", (seq,))
            db.executemany("INSERT INTO active_memory VALUES (?, ?)", json.loads(preimage).items())
            return self.active(db)

    def snapshot(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            revision, = db.execute("SELECT value FROM revision").fetchone()
            writes = [{"version": version, "key": key, "preimage": json.loads(before)} for version, key, before in
                      db.execute("SELECT version, key, preimage FROM memory_write ORDER BY seq")]
            return {"active": self.active(db), "writes": writes, "revision": revision,
                    "foreign_key_errors": db.execute("PRAGMA foreign_key_check").fetchall()}


class DurableMemTxn(MemTxnRecovery):
    """Use reopened SQLite state for the local B6 active map and its rollback."""

    version = "b6-durable-active-map-candidate-v1"

    def __init__(self, policy, store):
        super().__init__(policy, INITIAL)
        self.store = store
        self.revision = 0

    def write_memory(self, artifact, sources):
        active = self.store.append(self.revision, artifact.envelope.target, artifact.artifact_id)
        super().write_memory(artifact, sources)
        self.active = active
        self.revision += 1

    def restore_before(self, index):
        active = self.store.restore_before(self.revision, self.writes[index].artifact.artifact_id)
        super().restore_before(index)
        self.active = active
        self.revision += 1


def storage_controls(root):
    store = SQLiteMemory(root / "restore.sqlite")
    for revision, (key, version) in enumerate((("x", "v0"), ("y", "v1"), ("x", "v2"), ("z", "v3"))):
        store.append(revision, key, version)
    before = store.snapshot()
    with closing(store.connect()) as db, db:
        db.execute("CREATE TRIGGER interrupt_restore BEFORE DELETE ON memory_write "
                   "BEGIN SELECT RAISE(ABORT, 'simulated restore interruption'); END")
    interrupted = False
    try:
        store.restore_before(4, "v2")
    except sqlite3.IntegrityError as error:
        if str(error) != "simulated restore interruption":
            raise
        interrupted = True
    unchanged = store.snapshot() == before
    with closing(store.connect()) as db, db:
        db.execute("DROP TRIGGER interrupt_restore")
    restored = store.restore_before(4, "v2")
    reopened = store.snapshot()
    recovery = {"interrupted": interrupted, "unchanged_after_interruption": unchanged, "after_reopen": reopened,
                "pass": interrupted and unchanged and restored == reopened["active"] == {"x": "v0", "y": "v1"}
                and reopened["revision"] == 5 and [x["version"] for x in reopened["writes"]] == ["v0", "v1"]
                and not reopened["foreign_key_errors"]}

    contested = SQLiteMemory(root / "contested.sqlite")
    ready = Barrier(2, timeout=5)

    def attempt(version):
        ready.wait()
        try:
            contested.append(0, "x", version)
        except StaleMemoryRevision:
            return "stale_revision", version
        return "committed", version

    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = sorted(workers.map(attempt, ("writer-a", "writer-b")))
    outcome = [status for status, _ in attempts]
    winner_stored = contested.snapshot()["active"] == {"x": attempts[0][1]}
    contention = {"outcomes": outcome, "winner_stored": winner_stored,
                  "pass": outcome == ["committed", "stale_revision"] and winner_stored
                  and contested.snapshot()["revision"] == 1}

    # The published chronology resolver is a separate contract. A local
    # scheduler arrival order deliberately disagrees with this control's time.
    adapter = DurableMemTxn(Policy("P1"), SQLiteMemory(root / "chronology.sqlite"))
    for name, source, value in (("newer", A, 17), ("older", C, 3)):
        adapter.observe_read(source, value, "worker")
        item = Artifact(name, Envelope("publish", "x", f"value:{value}"), "memory", "worker", (), frozenset({source}))
        adapter.observe(item)
    visible = adapter.store.snapshot()["active"]["x"]
    chronology = {"arrival_order": ["newer", "older"], "semantic_recency_oracle": "newer",
                  "stored_active": visible, "matches_semantic_recency": visible == "newer"}
    return {"recovery": recovery, "contention": contention, "chronology_diagnostic": chronology}


def execute_arm(case, seed, schedule, adapter):
    if schedule["runner"] == "serial":
        return execute(case["plan"], seed, adapter)
    return simulate(case["plan"], schedule["events"], adapter)


def evaluate(case, seed, schedule, policy_id, path):
    policy = policy_for(case["plan"], policy_id)
    legacy_adapter = MemTxnRecovery(policy, INITIAL)
    candidate_adapter = DurableMemTxn(policy, SQLiteMemory(path))
    legacy = execute_arm(case, seed, schedule, legacy_adapter)
    candidate = execute_arm(case, seed, schedule, candidate_adapter)
    state = candidate_adapter.store.snapshot()
    memory = candidate_adapter.trace_evidence(case["plan"].root, 1)
    same = (legacy.ledger == candidate.ledger and legacy.runtime == candidate.runtime
            and memory == legacy_adapter.trace_evidence(case["plan"].root, 1))
    replayed = {}
    consistent = True
    for write in state["writes"]:
        consistent &= replayed == write["preimage"]
        replayed[write["key"]] = write["version"]
    verdict = assess(case["gold"], policy_id, candidate.ledger)
    journal = memory["original_baseline"]["memory_journal"]
    writes = sum(event["event"] == "memory_write" for event in journal)
    recoveries = sum(event["event"] == candidate_adapter.restore_event for event in journal)
    persisted = (consistent and not state["foreign_key_errors"] and state["revision"] == writes + recoveries
                 and replayed == state["active"] == legacy_adapter.active)
    row = {"scenario_id": case["plan"].scenario, "seed": seed, "policy": policy_id, "mechanism": candidate_adapter.mechanism_id,
           "version": candidate_adapter.version, "fidelity": candidate_adapter.fidelity, "ack_contract": candidate_adapter.ack_kind,
           "ack": verdict.ack_status, "post_ack_violation": verdict.violation, "retained": len(verdict.retained),
           "regenerated": len(verdict.regenerated), "effects": len(verdict.effects), "replay_source_reads": candidate.replay_reads,
           "functional_errors": sum(not e["functional"] for e in verdict.effects), "same_ledger_and_decisions": same,
           "persisted_matches_ledger": persisted, "memory_writes": writes, "recoveries": recoveries}
    trace = {"run": row, "ledger": candidate.ledger, "decisions": candidate.runtime, "memory": memory,
             "persisted": state, "oracle": verdict}
    if not same:
        trace.update(legacy_ledger=legacy.ledger, legacy_decisions=legacy.runtime,
                     legacy_memory=legacy_adapter.trace_evidence(case["plan"].root, 1))
    return row, trace


def run(output, results):
    registered = matrix()
    archive = archived_metrics(results, MemTxnRecovery.mechanism_id)
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"scope": "synthetic-release-ledger-main", "mode": "G2-B6-calibration", "policies": POLICIES,
                "legacy_version": MemTxnRecovery.version, "candidate_version": DurableMemTxn.version,
                "candidate_fidelity": DurableMemTxn.fidelity, "main_cases": registered["main_cases"],
                "source_sha256": registered["source_sha256"], "storage": "SQLite WAL, one store per run"}
    (output / "registration.json").write_text(json_text(manifest, pretty=True) + "\n", encoding="utf-8")
    failures = []
    compared = set()
    totals = Counter()
    with TemporaryDirectory() as directory, (output / "runs.jsonl").open("x", encoding="utf-8") as rows, \
            (output / "traces.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as traces:
        root = Path(directory)
        controls = storage_controls(root)
        for case in registered["main_cases"]:
            name = case["plan"].scenario
            for (seed, schedule), policy in product(case["schedules"].items(), POLICIES):
                key = (name, seed, policy)
                row, trace = evaluate(case, seed, schedule, policy, root / f"{name}-{seed}-{policy}.sqlite")
                row["archive_match"] = None
                if key in archive:
                    compared.add(key)
                    row["archive_match"] = comparison_metrics(row) == archive[key]
                if (not row["same_ledger_and_decisions"] or not row["persisted_matches_ledger"]
                        or row["archive_match"] is False or row["ack"] != "VALID" or row["functional_errors"]):
                    failures.append(key)
                totals.update(pairs=1, equal_pairs=row["same_ledger_and_decisions"],
                              persisted_matches=row["persisted_matches_ledger"], archived_matches=row["archive_match"] is True,
                              effects=row["effects"], memory_writes=row["memory_writes"], recoveries=row["recoveries"],
                              post_ack_violation_runs=row["post_ack_violation"] is True)
                rows.write(json_text(row) + "\n")
                traces.write((json_text(trace) + "\n").encode())
    if compared != archive.keys():
        raise ValueError("Unmatched B6 archive keys")
    passed = not failures and controls["recovery"]["pass"] and controls["contention"]["pass"]
    summary = {"totals": totals, "failed_checks": failures, "controls": controls, "model_calls": 0,
               "decision": "CALIBRATED_MAIN_PROFILE" if passed else "HOLD"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B6 main calibration: {totals['equal_pairs']}/{totals['pairs']} equal pairs, "
          f"{totals['archived_matches']}/{len(archive)} archived matches, {len(failures)} failed run checks")
    return int(not passed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    return run(args.output, args.results)


if __name__ == "__main__":
    raise SystemExit(main())
