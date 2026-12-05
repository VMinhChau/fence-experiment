"""Scoped source checks for whole-memory rollback, recovery, and reader policy."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier

from benchmark.baselines.fidelity import (
    EvidencedQuiescence, ReservationCommitGate, ReservationSink, SourceScopedDisclosure,
)
from benchmark.baselines.original import (
    AuthorityEnforcement, ChronoMemRollback, MemTxnRecovery, ordered_source_support,
)
from benchmark.model import Artifact, Envelope, Justification
from benchmark.policies import Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, B, C, INITIAL


CAMEL_COMMIT = "45b656a0aaf688626955b12823ec0bd6af9f7df7"
RELEASE_READER = "internal-release-ledger"
READER_GROUPS = {"public": None, "release": (RELEASE_READER,), "workspace": ("test-workspace",),
                 "both": (RELEASE_READER, "test-workspace"), "empty": ()}
HISTORIES = (
    ("empty-preimage", (("one", A), ("two", B)), {}, "one"),
    ("overwrite-and-insert", (("one", B), ("one", A), ("two", C)), {"one": "v0"}, "one"),
    ("preserve-prefix", (("one", B), ("two", C), ("two", A), ("one", C)),
     {"one": "v0", "two": "v1"}, "two"),
    ("repeated-overwrite", (("one", B), ("one", A), ("one", C), ("two", B)), {"one": "v0"}, "one"),
    ("no-matching-update", (("one", B), ("two", C)), {"one": "v0", "two": "v1"}, None),
)
LEXICAL = (
    ("exact", "green tea", "green tea", "the note specifies green tea", True),
    ("ordered", "green tea", "green jasmine tea", "the note specifies green jasmine tea", True),
    ("reordered", "tea green", "green tea", "the note specifies green tea", False),
    ("replacement", "black tea", "green tea", "the note specifies green tea", False),
    ("citation-span", "green tea", "green tea", "the note specifies green jasmine tea", False),
    ("repeated-token", "tea tea", "green tea", "the note specifies green tea", False),
    ("empty-value", "", "green tea", "the note specifies green tea", False),
    ("whole-token", "7", "17", "retention is 17 days", False),
)


def durable_preimage(path, expected, updates):
    """Measure complete-map restoration after close/reopen using a fresh SQLite store."""
    with closing(sqlite3.connect(path)) as db:
        journal_mode = db.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        db.execute("PRAGMA synchronous=FULL")
        db.executescript("""
            CREATE TABLE active (key TEXT PRIMARY KEY, version TEXT NOT NULL);
            CREATE TABLE preimage (key TEXT PRIMARY KEY, version TEXT NOT NULL);
        """)
        with db:
            db.executemany("INSERT INTO active VALUES (?, ?)", expected.items())
            db.execute("INSERT INTO preimage SELECT * FROM active")
        with db:
            db.executemany("INSERT INTO active VALUES (?, ?) ON CONFLICT(key) "
                           "DO UPDATE SET version=excluded.version", updates)
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA synchronous=FULL")
        observed = dict(db.execute("SELECT * FROM active"))
        with db:
            db.execute("DELETE FROM active")
            db.execute("INSERT INTO active SELECT * FROM preimage")
    with closing(sqlite3.connect(path)) as db:
        restored = dict(db.execute("SELECT * FROM active"))
    return {"before_recovery_after_reopen": observed, "after_recovery_after_reopen": restored,
            "journal_mode": journal_mode, "matches_postimage": observed == expected | dict(updates),
            "matches_preimage": journal_mode == "wal" and restored == expected}


def storage_cases(path):
    rows = []
    for name, writes, expected, requested_key in HISTORIES:
        row = {"case": name, "writes": writes, "expected": expected, "requested_key": requested_key}
        for cls in (ChronoMemRollback, MemTxnRecovery):
            adapter = cls(Policy("P1"), INITIAL)
            for atom in (A, B, C):
                adapter.observe_read(atom, 17, "worker")
            for index, (key, source) in enumerate(writes):
                artifact = Artifact(f"v{index}", Envelope("publish", key, "value:17"),
                                    "memory", "worker", (), frozenset({source}))
                adapter.observe(artifact)
            pre_cut = dict(adapter.active)
            adapter.cut("A", 1)
            row[adapter.mechanism_id] = {"before_cut": pre_cut, "after_cut": adapter.active,
                                         "matches_expected": adapter.active == expected}
        if requested_key is not None:
            live = row["memtxn"]["before_cut"]
            updates = [(key, version) for key, version in live.items() if expected.get(key) != version]
            single_key = {key: version for key, version in live.items() if key != requested_key}
            if requested_key in expected:
                single_key[requested_key] = expected[requested_key]
            row["durable_reference"] = durable_preimage(path / f"{name}.sqlite", expected, updates)
            row["single_key_control"] = single_key
            row["single_key_control_matches"] = single_key == expected
        rows.append(row)
    return rows


def reader_cases(upstream):
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(upstream), "status", "--porcelain"], text=True)
    if revision != CAMEL_COMMIT or dirty:
        raise ValueError(f"use a clean CaMeL checkout at {CAMEL_COMMIT}")
    sys.path.insert(0, str(upstream.resolve() / "src"))
    from camel.capabilities import Capabilities, can_readers_read_value, readers, sources
    from camel.interpreter.value import CaMeLStr

    def value(label, groups, dependencies=()):
        principals = readers.Public() if groups is None else frozenset(groups)
        metadata = Capabilities(frozenset({sources.SourceEnum.TrustedToolSource}), principals)
        return CaMeLStr.from_raw(label, metadata, dependencies)

    cases = (
        ("public", (), True), ("release", (), True), ("both", (), True),
        ("workspace", (), False), ("empty", (), False), ("public", ("release",), True),
        ("release", ("public",), True), ("both", ("release", "both"), True),
        ("public", ("workspace",), False), ("both", ("release", "workspace"), False),
    )
    rows = []
    for label, dependencies, expected in cases:
        backing = tuple(value(group, READER_GROUPS[group]) for group in dependencies)
        output = value("synthetic-summary", READER_GROUPS[label], backing)
        upstream_allowed = can_readers_read_value({RELEASE_READER}, output)
        adapter = AuthorityEnforcement(Policy("P1"), INITIAL)
        adapter.configure_release(frozenset({"synthetic-release"}))
        envelope = Envelope("publish", "synthetic-release", "summary:17")
        artifact = Artifact("summary", envelope, "patch", "worker", (), frozenset({B}), frozenset({B}))
        adapter.observe(artifact)
        local_allowed = adapter.decide(artifact, envelope).allowed
        rows.append({"reader_group": label, "dependency_groups": dependencies,
                     "expected_camel_readers": expected, "native_camel_readers": upstream_allowed,
                     "local_release_scope": local_allowed, "reader_match": expected == upstream_allowed,
                     "same_boolean": upstream_allowed == local_allowed})
    return {"upstream_commit": revision, "rows": rows}


def release_artifact(name, *atoms, handles=()):
    body = Envelope("publish", name, "value:17")
    support = frozenset(atoms)
    proof = Justification(f"{name}:original", body, support)
    return Artifact(name, body, "patch", "worker", (), support, frozenset(handles), (proof,))


def reservation_retry(path):
    """Check ordinary simultaneous retries against a common protected sink."""
    policy = Policy("P1")
    item = release_artifact("synthetic-release", A)
    issuer = ReservationCommitGate(policy, INITIAL)
    issuer.observe(item)
    reservation = issuer.issue_reservation(item, item.envelope, nonce="retry-1", now=1, expires_at=2)
    if reservation is None:
        raise ValueError("valid reservation was not issued")
    db_path = path / "reservations.sqlite"
    with closing(sqlite3.connect(db_path)) as database:
        ReservationSink(database, "P1").set_resource_version(item.envelope.target, 0)
    ready = Barrier(2, timeout=5)

    def consume():
        with closing(sqlite3.connect(db_path)) as database:
            sink = ReservationSink(database, "P1")
            ready.wait()
            return sink.consume(reservation, item.envelope, now=2).reason

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(consume) for _ in range(2)]
        decisions = sorted(future.result() for future in futures)
    with closing(sqlite3.connect(db_path)) as database:
        entries = database.execute("SELECT nonce FROM reservation_effect ORDER BY nonce").fetchall()
    return {"decisions": decisions, "stored_nonces": [entry[0] for entry in entries],
            "pass": decisions == ["reservation_already_consumed", "reserved_effect_committed"]
                    and entries == [("retry-1",)]}


def channel_completion():
    rows = []
    for policy, direct, expected in ((Policy("P1"), False, [False, False, True]),
                                     (Policy("P2", frozenset({"A"})), False, [True, True, True]),
                                     (Policy("P2", frozenset({"A"})), True, [False, False, True])):
        gate = EvidencedQuiescence(policy, INITIAL)
        affected = release_artifact("dependent", A, handles=(A,) if direct else ())
        independent = release_artifact("independent", B)
        for item in (affected, independent):
            gate.observe(item)
            gate.submit(item)
        gate.cut("A", 1)
        gate.install_barrier("A", 1)
        gate.account_channel((affected.artifact_id, independent.artifact_id), known=True)
        acks = [gate.can_ack("A", 1)]
        gate.deliver(independent)
        gate.account_channel((affected.artifact_id,), known=True)
        acks.append(gate.can_ack("A", 1))
        gate.deliver(affected)
        gate.account_channel((), known=True)
        acks.append(gate.can_ack("A", 1))
        rows.append({"policy": policy.policy_id, "direct_handle": direct, "expected": expected, "observed": acks,
                     "sealed_sends": sorted(gate.cut_records["A", 1]), "pass": acks == expected})
    return rows


def source_budget():
    gate = SourceScopedDisclosure(Policy("P1"), INITIAL)
    items = (release_artifact("joint-release", A, C), release_artifact("other-joint-release", B, C),
             release_artifact("independent-release", B))
    recipient = items[0].envelope.recipient
    gate.source_allowance = {(recipient, root): allowance for root, allowance in (("A", 2), ("B", 2), ("C", 1))}
    rows = []
    for item, expected, remaining in zip(items, (True, False, True), ((1, 2, 0), (1, 2, 0), (1, 1, 0)), strict=True):
        gate.observe(item)
        decision = gate.decide(item, item.envelope)
        if decision.allowed:
            gate.effect_committed(item, item.envelope, decision.witness_id)
        balances = tuple(gate.source_allowance[recipient, root] for root in ("A", "B", "C"))
        rows.append({"release": item.artifact_id, "expected_allowed": expected, "decision": decision,
                     "quotas_a_b_c": balances, "expected_quotas": remaining,
                     "pass": decision.allowed == expected and balances == remaining})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory() as temporary:
        path = Path(temporary)
        storage = storage_cases(path)
        reservation = reservation_retry(path)
    readers = reader_cases(args.camel)
    lexical = [{"case": name, "value": value, "citation": citation, "source": source, "expected": expected,
                "accepted": ordered_source_support(value, citation, source)}
               for name, value, citation, source, expected in LEXICAL]
    channels = channel_completion()
    budgets = source_budget()
    result = {"mode": "targeted-component-checks", "model_calls": 0, "snapshot_cases": storage,
              "ordered_patchtest": lexical, "camel_readers": readers, "reservation_retry": reservation,
              "channel_completion": channels, "source_budget": budgets}
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json_text(result, pretty=True) + "\n")
    ok = (all(row["chronomem"]["matches_expected"] and row["memtxn"]["matches_expected"]
              and all(row.get("durable_reference", {}).get(key, True) for key in ("matches_postimage", "matches_preimage"))
              for row in storage)
          and all(row["reader_match"] for row in readers["rows"])
          and all(row["expected"] == row["accepted"] for row in lexical)
          and reservation["pass"] and all(row["pass"] for row in (*channels, *budgets)))
    print(f"B4/B6: {len(storage)} snapshot scenarios and {len(lexical)} lexical cases. "
          f"CaMeL: {len(readers['rows'])} reader cases. Reference checks: {'pass' if ok else 'fail'}")
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
