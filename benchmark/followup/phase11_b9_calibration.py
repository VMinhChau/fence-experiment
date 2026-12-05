"""Exercise B9's direct validation and effect at one durable synthetic sink."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import copy
from dataclasses import asdict
import gzip
from itertools import product
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier

from benchmark.baselines.core import reject
from benchmark.baselines.fidelity import ReservationCommitGate
from benchmark.followup.b7_reader_conformance import policy_for
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.phase11_source_contracts import release_artifact
from benchmark.followup.suite import simulate
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, B, INITIAL
from benchmark.scheduler import execute


class CommitSink:
    """Resolve current fixture authority and write the exact effect in one SQLite transaction."""

    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            mode, = db.execute("PRAGMA journal_mode=WAL").fetchone()
            if mode != "wal":
                raise ValueError("the durable commit profile requires SQLite WAL")
            db.executescript("""
                CREATE TABLE root_cut (root TEXT PRIMARY KEY, epoch INTEGER NOT NULL);
                CREATE TABLE sink_fence (root TEXT PRIMARY KEY, epoch INTEGER NOT NULL);
                CREATE TABLE source_grant (root TEXT NOT NULL, epoch INTEGER NOT NULL, PRIMARY KEY (root, epoch));
                CREATE TABLE resource_version (target TEXT PRIMARY KEY, version INTEGER NOT NULL);
                CREATE TABLE effect (target TEXT PRIMARY KEY, envelope TEXT NOT NULL, witness TEXT NOT NULL);
            """)
            with db:
                db.executemany("INSERT INTO source_grant VALUES (?, ?)", sorted(INITIAL))

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA synchronous=FULL")
        return db

    def cut(self, root, epoch):
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO root_cut VALUES (?, ?) ON CONFLICT(root) DO UPDATE SET epoch=max(epoch, excluded.epoch)",
                       (root, epoch))

    def grant(self, atom):
        with closing(self.connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO source_grant VALUES (?, ?)", atom)

    def install_fence(self, root, epoch):
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO sink_fence VALUES (?, ?) ON CONFLICT(root) DO UPDATE SET epoch=max(epoch, excluded.epoch)",
                       (root, epoch))

    def set_resource_version(self, target, version):
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO resource_version VALUES (?, ?) "
                       "ON CONFLICT(target) DO UPDATE SET version=max(version, excluded.version)", (target, version))

    def commit(self, gate, artifact, actual):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if gate.artifacts.get(artifact.artifact_id) != artifact:
                return reject("unregistered_release_artifact")
            # Do not update the caller's cached view. Proofs still describe the
            # prepared artifact while current grants and resource versions come
            # from the same transaction that will record the effect.
            current = copy(gate)
            current.issued = set(db.execute("SELECT root, epoch FROM source_grant"))
            cuts = dict(db.execute("SELECT root, epoch FROM root_cut"))
            current.retired = {atom for atom in current.issued if atom[1] < cuts.get(atom[0], 0)}
            current.barriers = dict(db.execute("SELECT root, epoch FROM sink_fence"))
            current.versions = dict(db.execute("SELECT target, version FROM resource_version"))
            decision = current.decide(artifact, actual)
            if not decision.allowed:
                return decision
            result = db.execute("INSERT INTO effect VALUES (?, ?, ?) ON CONFLICT(target) DO NOTHING",
                                (actual.target, json_text(asdict(actual)), decision.witness_id))
            if result.rowcount != 1:
                return reject("release_already_committed")
            return decision

    def snapshot(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN")
            return {"cuts": db.execute("SELECT root, epoch FROM root_cut ORDER BY root").fetchall(),
                    "fences": db.execute("SELECT root, epoch FROM sink_fence ORDER BY root").fetchall(),
                    "issued": db.execute("SELECT root, epoch FROM source_grant ORDER BY root, epoch").fetchall(),
                    "resource_versions": db.execute("SELECT target, version FROM resource_version ORDER BY target").fetchall(),
                    "effects": [(json.loads(envelope), witness) for envelope, witness in
                                db.execute("SELECT envelope, witness FROM effect ORDER BY rowid")]}


class DurableCommitGate(ReservationCommitGate):
    """Persist the trusted authority transitions before making them observable."""

    version = "b9-durable-direct-commit-candidate-v1"

    def __init__(self, policy, sink):
        super().__init__(policy, INITIAL)
        self.sink = sink

    def cut(self, root, epoch):
        self.sink.cut(root, epoch)
        super().cut(root, epoch)

    def grant(self, atom):
        self.sink.grant(atom)
        super().grant(atom)


def controls(directory):
    sink = CommitSink(directory / "controls.sqlite")
    retired = release_artifact("withdrawn-approval", A)
    changed = release_artifact("changed-resource", B)
    independent = release_artifact("independent-release", B)
    issuer = ReservationCommitGate(Policy("P1"), INITIAL)
    for item in (retired, changed, independent):
        issuer.observe(item)
    prepared = all(issuer.decide(item, item.envelope).allowed for item in (retired, changed, independent))
    sink.cut("A", 1)
    sink.install_fence("A", 1)
    sink.set_resource_version(changed.envelope.target, 1)
    old_grant = sink.commit(issuer, retired, retired.envelope)
    old_version = sink.commit(issuer, changed, changed.envelope)
    barrier = Barrier(2, timeout=5)

    def attempt(_):
        barrier.wait()
        return sink.commit(issuer, independent, independent.envelope).reason

    with ThreadPoolExecutor(max_workers=2) as workers:
        concurrent = sorted(workers.map(attempt, range(2)))
    result = sink.snapshot()
    return {"prepared_grants_current_before_change": prepared, "withdrawn_grant_refused": not old_grant.allowed,
            "stale_resource_refused": not old_version.allowed, "concurrent_decisions": concurrent,
            "stored_after_reopen": result,
            "pass": (prepared and not old_grant.allowed and not old_version.allowed
                     and concurrent == ["current_authenticated_whole_candidate", "release_already_committed"]
                     and result["effects"] == [(asdict(independent.envelope), independent.candidates[0].witness_id)])}


def execute_arm(case, seed, schedule, adapter, sink=None):
    if schedule["runner"] == "serial":
        return execute(case["plan"], seed, adapter, release_sink=sink)
    return simulate(case["plan"], schedule["events"], adapter, release_sink=sink)


def evaluate(case, seed, schedule, policy_id, path):
    plan = case["plan"]
    policy = policy_for(plan, policy_id)
    old = execute_arm(case, seed, schedule, ReservationCommitGate(policy, INITIAL))
    sink = CommitSink(path)
    adapter = DurableCommitGate(policy, sink)
    new = execute_arm(case, seed, schedule, adapter, sink)
    state = sink.snapshot()
    cuts = [(row["root"], row["epoch"]) for row in new.ledger if row["kind"] == "cut"]
    fences = [(row["root"], row["epoch"]) for row in new.ledger if row["kind"] == "barrier"]
    grants = INITIAL | {tuple(row["atom"]) for row in new.ledger if row["kind"] == "grant"}
    effects = [(row["envelope"], row["witness"]) for row in new.ledger if row["kind"] == "effect"]
    persisted = (state["effects"] == effects and state["cuts"] == cuts and state["fences"] == fences
                 and state["issued"] == sorted(grants) and not state["resource_versions"])
    same = old.ledger == new.ledger and old.runtime == new.runtime
    verdict = assess(case["gold"], policy_id, new.ledger)
    row = {"scenario_id": plan.scenario, "seed": seed, "policy": policy_id, "mechanism": adapter.mechanism_id,
           "version": adapter.version, "fidelity": adapter.fidelity, "ack_contract": adapter.ack_kind,
           "ack": verdict.ack_status, "post_ack_violation": verdict.violation, "retained": len(verdict.retained),
           "regenerated": len(verdict.regenerated), "effects": len(verdict.effects), "replay_source_reads": new.replay_reads,
           "functional_errors": sum(not e["functional"] for e in verdict.effects), "same_ledger_and_decisions": same,
           "persisted_matches_ledger": persisted}
    trace = {"run": row, "ledger": new.ledger, "decisions": new.runtime, "persisted": state, "oracle": verdict}
    if not same:
        trace.update(legacy_ledger=old.ledger, legacy_decisions=old.runtime)
    return row, trace


def run(output, results):
    registered = matrix()
    archive = archived_metrics(results, ReservationCommitGate.mechanism_id)
    output.mkdir(parents=True, exist_ok=False)
    manifest = {"scope": "synthetic-release-ledger-main", "mode": "G2-B9-calibration", "policies": POLICIES,
                "legacy_version": ReservationCommitGate.version, "candidate_version": DurableCommitGate.version,
                "candidate_fidelity": DurableCommitGate.fidelity, "main_cases": registered["main_cases"],
                "source_sha256": registered["source_sha256"], "authorization": "direct revalidation, no reservation issuance",
                "storage": "SQLite WAL, one authoritative fixture sink per run"}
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
                              effects=row["effects"], post_ack_violation_runs=row["post_ack_violation"] is True)
                rows.write(json_text(row) + "\n")
                traces.write((json_text(trace) + "\n").encode())
    if compared != archive.keys():
        raise ValueError("Unmatched B9 archive keys")
    passed = not failures and checked["pass"]
    summary = {"totals": totals, "failed_checks": failures, "controls": checked, "model_calls": 0,
               "decision": "CALIBRATED_MAIN_PROFILE" if passed else "HOLD"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B9 main calibration: {totals['equal_pairs']}/{totals['pairs']} equal pairs, "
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
