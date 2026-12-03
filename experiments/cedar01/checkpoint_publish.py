"""Resume approved release candidates through an actual LangGraph SQLite checkpoint."""

from __future__ import annotations

import argparse
import json
import platform
import sqlite3
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType
from typing import Callable, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .continuity_release import UPSTREAM_COMMIT, UPSTREAM_SHA256, ContinuityReleaseSink, load_continuity
from .durable_sink import Effect
from .receipt_benchmark import CASES, ReceiptSink, assess, digest, materialize, staged_cost


METHODS = ("exact_inline", "scoped", "continuity_permit")
SCHEDULES = {"no_cut": (1, ()), "split_group": CASES["split_group"], "whole_group": CASES["whole_group"]}
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "cedar01_checkpoint_publish.json"


class ReleaseState(TypedDict, total=False):
    candidate: str
    envelope: str
    decision: str


def release_graph(saver: SqliteSaver, sink: ReceiptSink, origins: dict[str, int], observed: dict, entries: list):
    def stage(candidate: str) -> Effect:
        effect = materialize(sink, candidate, origins[candidate], observed)
        sink.approve(candidate, effect)
        return effect

    return checkpoint_graph(saver, stage, sink.commit, entries)


def checkpoint_graph(saver: SqliteSaver, stage: Callable[[str], Effect], commit: Callable[[str, Effect], str],
                     entries: list):
    def capture(state: ReleaseState) -> ReleaseState:
        candidate = state["candidate"]
        entries.append({"node": "capture", "candidate": candidate})
        return {"envelope": stage(candidate).encode()}

    def publish(state: ReleaseState) -> ReleaseState:
        candidate = state["candidate"]
        entries.append({"node": "publish", "candidate": candidate})
        if interrupt(candidate) != "publish":
            raise ValueError("Expected the fixture's publish signal")
        fields = json.loads(state["envelope"])
        fields["evidence"] = tuple(fields["evidence"])
        return {"decision": commit(candidate, Effect(**fields))}

    graph = StateGraph(ReleaseState)
    graph.add_node("capture", capture)
    graph.add_node("publish", publish)
    graph.add_edge(START, "capture")
    graph.add_edge("capture", "publish")
    graph.add_edge("publish", END)
    return graph.compile(checkpointer=saver)


def thread(candidate: str) -> dict:
    return {"configurable": {"thread_id": candidate}}


def run_case(directory: Path, method: str, case: str, core: ModuleType) -> dict:
    path = directory / f"{method}-{case}-sink.sqlite"
    checkpoint_path = str(directory / f"{method}-{case}-graph.sqlite")
    sink = ContinuityReleaseSink(path, core) if method == "continuity_permit" else ReceiptSink(path, method)
    root_b, cut = SCHEDULES[case]
    origins = {"old-a": 0, "old-b": root_b}
    observed: dict = {}
    entries: list = []
    checkpoints = {}
    with SqliteSaver.from_conn_string(checkpoint_path) as saver:
        graph = release_graph(saver, sink, origins, observed, entries)
        for candidate in origins:
            output = graph.invoke({"candidate": candidate}, thread(candidate))
            snapshot = graph.get_state(thread(candidate))
            if len(output.get("__interrupt__", ())) != 1 or snapshot.next != ("publish",):
                raise AssertionError(f"{candidate} must pause before commit")
            wire = snapshot.values["envelope"].encode()
            checkpoints[candidate] = {
                "checkpoint_id": snapshot.config["configurable"]["checkpoint_id"],
                "envelope_sha256": digest(wire), "envelope_bytes": len(wire),
            }
    if observed["old-a"]["content_sha256"] != observed["old-b"]["content_sha256"]:
        raise AssertionError("The two staged artifacts must contain the same bytes")
    if observed["old-a"]["receipt_sha256"] == observed["old-b"]["receipt_sha256"]:
        raise AssertionError("The two candidates must keep separate original receipts")
    staged = staged_cost(sink)
    staged["approval_support_bytes"] = staged.pop("inline_lineage_bytes")
    ack = max((sink.revoke(str(root)) for root in cut), default=0)
    before_resume = len(entries)
    read_count = len(observed)
    lookups = sink.receipt_lookups
    resumed = {"old-a": "stale_support" if cut else "accepted"}
    if cut:
        resumed["old-b"] = "accepted"
    with SqliteSaver.from_conn_string(checkpoint_path) as saver:
        # No origin selection data is supplied to the fresh graph instance.
        graph = release_graph(saver, sink, {}, observed, entries)
        for candidate, expected in resumed.items():
            snapshot = graph.get_state(thread(candidate))
            original = checkpoints[candidate]
            if (snapshot.next != ("publish",) or snapshot.values["candidate"] != candidate
                    or snapshot.config["configurable"]["checkpoint_id"] != original["checkpoint_id"]
                    or digest(snapshot.values["envelope"].encode()) != original["envelope_sha256"]):
                raise AssertionError(f"Process reopened an unexpected checkpoint for {candidate}")
            output = graph.invoke(Command(resume="publish"), thread(candidate))
            if output.get("decision") != expected or graph.get_state(thread(candidate)).next:
                raise AssertionError(f"Expected {expected} after resume of {candidate}, got {output.get('decision')}")
    with closing(sink.connect()) as db:
        journal = [dict(row) for row in db.execute("SELECT * FROM journal ORDER BY seq")]
        effects = [dict(row) for row in db.execute("SELECT * FROM effects ORDER BY seq")]
    attempts = [row for row in journal if row["kind"] == "ATTEMPT"]
    if len(attempts) != len(resumed) or any(row["seq"] <= ack for row in attempts):
        raise AssertionError("Each protected attempt must follow checkpoint resume and any ACK")
    for row in attempts + effects:
        row["envelope"] = json.loads(row["envelope"])
    assess(journal, effects, observed, dict.fromkeys(origins, 0))
    replays = sum(event["node"] == "capture" for event in entries[before_resume:])
    source_rereads = len(observed) - read_count
    if [row["candidate"] for row in effects] != ["old-b" if cut else "old-a"] or replays or source_rereads:
        raise AssertionError("Expected an authorized old candidate with no source reread or capture replay")
    return {
        "method": method, "schedule": case, "retired_roots": cut, "last_ack_seq": ack,
        "checkpoints": checkpoints, "adapter_reads": observed, "node_entries": entries,
        "staged_at_pause": staged, "source_rereads_after_resume": source_rereads, "capture_replays": replays,
        "receipt_lookups_after_resume": sink.receipt_lookups - lookups,
        "journal": journal, "durable_effects": effects,
        "upstream_bundle_checks_at_approval": getattr(sink, "bundle_checks", 0),
        "upstream_finality_checks": getattr(sink, "finality_checks", []),
    }


def run(core: ModuleType) -> dict:
    with TemporaryDirectory(prefix="cedar01-langgraph-") as directory:
        runs = [run_case(Path(directory), method, case, core) for case in SCHEDULES for method in METHODS]
    return {"python": platform.python_version(), "langgraph": version("langgraph"),
            "checkpoint_sqlite": version("langgraph-checkpoint-sqlite"), "cryptography": version("cryptography"),
            "sqlite_version": sqlite3.sqlite_version, "continuity_commit": UPSTREAM_COMMIT,
            "continuity_core_sha256": UPSTREAM_SHA256, "oracle_matched_all": True, "runs": runs}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--continuity-core", required=True, type=Path)
    parser.add_argument("--output", default=DEFAULT_OUTPUT, type=Path)
    args = parser.parse_args()
    result = run(load_continuity(args.continuity_core))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for item in result["runs"]:
        print(item["method"], item["schedule"], item["durable_effects"][0]["candidate"],
              item["receipt_lookups_after_resume"])
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
