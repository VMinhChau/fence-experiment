"""Check B4's snapshot selection and restore in the registered benchmark."""

import argparse
from collections import Counter
from contextlib import closing
import gzip
from itertools import product
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from benchmark.baselines.original import ChronoMemRollback
from benchmark.followup.b7_reader_conformance import policy_for
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.phase11_source_contracts import HISTORIES
from benchmark.followup.suite import simulate
from benchmark.model import Artifact, Envelope
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL
from benchmark.scheduler import execute


class SnapshotHistory:
    """Each version contains a complete active map. HEAD selects the visible state."""

    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE versions (position INTEGER PRIMARY KEY, version TEXT UNIQUE, snapshot TEXT NOT NULL);
                INSERT INTO versions VALUES (0, NULL, '{}');
                CREATE TABLE head (
                    singleton INTEGER PRIMARY KEY CHECK (singleton=1),
                    position INTEGER NOT NULL REFERENCES versions(position)
                );
                INSERT INTO head VALUES (1, 0);
            """)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def append(self, key, version):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            position, snapshot = db.execute("SELECT v.position, v.snapshot FROM versions v JOIN head h USING(position)").fetchone()
            active = json.loads(snapshot)
            active[key] = version
            db.execute("INSERT INTO versions VALUES (?, ?, ?)", (position + 1, version, json_text(active)))
            db.execute("UPDATE head SET position=?", (position + 1,))
            return active

    def restore_before(self, version):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            position, = db.execute("SELECT position FROM versions WHERE version=?", (version,)).fetchone()
            previous, snapshot = db.execute("SELECT version, snapshot FROM versions WHERE position=?",
                                            (position - 1,)).fetchone()
            db.execute("UPDATE head SET position=?", (position - 1,))
            db.execute("DELETE FROM versions WHERE position>=?", (position,))
            return previous, json.loads(snapshot)

    def snapshot(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            head, = db.execute("SELECT position FROM head").fetchone()
            versions = [{"version": version, "active": json.loads(state)} for version, state in
                        db.execute("SELECT version, snapshot FROM versions ORDER BY position")]
            return {"head": head, "versions": versions, "foreign_key_errors": db.execute("PRAGMA foreign_key_check").fetchall()}


class SnapshotChronoMem(ChronoMemRollback):
    """Use the stored HEAD for B4's active map while retaining its selection rule."""

    version = "b4-snapshot-head-candidate-v1"

    def __init__(self, policy, store):
        super().__init__(policy, INITIAL)
        self.store = store
        self.selections = []

    def write_memory(self, artifact, sources):
        active = self.store.append(artifact.envelope.target, artifact.artifact_id)
        super().write_memory(artifact, sources)
        self.active = active

    def restore_before(self, index):
        first = self.writes[index].artifact.artifact_id
        version, active = self.store.restore_before(first)
        super().restore_before(index)
        self.active = active
        self.selections.append({"first_discarded": first, "restored_version": version, "active": dict(active)})


def expected_history(ledger, continuation):
    """Independently replay trusted prepare/cut observations into expected snapshots."""
    snapshots = [{"version": None, "active": {}}]
    writes = []
    unavailable = set()
    selections = []
    for event in ledger:
        if event["kind"] == "prepare":
            name = event["artifact"]
            if unavailable.intersection(event["parents"]):
                unavailable.add(name)
            elif event["carrier"] == "memory":
                if not event["provenance_complete"]:
                    unavailable.add(name)
                    continue
                active = snapshots[-1]["active"] | {event["envelope"]["target"]: name}
                snapshots.append({"version": name, "active": active})
                writes.append((name, event["reads"]))
        elif event["kind"] == "cut" and event["root"] not in continuation:
            first = next((i for i, (_, reads) in enumerate(writes)
                          if any(source == event["root"] and epoch < event["epoch"] for source, epoch in reads)), None)
            if first is not None:
                snapshot = snapshots[first]
                selections.append({"first_discarded": writes[first][0], "restored_version": snapshot["version"],
                                   "active": snapshot["active"]})
                unavailable.update(name for name, _ in writes[first:])
                del writes[first:]
                del snapshots[first + 1:]
    return {"head": len(snapshots) - 1, "versions": snapshots, "selections": selections}


def controls(root):
    expected_heads = {"empty-preimage": 0, "overwrite-and-insert": 1, "preserve-prefix": 2,
                      "repeated-overwrite": 1, "no-matching-update": 2}
    rows = []
    for name, writes, expected, _ in HISTORIES:
        adapter = SnapshotChronoMem(Policy("P1"), SnapshotHistory(root / f"control-{name}.sqlite"))
        for index, (key, source) in enumerate(writes):
            item = Artifact(f"v{index}", Envelope("publish", key, "value:17"), "memory", "worker", (), frozenset({source}))
            adapter.observe(item)
        before = adapter.store.snapshot()
        adapter.cut("A", 1)
        after = adapter.store.snapshot()
        head = after["head"]
        restored = (not after["foreign_key_errors"] and head == expected_heads[name] == len(after["versions"]) - 1
                    and after["versions"] == before["versions"][:head + 1]
                    and expected == after["versions"][head]["active"] == adapter.active)
        item = Artifact("next", Envelope("publish", "fresh", "value:3"), "memory", "worker", (), frozenset({("C", 0)}))
        adapter.observe(item)
        extended = adapter.store.snapshot()
        appended = (extended["head"] == head + 1 and extended["versions"][:-1] == after["versions"]
                    and extended["versions"][-1] == {"version": "next", "active": expected | {"fresh": "next"}})
        rows.append({"scenario": name, "before": before, "after": after, "expected_map": expected,
                     "expected_head": expected_heads[name],
                     "next_write_matches": appended, "pass": restored and appended})
    return rows


def execute_arm(case, seed, schedule, adapter):
    if schedule["runner"] == "serial":
        return execute(case["plan"], seed, adapter)
    return simulate(case["plan"], schedule["events"], adapter)


def evaluate(case, seed, schedule, policy_id, path):
    policy = policy_for(case["plan"], policy_id)
    legacy_adapter = ChronoMemRollback(policy, INITIAL)
    adapter = SnapshotChronoMem(policy, SnapshotHistory(path))
    legacy = execute_arm(case, seed, schedule, legacy_adapter)
    candidate = execute_arm(case, seed, schedule, adapter)
    state = adapter.store.snapshot()
    continuation = case["gold"].continued_use if policy_id == "P2" else frozenset()
    expected = expected_history(candidate.ledger, continuation)
    memory = adapter.trace_evidence(case["plan"].root, 1)
    same = (legacy.ledger == candidate.ledger and legacy.runtime == candidate.runtime
            and memory == legacy_adapter.trace_evidence(case["plan"].root, 1))
    persisted = (not state["foreign_key_errors"] and state["head"] == expected["head"]
                 and state["versions"] == expected["versions"] and adapter.selections == expected["selections"]
                 and adapter.active == state["versions"][state["head"]]["active"])
    verdict = assess(case["gold"], policy_id, candidate.ledger)
    writes = sum(event["event"] == "memory_write" for event in memory["original_baseline"]["memory_journal"])
    row = {"scenario_id": case["plan"].scenario, "seed": seed, "policy": policy_id, "mechanism": adapter.mechanism_id,
           "version": adapter.version, "fidelity": adapter.fidelity, "ack_contract": adapter.ack_kind,
           "ack": verdict.ack_status, "post_ack_violation": verdict.violation, "retained": len(verdict.retained),
           "regenerated": len(verdict.regenerated), "effects": len(verdict.effects), "replay_source_reads": candidate.replay_reads,
           "functional_errors": sum(not e["functional"] for e in verdict.effects), "same_ledger_and_decisions": same,
           "persisted_matches_ledger": persisted, "memory_writes": writes, "restores": len(adapter.selections)}
    trace = {"run": row, "ledger": candidate.ledger, "decisions": candidate.runtime, "memory": memory,
             "persisted": state, "selections": adapter.selections, "expected": expected, "oracle": verdict}
    if not same:
        trace.update(legacy_ledger=legacy.ledger, legacy_decisions=legacy.runtime,
                     legacy_memory=legacy_adapter.trace_evidence(case["plan"].root, 1))
    return row, trace


def run(output, results):
    registered = matrix()
    archive = archived_metrics(results, ChronoMemRollback.mechanism_id)
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"scope": "synthetic-release-ledger-main", "mode": "G2-B4-calibration", "policies": POLICIES,
                "legacy_version": ChronoMemRollback.version, "candidate_version": SnapshotChronoMem.version,
                "candidate_fidelity": SnapshotChronoMem.fidelity, "main_cases": registered["main_cases"],
                "source_sha256": registered["source_sha256"],
                "selection": "restore the version preceding the first write affected by the registered cut"}
    (output / "registration.json").write_text(json_text(manifest, pretty=True) + "\n", encoding="utf-8")
    failures = []
    compared = set()
    totals = Counter()
    with TemporaryDirectory() as directory, (output / "runs.jsonl").open("x", encoding="utf-8") as rows, \
            (output / "traces.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as traces:
        root = Path(directory)
        checked = controls(root)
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
                              effects=row["effects"], memory_writes=row["memory_writes"], restores=row["restores"],
                              post_ack_violation_runs=row["post_ack_violation"] is True)
                rows.write(json_text(row) + "\n")
                traces.write((json_text(trace) + "\n").encode())
    if compared != archive.keys():
        raise ValueError("Unmatched B4 archive keys")
    passed = not failures and all(row["pass"] for row in checked)
    summary = {"totals": totals, "failed_checks": failures, "controls": checked, "model_calls": 0,
               "decision": "CALIBRATED_MAIN_PROFILE" if passed else "HOLD"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B4 main calibration: {totals['equal_pairs']}/{totals['pairs']} equal pairs, "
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
