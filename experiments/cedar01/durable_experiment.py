"""Replay the CEDAR-01 orders with an actual local effects ledger."""

from __future__ import annotations

import argparse
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from .durable_oracle import assess
from .durable_sink import DurableSink, Effect


READY = "PUBLISH_READY"
C_STATUS = "PUBLISH_C_STATUS"
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "cedar01_durable_sink.json"


class Workload:
    def __init__(self, sink: DurableSink, mode: str) -> None:
        self.sink = sink
        self.mode = mode
        self.source_reads: dict[str, list[dict]] = {}
        self.operations: dict[str, str] = {}
        self.claim_support: dict[str, set[tuple[str, int]]] = {}

    def read(self, candidate: str, root: str) -> sqlite3.Row:
        with closing(self.sink.connect()) as db:
            observed = db.execute("""
                SELECT evidence.*, (SELECT coalesce(max(seq), 0) FROM journal) AS observed_after_seq
                FROM evidence JOIN authority USING (root)
                WHERE root = ? AND authority.live = 1 AND authority.epoch = evidence.epoch
            """, (root,)).fetchone()
        if observed is None:
            raise PermissionError(f"No live evidence for {root}")
        # Capture at the source boundary, independently of stage's supplied support.
        self.source_reads[candidate].append(dict(observed))
        return observed

    def prepare(self, candidate: str, operation: str, roots: str, *, same_batch_as: str | None = None,
                pause: tuple[Event, Event] | None = None, unknown: bool = False) -> Effect | None:
        self.operations[candidate] = operation
        self.source_reads[candidate] = []
        records = []
        for root in roots:
            records.append(self.read(candidate, root))
            if len(records) == 1 and pause is not None:
                entered, resume = pause
                entered.set()
                await_event(resume)
        if operation == READY and (len({row["root"] for row in records}) < 2 or min(row["score"] for row in records) < 80):
            return None
        if operation == READY:
            effect_id, outcome = "effect_D1", "READY"
        else:
            assert operation == C_STATUS and roots == "C" and records[0]["score"] >= 80
            effect_id, outcome = "effect_D2", "OK"
        effect = Effect(effect_id, operation, "R1", outcome, tuple(row["id"] for row in records))
        support = {(row["root"], row["epoch"]) for row in records}
        self.claim_support[candidate] = support
        if self.mode == "whole_batch" and same_batch_as is not None:
            support = support | self.claim_support[same_batch_as]
        self.sink.stage(candidate, effect, None if unknown else tuple(sorted(support)))
        return effect


def await_event(event: Event) -> None:
    if not event.wait(timeout=5):
        raise TimeoutError("A scheduled worker did not reach its checkpoint")


def require_equal(actual: object, expected: object) -> None:
    if actual != expected:
        raise AssertionError(f"Expected {expected!r}, got {actual!r}")


def run_cut_first(workload: Workload) -> dict:
    sink = workload.sink
    paused, resume = Event(), Event()

    def recompute() -> str:
        effect = workload.prepare("D1_new", READY, "BC", pause=(paused, resume))
        assert effect is not None
        return sink.commit("D1_new", effect)

    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(recompute)
        try:
            await_event(paused)
            ack = sink.revoke("B")
        finally:
            resume.set()
        require_equal(pending.result(timeout=5), "stale_support")
    return {"ack_b_seq": ack, "paused_after_reading_b": True}


def run_write_first(workload: Workload) -> dict:
    sink = workload.sink
    effect = workload.prepare("D1_new", READY, "BC")
    assert effect is not None
    validated, resume = Event(), Event()

    def pause_before_write() -> None:
        validated.set()
        await_event(resume)

    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(sink.commit, "D1_new", effect, before_write=pause_before_write)
        try:
            await_event(validated)
            try:
                sink.revoke("B", timeout=0)
            except sqlite3.OperationalError as error:
                if getattr(error, "sqlite_errorname", None) != "SQLITE_BUSY" and str(error) != "database is locked":
                    raise
            else:
                raise AssertionError("Revocation crossed a protected validation/write transaction")
        finally:
            resume.set()
        require_equal(pending.result(timeout=5), "accepted")
    return {"ack_b_seq": sink.revoke("B"), "concurrent_writer_lock_observed": True}


def observe(workload: Workload) -> dict:
    # Read the effects using a fresh connection after the workers and writers exit.
    with closing(workload.sink.connect()) as db:
        journal = [dict(row) for row in db.execute("SELECT * FROM journal ORDER BY seq")]
        effects = [dict(row) for row in db.execute("SELECT * FROM effects ORDER BY seq")]
        stages = {row["id"]: row["support"] for row in db.execute("SELECT id, support FROM staged")}
    for row in journal + effects:
        if row["envelope"] is not None:
            row["envelope"] = json.loads(row["envelope"])
    oracle = assess(journal, effects, workload.source_reads, workload.operations, stages)
    return {"source_reads": workload.source_reads,
            "declared_support": {key: json.loads(value) if value is not None else None for key, value in stages.items()},
            "journal": journal, "durable_effects": effects, "oracle": oracle}


def run_order(path: Path, mode: str, order: str) -> dict:
    sink = DurableSink(path)
    workload = Workload(sink, mode)
    old_d1 = workload.prepare("D1_old", READY, "ABC")
    d2 = workload.prepare("D2_old", C_STATUS, "C", same_batch_as="D1_old")
    assert old_d1 is not None and d2 is not None
    sink.revoke("A")
    require_equal(sink.commit("D1_old", old_d1), "stale_support")
    race = run_cut_first(workload) if order == "cut_first" else run_write_first(workload)
    require_equal(workload.prepare("D1_recheck", READY, "C"), None)
    expected_d2 = "accepted" if mode == "claim_exact" else "stale_support"
    require_equal(sink.commit("D2_old", d2), expected_d2)
    if mode == "whole_batch":
        # Give the coarse baseline a clean replay of just the affected effect.
        replacement = workload.prepare("D2_replay", C_STATUS, "C")
        require_equal(replacement, d2)
        assert replacement is not None
        require_equal(sink.commit("D2_replay", replacement), "accepted")
    result = observe(workload)
    expected_ids = ["effect_D1", "effect_D2"] if order == "write_first" else ["effect_D2"]
    attempt_seq = next(row["seq"] for row in result["journal"] if row["subject"] == "D1_new")
    require_equal(attempt_seq < race["ack_b_seq"], order == "write_first")
    read_b, read_c = result["source_reads"]["D1_new"]
    require_equal(read_b["observed_after_seq"] < race["ack_b_seq"], True)
    require_equal(read_c["observed_after_seq"] >= race["ack_b_seq"], order == "cut_first")
    require_equal([row["id"] for row in result["durable_effects"]], expected_ids)
    return {"mode": mode, "order": order, "schedule": race, "d1_recheck": "insufficient_evidence",
            "d2_original_preserved": result["durable_effects"][-1]["candidate"] == "D2_old",
            "d2_recovery_source_reads": len(workload.source_reads.get("D2_replay", [])), **result}


def run_control(path: Path) -> dict:
    sink = DurableSink(path)
    workload = Workload(sink, "claim_exact")
    d1 = workload.prepare("D1_old", READY, "ABC")
    d2 = workload.prepare("D2_old", C_STATUS, "C")
    unknown = workload.prepare("D2_unknown", C_STATUS, "C", unknown=True)
    assert d1 is not None and d2 is not None and unknown is not None
    require_equal(sink.commit("D2_unknown", unknown), "unknown_support")
    require_equal(sink.commit("D1_old", replace(d1, target="R2")), "binding_mismatch")
    require_equal(sink.commit("D1_old", replace(d1, evidence=("E_B", "E_C"))), "binding_mismatch")
    with sink.writer() as db:
        db.execute("""CREATE TRIGGER fail_effect BEFORE INSERT ON effects
                      BEGIN SELECT RAISE(ABORT, 'injected ledger failure'); END""")
    try:
        sink.commit("D1_old", d1)
    except sqlite3.IntegrityError as error:
        require_equal(str(error), "injected ledger failure")
    else:
        raise AssertionError("The ledger failure was not exercised")
    with sink.writer() as db:
        require_equal(db.execute("SELECT count(*) FROM journal").fetchone()[0], 3)
        require_equal(db.execute("SELECT count(*) FROM effects").fetchone()[0], 0)
        db.execute("DROP TRIGGER fail_effect")
    require_equal(sink.commit("D1_old", d1), "accepted")
    require_equal(sink.commit("D2_old", d2), "accepted")
    require_equal(sink.commit("D2_old", d2), "duplicate")
    result = observe(workload)
    require_equal([row["id"] for row in result["durable_effects"]], ["effect_D1", "effect_D2"])
    return {"mode": "claim_exact", "order": "no_cut_control", "ledger_failure_rolled_back": True, **result}


def run() -> dict:
    with TemporaryDirectory(prefix="cedar01-sink-") as directory:
        root = Path(directory)
        runs = [run_order(root / f"{mode}-{order}.sqlite", mode, order)
                for mode in ("claim_exact", "whole_batch") for order in ("cut_first", "write_first")]
        runs.append(run_control(root / "control.sqlite"))
    for result in runs:
        oracle = result["oracle"]
        require_equal(oracle["ledger_matches_accepted_attempts"], True)
        require_equal(oracle["wrongly_accepted"], 0)
        expected = 1 if result["mode"] == "whole_batch" else 0
        require_equal(oracle["eligible_but_blocked"], expected)
    return {"sqlite_version": sqlite3.sqlite_version, "sink": "SQLite WAL, synchronous FULL, BEGIN IMMEDIATE",
            "runs": runs}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for scenario in result["runs"]:
        effects = [(effect["id"], effect["candidate"]) for effect in scenario["durable_effects"]]
        print(scenario["mode"], scenario["order"], effects)
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
