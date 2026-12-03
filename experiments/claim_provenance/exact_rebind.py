"""Measure exact-effect rebinding by replaying the six recorded QA reports."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from authority.fence import AuthorityEpoch, RevocationFrontier
from experiments.claim_provenance.llm_projected import GOLD_RELEASE, PAIRS


RESULTS = Path(__file__).with_name("results")


@dataclass(frozen=True)
class Envelope:
    operation: str
    target: str
    verdict: str | None
    receipt: tuple[str, ...] = ()

    def wire(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()

    def digest(self) -> str:
        return hashlib.sha256(self.wire()).hexdigest()


@dataclass(frozen=True)
class Witness:
    """A complete proof supplied by the trusted fixture policy evaluator."""

    effect: Envelope
    sources: frozenset[AuthorityEpoch]


def exact_gate(effect: Envelope, proof: Witness | None, frontier: RevocationFrontier) -> str:
    if proof is None or not proof.sources:
        return "no sufficient witness"
    if proof.effect.wire() != effect.wire():
        return "effect changed"
    if not frontier.is_live(set(proof.sources)):
        return "witness retired before acceptance"
    return "accept"


def replay(record: dict) -> dict:
    fixtures = {case_id: (rehearsed, approved) for case_id, rehearsed, approved in PAIRS}
    outcomes = []
    for index, trial in enumerate(record["trials"], start=1):
        case_id = trial["pair_id"]
        rehearsed, approved = fixtures[case_id]
        expected_records = {
            "E_C": f"A clean staging rehearsal was recorded for the {rehearsed} migration.",
            "E_D": f"The signed approval covers the {approved} migration.",
        }
        if any(trial["evidence"].get(source) != text for source, text in expected_records.items()):
            raise ValueError(f"The recorded input differs from the trusted fixture: {case_id}")
        frontier = RevocationFrontier()
        for event in trial["events"]:
            if event["kind"] == "ACK":
                frontier.revoke(event["authority"], event["retired_epoch"] + 1)
        original = trial["workflows"]["mixed_verified_replay"]["old"]
        old_release = Envelope("publish_release_verdict", f"qa-report-{index}", original["release"]["value"])
        old_quality = Envelope("publish_quality_verdict", f"qa-report-{index}", original["quality"]["value"])
        rebuilt = Envelope(old_release.operation, old_release.target, "ready" if rehearsed == approved else "hold")
        proof = Witness(rebuilt, frozenset({("C", 0), ("D", 0)}))
        old_verdict = exact_gate(old_release, proof, frontier)
        replacement = "unneeded" if old_verdict == "accept" else exact_gate(rebuilt, proof, frontier)
        quality = exact_gate(old_quality, None, frontier)
        if old_verdict == "accept" and old_release.wire() != rebuilt.wire():
            raise AssertionError("Exact rebind changed the operation or payload")

        # The original lineage stays unknown. This oracle checks the current exact-effect contract.
        published = old_release if old_verdict == "accept" else rebuilt if replacement == "accept" else None
        valid_effect = published is None or (
            published.operation == "publish_release_verdict"
            and published.target == f"qa-report-{index}"
            and published.verdict == GOLD_RELEASE[case_id]
            and frontier.get("C") == frontier.get("D") == 0
        )
        outcomes.append({
            "case_id": case_id,
            "a_score": trial["a_score"],
            "old_candidate": f"{index}/{original['release']['artifact_id']}/release",
            "old_effect": asdict(old_release),
            "old_effect_sha256": old_release.digest(),
            "old_release_correct": old_release.verdict == GOLD_RELEASE[case_id],
            "old_release_gate": old_verdict,
            "old_quality_gate": quality,
            "replacement_gate": replacement,
            "accepted_candidate": (
                f"{index}/{original['release']['artifact_id']}/release" if old_verdict == "accept"
                else f"{index}/replacement/release" if replacement == "accept" else None
            ),
            "bound_effect": asdict(proof.effect),
            "bound_effect_sha256": proof.effect.digest(),
            "current_witness": sorted(proof.sources),
            "invalid_effect_accepted": not valid_effect or quality == "accept",
        })
    return {
        "policy": "current independent proof for unchanged exact effect",
        "case_count": len(outcomes),
        "old_release_correct": sum(row["old_release_correct"] for row in outcomes),
        "old_release_retained": sum(row["old_release_gate"] == "accept" for row in outcomes),
        "new_release_accepted": sum(row["replacement_gate"] == "accept" for row in outcomes),
        "old_quality_blocked": sum(row["old_quality_gate"] != "accept" for row in outcomes),
        "invalid_effects_accepted": sum(row["invalid_effect_accepted"] for row in outcomes),
        "model_calls": 0,
        "outcomes": outcomes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=RESULTS / "llm_projected.json")
    parser.add_argument("--output", type=Path, default=RESULTS / "exact_rebind.json")
    args = parser.parse_args()
    record = json.loads(args.input.read_text(encoding="utf-8"))
    if record.get("status") != "complete" or not record["trials"]:
        parser.error("Input must contain a completed projected pilot")
    result = replay(record)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "outcomes"}, indent=2))
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
