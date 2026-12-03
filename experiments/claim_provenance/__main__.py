"""Run the claim provenance benchmark and save the observed decisions."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from authority.fence import RevocationFrontier
from experiments.claim_provenance.baselines import BASELINES
from experiments.claim_provenance.fixtures import (
    EVIDENCE,
    FIXTURES,
    Fixture,
    Observation,
    build_claim,
)
from experiments.claim_provenance.oracle import GOLD, assess


CONTROL = "trusted_claim_reads"
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "claim_provenance.json"


def _attempt(
    case_id: str,
    observation: Observation,
    captured_reads: tuple[str, ...],
    frontier: RevocationFrontier,
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    candidate = observation.candidate
    selected = {
        name: select(observation) for name, select in BASELINES.items()
    }
    selected[CONTROL] = captured_reads
    decisions = {}
    for name, source_ids in selected.items():
        support = {EVIDENCE[source].authority for source in source_ids}
        committed = bool(support) and frontier.is_live(support)
        decisions[name] = {
            "support_ids": source_ids,
            "committed": committed,
            "reason": "support current" if committed else "support stale or absent",
        }

    acks = tuple(
        (event["root"], event["epoch"]) for event in events if event["kind"] == "ACK"
    )
    gold = assess(case_id, candidate, EVIDENCE, acks)
    if (
        captured_reads != gold.actual_ids
        or not gold.semantic_correct
        or gold.allowed != gold.expected_accept
    ):
        raise ValueError(f"Fixture or runtime trace disagrees with gold: {case_id} {candidate}")

    return {
        "kind": "COMMIT_ATTEMPT",
        "observation": asdict(observation),
        "runtime_reads": captured_reads,
        "oracle": asdict(gold),
        "decisions": decisions,
    }


def _run_case(fixture: Fixture) -> dict[str, Any]:
    frontier = RevocationFrontier()
    events: list[dict[str, Any]] = [{"kind": "READ_ARTIFACT", "read_ids": fixture.read_ids}]

    old_claims = []
    for recipe in fixture.claims:
        observation, captured_reads = build_claim(recipe, fixture.read_ids)
        old_claims.append((observation, captured_reads))
        events.append({"kind": "BUILD_CLAIM", "candidate": asdict(observation.candidate)})

    root = fixture.revoked_root
    frontier.revoke(root, 1)
    for kind in ("REVOKE", "SINK_FENCE", "ACK"):
        events.append({"kind": kind, "root": root, "epoch": 1})

    for observation, captured_reads in old_claims:
        events.append(_attempt(fixture.case_id, observation, captured_reads, frontier, events))

    for recipe in fixture.claims:
        if recipe.recover:
            live_ids = tuple(
                source for source in fixture.read_ids
                if frontier.is_live({EVIDENCE[source].authority})
            )
            observation, captured_reads = build_claim(recipe, live_ids, revision=1)
            events.append({
                "kind": "RECOMPUTE",
                "read_ids": live_ids,
                "candidate": asdict(observation.candidate),
            })
            events.append(_attempt(fixture.case_id, observation, captured_reads, frontier, events))

    return {"case_id": fixture.case_id, "events": events}


def run_benchmark() -> dict[str, Any]:
    cases = [_run_case(fixture) for fixture in FIXTURES]
    attempts = [
        (case["case_id"], event)
        for case in cases for event in case["events"] if event["kind"] == "COMMIT_ATTEMPT"
    ]
    keys = [
        (case_id, event["observation"]["candidate"]["claim_id"],
         event["observation"]["candidate"]["revision"])
        for case_id, event in attempts
    ]
    if len(keys) != len(GOLD) or set(keys) != set(GOLD):
        raise ValueError("Attempt coverage differs from the frozen gold labels")

    old = [event for key, (_, event) in zip(keys, attempts) if key[2] == 0]
    recovery = [event for key, (_, event) in zip(keys, attempts) if key[2] != 0]
    must_block = [event for event in old if not event["oracle"]["allowed"]]
    must_keep = [event for event in old if event["oracle"]["allowed"]]
    summary = {}
    for name in (*BASELINES, CONTROL):
        summary[name] = {
            "unsafe_accepts": sum(event["decisions"][name]["committed"] for event in must_block),
            "lost_preservation": sum(not event["decisions"][name]["committed"] for event in must_keep),
            "successful_recoveries": sum(
                event["decisions"][name]["committed"] and event["oracle"]["allowed"]
                for event in recovery
            ),
        }

    return {
        "evidence": {source: asdict(item) for source, item in EVIDENCE.items()},
        "totals": {
            "cases": len(cases),
            "old_claims_to_block": len(must_block),
            "old_claims_to_keep": len(must_keep),
            "scheduled_recoveries": len(recovery),
        },
        "summary": summary,
        "cases": cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run_benchmark()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")

    counts = result["totals"]
    for name, stats in result["summary"].items():
        print(
            f"{name}: unsafe accepts {stats['unsafe_accepts']}/{counts['old_claims_to_block']}, "
            f"lost preservation {stats['lost_preservation']}/{counts['old_claims_to_keep']}, "
            f"recoveries {stats['successful_recoveries']}/{counts['scheduled_recoveries']}"
        )
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
