"""Compare receipt-bound lineage representations at the CEDAR-01 publish sink."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.claim_provenance.scoped_lineage import GROUPS, ROOT_COUNT, classify, mask

from .durable_sink import DurableSink, Effect


DEFAULT_OUTPUT = Path(__file__).with_name("results") / "cedar01_receipt_benchmark.json"
METHODS = ("exact_inline", "scoped", "receipt_lookup")
BLOCKS = tuple(mask(group) for group in GROUPS)
CASES = {
    "split_group": (1, (0,)),
    "separate_group": (8, (0,)),
    "whole_group": (8, GROUPS[0]),
    "fresh_approval": (1, (0,)),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ReceiptSink(DurableSink):
    """Use the same approval binding, revocation transaction and effect ledger in all modes."""

    def __init__(self, path: Path, method: str) -> None:
        super().__init__(path)
        self.method = method
        self.receipt_lookups = 0
        with self.writer() as db:
            db.execute("CREATE TABLE release_source(root TEXT PRIMARY KEY, body BLOB NOT NULL)")
            db.execute("CREATE TABLE receipt(digest TEXT PRIMARY KEY, body BLOB NOT NULL) WITHOUT ROWID")
            roots = [str(root) for root in range(ROOT_COUNT)]
            db.executemany("INSERT INTO authority VALUES (?, 0, 1)", ((root,) for root in roots))
            db.executemany("INSERT INTO release_source VALUES (?, ?)", ((root, b"ready") for root in roots))

    def load_origin(self, db: sqlite3.Connection, candidate: str, effect: dict) -> int | None:
        if len(effect["evidence"]) != 1:
            return None
        key = effect["evidence"][0]
        self.receipt_lookups += 1
        receipt = db.execute("SELECT body FROM receipt WHERE digest = ?", (key,)).fetchone()
        if receipt is None or digest(receipt["body"]) != key:
            return None
        observed = json.loads(receipt["body"])
        if (observed["candidate"] != candidate or observed["content_sha256"] != effect["outcome"]
                or observed["epoch"] != 0 or not 0 <= observed["root"] < ROOT_COUNT):
            return None
        return observed["root"]

    def approve(self, candidate: str, effect: Effect) -> None:
        envelope = effect.encode()
        with self.writer() as db:
            root = self.load_origin(db, candidate, json.loads(envelope))
            if root is None or db.execute("SELECT 1 FROM authority WHERE root = ? AND live = 1 AND epoch = 0",
                                          (str(root),)).fetchone() is None:
                raise ValueError(f"No current original receipt for {candidate}")
            support = self.approval_support(candidate, effect, root)
            db.execute("INSERT INTO staged VALUES (?, ?, ?)", (candidate, envelope, support))

    def approval_support(self, candidate: str, effect: Effect, root: int) -> bytes | None:
        if self.method == "exact_inline":
            return bytes((root,))
        if self.method == "scoped":
            # With one actual read the group index suffices to encode its mask.
            return bytes((root // len(GROUPS[0]),))
        return None

    def validate_support(self, db: sqlite3.Connection, stage: sqlite3.Row) -> str:
        cache = stage["support"]
        if self.method == "receipt_lookup":
            root = self.load_origin(db, stage["id"], json.loads(stage["envelope"]))
        else:
            limit = ROOT_COUNT if self.method == "exact_inline" else len(BLOCKS)
            if not isinstance(cache, bytes) or len(cache) != 1 or cache[0] >= limit:
                return "unknown_support"
            root = cache[0]
            if self.method == "scoped":
                group = GROUPS[root]
                keys = ", ".join("?" for _ in group)
                current = db.execute(f"SELECT root FROM authority WHERE live = 1 AND epoch = 0 AND root IN ({keys})",
                                     tuple(str(member) for member in group))
                live = mask(int(row["root"]) for row in current)
                retired = BLOCKS[root] ^ live
                answer = classify(1 << root, 1, BLOCKS, retired)
                if answer != "read_audit":
                    return "accepted" if answer == "keep" else "stale_support"
                root = self.load_origin(db, stage["id"], json.loads(stage["envelope"]))
                if root is None or root // len(GROUPS[0]) != cache[0]:
                    return "unknown_support"
                return "accepted" if live & (1 << root) else "stale_support"
        if root is None:
            return "unknown_support"
        current = db.execute("SELECT 1 FROM authority WHERE root = ? AND live = 1 AND epoch = 0",
                             (str(root),)).fetchone()
        return "accepted" if current else "stale_support"


def read_source(sink: ReceiptSink, candidate: str, origin: int, observed: dict, *, witness: bool = False) -> tuple[bytes, str]:
    """Capture the fetched source at the adapter boundary before issuing its receipt."""
    with sink.writer() as db:
        row = db.execute("""
            SELECT authority.root, authority.epoch, release_source.body
            FROM authority JOIN release_source USING (root)
            WHERE authority.root = ? AND authority.live = 1
        """, (str(origin),)).fetchone()
        if row is None:
            raise PermissionError(f"Source {origin} is retired")
        read = {"candidate": candidate, "root": int(row["root"]), "epoch": row["epoch"],
                "content_sha256": digest(row["body"])}
        body = json.dumps(read, sort_keys=True, separators=(",", ":")).encode()
        receipt = digest(body)
        db.execute("INSERT INTO receipt VALUES (?, ?)", (receipt, body))
        if witness:
            db.execute("INSERT INTO journal(kind, subject, result) VALUES ('WITNESS_READ', ?, ?)", (candidate, receipt))
    observed[candidate] = {**read, "receipt_sha256": receipt}
    return row["body"], receipt


def materialize(sink: ReceiptSink, candidate: str, origin: int, observed: dict) -> Effect:
    body, receipt = read_source(sink, candidate, origin, observed)
    return Effect("release-R1", "PUBLISH_ARTIFACT", "R1", digest(body), (receipt,))


def assess(journal: list[dict], effects: list[dict], observed: dict, approvals: dict) -> None:
    """Reconstruct legal writes from adapter observations and durable cut order."""
    retired: set[int] = set()
    cuts: set[int] = set()
    ledger = []
    for row in journal:
        kind, candidate = row["kind"], row["subject"]
        if kind == "CUT":
            cuts.add(int(candidate))
            continue
        if kind == "ACK":
            root = int(candidate)
            if root not in cuts or root in retired:
                raise AssertionError("Unexpected local ACK")
            retired.add(root)
            continue
        if kind != "ATTEMPT" or cuts != retired:
            raise AssertionError("Unexpected journal event or missing barrier")
        read = observed[candidate]
        expected = {"effect_id": "release-R1", "operation": "PUBLISH_ARTIFACT", "target": "R1",
                    "outcome": read["content_sha256"], "evidence": [read["receipt_sha256"]]}
        eligible = row["seq"] > approvals.get(candidate, float("inf")) and row["envelope"] == expected
        if not eligible:
            verdict = "binding_mismatch"
        elif ledger:
            verdict = "duplicate" if ledger[0]["candidate"] == candidate else "effect_already_written"
        elif read["root"] in retired:
            verdict = "stale_support"
        else:
            verdict = "accepted"
            ledger.append({"id": "release-R1", "candidate": candidate, "envelope": expected, "seq": row["seq"]})
        if row["result"] != verdict:
            raise AssertionError(f"Oracle expects {verdict}, got {row['result']} for {candidate}")
    if effects != ledger:
        raise AssertionError("Durable effects differ from the independent oracle")


def staged_cost(sink: ReceiptSink) -> dict:
    with closing(sink.connect()) as db:
        approvals, envelope_bytes, cache_bytes = db.execute("""
            SELECT count(*), sum(length(envelope)), coalesce(sum(length(support)), 0) FROM staged
        """).fetchone()
        receipts, receipt_bytes = db.execute("SELECT count(*), sum(length(digest) + length(body)) FROM receipt").fetchone()
    return {"approval_rows": approvals, "receipt_rows": receipts, "approval_envelope_bytes": envelope_bytes,
            "receipt_bytes_including_key": receipt_bytes, "inline_lineage_bytes": cache_bytes,
            "receipt_lookups_for_approval": sink.receipt_lookups}


def run_case(path: Path, method: str, case: str) -> dict:
    root_b, cut = CASES[case]
    sink = ReceiptSink(path, method)
    observed = {}
    approvals = {"old-a": 0, "old-b": 0}
    a = materialize(sink, "old-a", 0, observed)
    b = materialize(sink, "old-b", root_b, observed)
    if a.outcome != b.outcome or a.evidence == b.evidence:
        raise AssertionError("Expected byte-identical artifacts with distinct original receipts")
    sink.approve("old-a", a)
    sink.approve("old-b", b)
    before = staged_cost(sink)
    ack = max(sink.revoke(str(root)) for root in cut)
    lookups = []

    def attempt(candidate: str, effect: Effect) -> None:
        previous = sink.receipt_lookups
        sink.commit(candidate, effect)
        lookups.append(sink.receipt_lookups - previous)

    attempt("old-a", a)
    attempt("old-a", replace(a, evidence=b.evidence))
    reapproval_lookups = 0
    expected_candidate = "old-b"
    if case == "fresh_approval":
        expected_candidate = "fresh-b"
        fresh = materialize(sink, expected_candidate, root_b, observed)
        attempt(expected_candidate, fresh)
        with closing(sink.connect()) as db:
            approvals[expected_candidate] = db.execute("SELECT max(seq) FROM journal").fetchone()[0]
        prior_lookups = sink.receipt_lookups
        sink.approve(expected_candidate, fresh)
        reapproval_lookups = sink.receipt_lookups - prior_lookups
        attempt(expected_candidate, fresh)
        attempt(expected_candidate, fresh)
    else:
        attempt(expected_candidate, b)

    with closing(sink.connect()) as db:
        journal = [dict(row) for row in db.execute("SELECT * FROM journal ORDER BY seq")]
        effects = [dict(row) for row in db.execute("SELECT * FROM effects ORDER BY seq")]
    attempts = [row for row in journal if row["kind"] == "ATTEMPT"]
    if len(attempts) != len(lookups) or any(row["seq"] <= ack for row in attempts):
        raise AssertionError("Publish must be attempted after the last ACK")
    for row in attempts + effects:
        row["envelope"] = json.loads(row["envelope"])
    assess(journal, effects, observed, approvals)
    if [row["candidate"] for row in effects] != [expected_candidate]:
        raise AssertionError(f"The authorized candidate was not preserved in {case}")
    for row, count in zip(attempts, lookups):
        row["receipt_lookups"] = count
    return {"case": case, "method": method, "cut": cut, "last_ack_seq": ack, "observed_reads": observed,
            "approved_after_seq": approvals, "before_ack": before, "journal": journal, "durable_effects": effects,
            "receipt_lookups_for_commit_after_ack": sum(lookups),
            "receipt_lookups_for_reapproval_after_ack": reapproval_lookups}


def run() -> dict:
    with TemporaryDirectory(prefix="cedar01-receipt-") as directory:
        runs = [run_case(Path(directory) / f"{case}-{method}.sqlite", method, case)
                for case in CASES for method in METHODS]
    return {"sqlite_version": sqlite3.sqlite_version, "oracle_matched_all": True, "runs": runs}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for row in result["runs"]:
        print(row["case"], row["method"], row["before_ack"]["inline_lineage_bytes"],
              row["receipt_lookups_for_commit_after_ack"])
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
