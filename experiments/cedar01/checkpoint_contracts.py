"""Compare preservation contracts on byte-identical effects after LangGraph resume."""

from __future__ import annotations

import argparse
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass, replace
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from .checkpoint_publish import checkpoint_graph, thread
from .continuity_release import UPSTREAM_COMMIT, ContinuityReleaseSink, load_continuity
from .durable_sink import Effect
from .receipt_benchmark import digest, materialize, read_source


POLICIES = ("current_effect", "original_read")


@dataclass(frozen=True)
class Schedule:
    candidate: str
    witness: str | None = None
    retire_after_rebind: int | None = None
    new_witness_root: int | None = None


CASES = {
    "a_with_current_b": Schedule("old-a", "old-b"),
    "b_with_current_b": Schedule("old-b", "old-b"),
    "b_retired_after_rebind": Schedule("old-b", "old-b", 1),
    "a_without_rebind": Schedule("old-a"),
}
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "cedar01_checkpoint_contracts.json"


class ContractSink(ContinuityReleaseSink):
    def __init__(self, path: Path, core: ModuleType, contract: str) -> None:
        super().__init__(path, core)
        self.preservation = contract
        with self.writer() as db:
            db.execute("""
                CREATE TABLE original_read(candidate TEXT PRIMARY KEY REFERENCES staged(id),
                    root TEXT NOT NULL REFERENCES authority(root), receipt TEXT NOT NULL REFERENCES receipt(digest))
            """)

    def receipt_effect(self, effect: Effect, receipt: str) -> Effect:
        return replace(effect, evidence=(receipt,))

    def current_witness(self, db: sqlite3.Connection, candidate: str, effect: Effect, receipt: str) -> int:
        receipt_effect = self.receipt_effect(effect, receipt)
        root = self.load_origin(db, candidate, json.loads(receipt_effect.encode()))
        if root is None or db.execute("SELECT 1 FROM authority WHERE root = ? AND epoch = 0 AND live = 1",
                                      (str(root),)).fetchone() is None:
            raise ValueError(f"The fixture needs an authenticated live witness for {candidate}")
        return root

    def prepare(self, candidate: str, origin: int, observed: dict) -> Effect:
        receipt_effect = materialize(self, candidate, origin, observed)
        effect = replace(receipt_effect, evidence=())
        self.register_approval(candidate, effect, receipt_effect.evidence[0])
        return effect

    def register_approval(self, candidate: str, effect: Effect, receipt: str) -> None:
        with self.writer() as db:
            root = self.current_witness(db, candidate, effect, receipt)
            permit = self.issue_support(candidate, effect, root, receipt)
            db.execute("INSERT INTO staged VALUES (?, ?, ?)", (candidate, effect.encode(), permit))
            db.execute("INSERT INTO original_read VALUES (?, ?, ?)", (candidate, str(root), receipt))

    def rebind(self, candidate: str, effect: Effect, witness: str, receipt: str) -> dict:
        with self.writer() as db:
            envelope = effect.encode()
            stage = db.execute("SELECT envelope, support FROM staged WHERE id = ?", (candidate,)).fetchone()
            if stage is None or stage["envelope"] != envelope:
                raise ValueError("A rebind must keep the approved effect byte-for-byte")
            root = self.current_witness(db, witness, effect, receipt)
            permit = self.issue_support(candidate, effect, root, receipt)
            previous = json.loads(stage["support"])
            current = json.loads(permit)
            if previous["action_digest"] != current["action_digest"]:
                raise AssertionError("The new permit must sign the same upstream action")
            db.execute("UPDATE staged SET support = ? WHERE id = ?", (permit, candidate))
            db.execute("INSERT INTO journal(kind, subject, result, envelope) VALUES ('REBIND', ?, ?, ?)",
                       (candidate, witness, envelope))
        return {"action_digest": current["action_digest"], "previous_grant": previous["grant_id"],
                "current_grant": current["grant_id"]}

    def validate_support(self, db: sqlite3.Connection, stage: sqlite3.Row) -> str:
        result = super().validate_support(db, stage)
        if result != "accepted" or self.preservation == "current_effect":
            return result
        source = db.execute("""
            SELECT authority.live, authority.epoch FROM original_read JOIN authority USING (root)
            WHERE candidate = ?
        """, (stage["id"],)).fetchone()
        if source is None:
            return "unknown_support"
        return "accepted" if source["live"] and source["epoch"] == 0 else "retired_origin"


def score(journal: list[dict], audit: dict, reference: Effect | None = None) -> dict:
    """Derive both policy verdicts from observed reads and the order of control events."""
    if not journal or journal[-1]["kind"] != "ATTEMPT" or any(row["kind"] == "ATTEMPT" for row in journal[:-1]):
        raise AssertionError("The release trace must contain exactly one terminal protected attempt")
    if reference is None:
        effects = {candidate: {"effect_id": "release-R1", "operation": "PUBLISH_ARTIFACT", "target": "R1",
                               "outcome": read["content_sha256"], "evidence": []} for candidate, read in audit.items()}
    else:
        effects = dict.fromkeys(audit, json.loads(reference.encode()))
    witness_for = {candidate: candidate for candidate in audit}
    cuts: set[int] = set()
    retired: set[int] = set()
    for item in journal:
        kind, subject = item["kind"], item["subject"]
        if kind == "CUT":
            cuts.add(int(subject))
        elif kind == "ACK":
            if int(subject) not in cuts or int(subject) in retired:
                raise AssertionError("Unexpected local ACK")
            retired.add(int(subject))
        elif kind == "WITNESS_READ":
            if (not retired or retired != cuts or audit[subject]["root"] in retired
                    or item["result"] != audit[subject]["receipt_sha256"]):
                raise AssertionError("A new witness must be captured after ACK with a live source receipt")
        elif kind == "REBIND":
            new_witness = item["result"]
            if (retired != cuts or audit[new_witness]["root"] in retired
                    or audit[new_witness]["content_sha256"] != audit[subject]["content_sha256"]
                    or json.loads(item["envelope"]) != effects[subject]):
                raise AssertionError("Rebind was inconsistent with the recorded current witness")
            witness_for[subject] = new_witness
        elif kind == "ATTEMPT":
            if cuts != retired or json.loads(item["envelope"]) != effects[subject]:
                raise AssertionError("Commit must evaluate the original approved byte string after ACK")
            original, witness = audit[subject], audit[witness_for[subject]]
            if witness["content_sha256"] != original["content_sha256"]:
                raise AssertionError("Fixture witness did not cover the same content")
            current = "stale_support" if witness["root"] in retired else "accepted"
            origin = "retired_origin" if current == "accepted" and original["root"] in retired else current
            return {"current_effect": current, "original_read": origin, "seq": item["seq"],
                    "original_source": original["root"], "witness_source": witness["root"]}
        else:
            raise AssertionError(f"Unexpected {kind}")
    raise AssertionError("No protected attempt to evaluate")


def run_case(sink: ContractSink, case: str, reference: Effect | None = None, *,
             schedule: Schedule | None = None, origins: dict[str, int] | None = None) -> dict:
    contract = sink.preservation
    checkpoint = str(sink.path.with_suffix(".checkpoint.sqlite"))
    schedule = CASES[case] if schedule is None else schedule
    selected = schedule.candidate
    if origins is None:
        origins = {"old-a": 0, "old-b": 1}
    observed: dict = {}
    entries: list = []
    approved: dict[str, str] = {}
    checkpoints = {}
    with SqliteSaver.from_conn_string(checkpoint) as saver:
        def prepare(candidate: str) -> Effect:
            return sink.prepare(candidate, origins[candidate], observed)

        graph = checkpoint_graph(saver, prepare, sink.commit, entries)
        for candidate in origins:
            output = graph.invoke({"candidate": candidate}, thread(candidate))
            snapshot = graph.get_state(thread(candidate))
            if snapshot.next != ("publish",) or len(output.get("__interrupt__", ())) != 1:
                raise AssertionError("Expected an approved candidate paused before publish")
            approved[candidate] = snapshot.values["envelope"]
            checkpoints[candidate] = snapshot.config["configurable"]["checkpoint_id"]
    wire = approved[selected]
    if (len(set(approved.values())) != 1
            or len({read["receipt_sha256"] for read in observed.values()}) != len(origins)):
        raise AssertionError("Effects must have the same bytes and distinct historical receipts")

    ack = sink.revoke("0")
    rebind_trace = None
    if schedule.witness:
        fields = json.loads(wire)
        fields["evidence"] = tuple(fields["evidence"])
        if schedule.new_witness_root is not None:
            read_source(sink, schedule.witness, schedule.new_witness_root, observed, witness=True)
        rebind_trace = sink.rebind(selected, Effect(**fields), schedule.witness,
                                   observed[schedule.witness]["receipt_sha256"])
    if schedule.retire_after_rebind is not None:
        ack = sink.revoke(str(schedule.retire_after_rebind))

    def no_capture(candidate: str) -> Effect:
        raise AssertionError(f"Checkpoint resume repeated capture for {candidate}")

    with SqliteSaver.from_conn_string(checkpoint) as saver:
        graph = checkpoint_graph(saver, no_capture, sink.commit, entries)
        snapshot = graph.get_state(thread(selected))
        if (snapshot.values["envelope"] != wire or snapshot.values["candidate"] != selected
                or snapshot.config["configurable"]["checkpoint_id"] != checkpoints[selected]):
            raise AssertionError("Resume must load the original approved candidate")
        decision = graph.invoke(Command(resume="publish"), thread(selected))["decision"]
        if graph.get_state(thread(selected)).next:
            raise AssertionError("The selected release did not finish")

    with closing(sink.connect()) as db:
        journal = [dict(row) for row in db.execute("SELECT * FROM journal ORDER BY seq")]
        effects = [dict(row) for row in db.execute("SELECT * FROM effects ORDER BY seq")]
        saved_origins = [dict(row) for row in db.execute("SELECT * FROM original_read ORDER BY candidate")]
    oracle = score(journal, observed, reference)
    if oracle["seq"] <= ack or decision != oracle[contract]:
        raise AssertionError(f"Unexpected {contract} decision for {case}")
    if any(row["envelope"] != wire for row in journal if row["kind"] in {"REBIND", "ATTEMPT"}):
        raise AssertionError("Rebind and commit must preserve the exact approved wire bytes")
    effect_id = reference.effect_id if reference is not None else "release-R1"
    expected_ledger = [{"id": effect_id, "candidate": selected, "envelope": wire,
                        "seq": oracle["seq"]}] if decision == "accepted" else []
    if effects != expected_ledger:
        raise AssertionError("The durable ledger must agree on identity and exact effect bytes")
    expected_origins = [{"candidate": candidate, "root": str(read["root"]), "receipt": read["receipt_sha256"]}
                        for candidate, read in sorted(observed.items()) if candidate in origins]
    if saved_origins != expected_origins:
        raise AssertionError("Rebinding authority must preserve original lineage")
    return {"case": case, "policy": contract, "candidate": selected, "effect_sha256": digest(wire.encode()),
            "approved_envelopes": approved, "checkpoint_ids": checkpoints, "adapter_reads": observed,
            "journal": journal, "oracle": oracle, "decision": decision, "durable_effects": effects,
            "rebind": rebind_trace, "native_finality": sink.finality_checks,
            "recovery_source_reads": len(observed) - len(origins),
            "node_entries": entries}


def run(core: ModuleType) -> dict:
    with TemporaryDirectory(prefix="cedar01-contracts-") as path:
        rows = [run_case(ContractSink(Path(path) / f"{case}-{contract}.sqlite", core, contract), case)
                for case in CASES for contract in POLICIES]
    return {"upstream_commit": UPSTREAM_COMMIT, "langgraph": version("langgraph"), "runs": rows,
            **paired_metrics(rows)}


def paired_metrics(rows: list[dict]) -> dict:
    pairs = list(zip(rows[::2], rows[1::2]))
    for effect, lineage in pairs:
        for key in ("case", "candidate", "approved_envelopes", "adapter_reads", "effect_sha256", "oracle",
                    "native_finality", "rebind"):
            if effect[key] != lineage[key]:
                raise AssertionError(f"The policy arms differ in a matched input or shared gate: {key}")
    return {"different_expected_decisions": sum((effect["decision"] == "accepted") != (lineage["decision"] == "accepted")
                                                for effect, lineage in pairs),
            "current_effect_graded_as_original_read": sum(effect["decision"] == "accepted"
                                                         and lineage["oracle"]["original_read"] != "accepted"
                                                         for effect, lineage in pairs),
            "original_read_graded_as_current_effect": sum(lineage["decision"] != "accepted"
                                                         and effect["oracle"]["current_effect"] == "accepted"
                                                         for effect, lineage in pairs)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continuity-core", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run(load_continuity(args.continuity_core))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for row in result["runs"]:
        print(row["case"], row["policy"], row["decision"])
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
