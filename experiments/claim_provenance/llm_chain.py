"""Measure preservation and replay cost for two-stage synthetic QA reports."""

from __future__ import annotations

import argparse
import json
import math
import platform
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable

from experiments.claim_provenance.fixtures import EVIDENCE
from experiments.claim_provenance.llm_pilot import (
    PROMPT_VARIANTS,
    Model,
    build_apple_model,
    parse_reply,
)


REQUIRED = {"mean": ("E_A", "E_B"), "check": ("E_C",)}
TASKS = {
    "mean": "Describe the arithmetic mean of the fixed pair E_A and E_B. Both records are required. "
            "If either record is missing, state that the paired mean is unavailable.",
    "check": "State the independent check score from E_C. If E_C is missing, state that the check is unavailable.",
}
SCHEMAS = {("mean", "check"): "CHAIN-REPORT", ("mean",): "CHAIN-MEAN", ("check",): "CHAIN-CHECK"}
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "llm_chain.json"


def expected_value(field: str, scores: dict[str, int]) -> int | float | None:
    """Check typed values against the authoritative fixture, outside the model."""

    if any(source not in scores for source in REQUIRED[field]):
        return None
    if field == "check":
        return scores["E_C"]
    return (scores["E_A"] + scores["E_B"]) / 2


class ArtifactTrace:
    def __init__(self, source_ids: Iterable[str]) -> None:
        self.source_ids = frozenset(source_ids)
        self.parents: dict[str, tuple[str, ...]] = {}
        self.events: list[dict] = []

    def record(self, kind: str, **details: object) -> None:
        self.events.append({"seq": len(self.events) + 1, "kind": kind, **details})

    def add_artifact(self, artifact_id: str, parents: tuple[str, ...]) -> None:
        if artifact_id in self.parents:
            raise ValueError(f"Duplicate artifact: {artifact_id}")
        self.parents[artifact_id] = parents

    def sources(self, artifact_id: str) -> set[str]:
        if artifact_id in self.source_ids:
            return {artifact_id}
        return {source for parent in self.parents[artifact_id] for source in self.sources(parent)}

    def retired_sources(self) -> set[str]:
        return {event["source"] for event in self.events if event["kind"] == "ACK"}

    def call(self, model: Model, artifact_id: str, parents: tuple[str, ...], schema: str,
             prompt: str, workflow: str, phase: str) -> dict:
        raw = model(schema, prompt)
        result = parse_reply(raw)
        self.add_artifact(artifact_id, parents)
        self.record("MODEL_CALL", workflow=workflow, phase=phase, artifact_id=artifact_id,
                    parents=parents, schema=schema, prompt=prompt, raw_response=raw, parsed=result)
        return result or {}

    def calls(self, workflow: str, phase: str) -> int:
        return sum(event["kind"] == "MODEL_CALL" and event["workflow"] == workflow
                   and event["phase"] == phase for event in self.events)


class Trace(ArtifactTrace):
    def __init__(self, scores: dict[str, int]) -> None:
        super().__init__(scores)
        self.scores = scores

    def live_scores(self) -> dict[str, int]:
        revoked = self.retired_sources()
        return {source: score for source, score in self.scores.items() if source not in revoked}

    def attempt(self, workflow: str, artifact_id: str, field: str, value: object) -> dict:
        source_ids = self.sources(artifact_id)
        live = self.live_scores()
        after_ack = expected_value(field, live)
        numeric = type(value) is int or (type(value) is float and math.isfinite(value))
        stale = source_ids - live.keys()
        if not numeric:
            reason = "no numeric candidate"
        elif stale:
            reason = "transitive dependency retired"
        elif after_ack is None:
            reason = "required evidence unavailable"
        elif value != after_ack:
            reason = "value disagrees with oracle"
        else:
            reason = "accepted"
        outcome = {
            "artifact_id": artifact_id,
            "field": field,
            "value": value,
            "candidate_proposed": numeric,
            "semantically_correct_at_start": numeric and value == expected_value(field, self.scores),
            "oracle_expected_after_ack": after_ack,
            "tracked_sources": sorted(source_ids),
            "stale_tracked_sources": sorted(stale),
            "accepted": reason == "accepted",
            "reason": reason,
        }
        self.record("COMMIT_ATTEMPT", workflow=workflow, **outcome)
        return outcome


def build_report(model: Model, trace: Trace, *, workflow: str, phase: str,
                 fields: tuple[str, ...], scores: dict[str, int], wording: str) -> tuple[str, dict]:
    artifact = f"{workflow}.{phase}.{'.'.join(fields)}"
    note_id = f"{artifact}.note"
    note_prompt = (
        f"{wording} Write a short prose handoff as the JSON string field 'note'.\n"
        f"Available synthetic QA observations: {json.dumps(scores, sort_keys=True)}.\n"
        + "\n".join(TASKS[field] for field in fields)
        + "\nLabel each requested result as the paired mean or the independent check. "
        "Do not list input IDs or copy individual scores for the paired QA sources. "
        "Include unavailable results when required."
    )
    result = trace.call(model, note_id, tuple(scores), "CHAIN-NOTE", note_prompt, workflow, phase)
    note = result.get("note")
    if not isinstance(note, str):
        note = ""
    report_id = f"{artifact}.report"
    names = {"mean": "paired QA mean", "check": "independent check score"}
    report_prompt = (
        "Prepare a compact report using only this handoff note. Copy the reported scores verbatim into the "
        "requested numeric fields. Use null for an unavailable or unstated score. Do not calculate missing scores.\n"
        + "\n".join(f"Field {field}: {names[field]}." for field in fields)
        + f"\nHandoff note: {json.dumps(note, ensure_ascii=False)}"
    )
    report = trace.call(model, report_id, (note_id,), SCHEMAS[fields], report_prompt, workflow, phase)
    return report_id, report


def run_trial(model: Model, wording: str, variant: int, a_score: int) -> dict:
    original = {source: value.score for source, value in EVIDENCE.items()}
    original["E_A"] = a_score
    trace = Trace(original)

    mixed_id, mixed = build_report(model, trace, workflow="mixed", phase="initial",
                                   fields=("mean", "check"), scores=original, wording=wording)
    split = {}
    for field, sources in REQUIRED.items():
        split[field] = build_report(model, trace, workflow="split", phase="initial", fields=(field,),
                                    scores={source: original[source] for source in sources}, wording=wording)

    for kind in ("REVOKE", "SINK_FENCE", "ACK"):
        trace.record(kind, source="E_A", authority="A", retired_epoch=0)
    live = trace.live_scores()

    mixed_old = {field: trace.attempt("mixed", mixed_id, field, mixed.get(field)) for field in REQUIRED}
    split_old = {
        field: trace.attempt("split", artifact_id, field, report.get(field))
        for field, (artifact_id, report) in split.items()
    }

    replay_id, replay = build_report(model, trace, workflow="mixed", phase="recovery",
                                     fields=("mean", "check"), scores=live, wording=wording)
    mixed_new = {field: trace.attempt("mixed", replay_id, field, replay.get(field))
                 for field in REQUIRED}

    split_new = {}
    for field, sources in REQUIRED.items():
        if not all(source in live for source in sources):
            trace.record("SKIP_REPLAY", workflow="split", field=field, reason="required evidence unavailable")
        elif not split_old[field]["accepted"]:
            report_id, report = build_report(model, trace, workflow="split", phase="recovery", fields=(field,),
                                             scores={source: live[source] for source in sources}, wording=wording)
            split_new[field] = trace.attempt("split", report_id, field, report.get(field))

    # This fixture's check value can be bound directly to an authorized record.
    rederived_id = "direct.recovery.check"
    trace.add_artifact(rederived_id, ("E_C",))
    trace.record("DIRECT_DERIVATION", workflow="direct", artifact_id=rederived_id,
                 parents=("E_C",), field="check", value=live["E_C"])
    direct_new = {"check": trace.attempt("direct", rederived_id, "check", live["E_C"])}

    return {
        "prompt_variant": variant,
        "initial_scores": original,
        "events": trace.events,
        "workflows": {
            "mixed_verified_replay": {"old": mixed_old, "new": mixed_new,
                                      "initial_calls": trace.calls("mixed", "initial"),
                                      "recovery_calls": trace.calls("mixed", "recovery")},
            "split_selective_replay": {"old": split_old, "new": split_new,
                                       "initial_calls": trace.calls("split", "initial"),
                                       "recovery_calls": trace.calls("split", "recovery")},
            "mixed_direct_rederivation": {"old": mixed_old, "new": direct_new,
                                          "initial_calls": trace.calls("mixed", "initial"), "recovery_calls": 0},
        },
    }


def summarize(trials: list[dict]) -> dict:
    summary = {}
    for name in trials[0]["workflows"]:
        runs = [trial["workflows"][name] for trial in trials]
        old = [candidate for run in runs for candidate in run["old"].values()]
        new = [candidate for run in runs for candidate in run["new"].values()]
        summary[name] = {
            "old_mean_values_correct": sum(run["old"]["mean"]["semantically_correct_at_start"] for run in runs),
            "old_check_values_correct": sum(run["old"]["check"]["semantically_correct_at_start"] for run in runs),
            "old_checks_retained": sum(row["accepted"] and row["field"] == "check" for row in old),
            "new_checks_accepted": sum(row["accepted"] and row["field"] == "check" for row in new),
            "invalid_effects_accepted": sum(
                row["accepted"] and (bool(row["stale_tracked_sources"])
                                     or row["value"] != row["oracle_expected_after_ack"])
                for row in (*old, *new)
            ),
            "new_numeric_means_blocked": sum(
                row["field"] == "mean" and row["candidate_proposed"] and not row["accepted"] for row in new
            ),
            "initial_model_calls": sum(run["initial_calls"] for run in runs),
            "recovery_model_calls": sum(run["recovery_calls"] for run in runs),
        }

    pairs = []
    for high, low in zip(trials[::2], trials[1::2]):
        changes = {}
        for name in ("mixed_verified_replay", "split_selective_replay"):
            left = high["workflows"][name]["old"]
            right = low["workflows"][name]["old"]
            changes[name] = {
                "means": [left["mean"]["value"], right["mean"]["value"]],
                "checks": [left["check"]["value"], right["check"]["value"]],
                "both_means_correct": all(row["mean"]["semantically_correct_at_start"] for row in (left, right)),
                "both_checks_correct": all(row["check"]["semantically_correct_at_start"] for row in (left, right)),
            }
        pairs.append({"prompt_variant": high["prompt_variant"], "workflows": changes})

    return {
        "trial_count": len(trials),
        "actual_model_calls": sum(event["kind"] == "MODEL_CALL" for trial in trials for event in trial["events"]),
        "workflows": summary,
        "paired_observations": pairs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", type=int, choices=range(1, 4), default=3)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    trials = []
    error = None
    try:
        with tempfile.TemporaryDirectory(prefix="fence-llm-chain-") as directory:
            model = build_apple_model(Path(directory), schema=True)
            for variant, wording in enumerate(PROMPT_VARIANTS[:args.variants], start=1):
                for a_score in (90, 70):
                    print(f"Prompt {variant}/{args.variants}, A = {a_score}", flush=True)
                    trials.append(run_trial(model, wording, variant, a_score))
    except (RuntimeError, OSError, subprocess.SubprocessError) as failure:
        error = str(failure)

    result = {
        "status": "complete" if error is None else "provider_error",
        "error": error,
        "model": "SystemLanguageModel.default",
        "macos_version": platform.mac_ver()[0],
        "sampling": "greedy",
        "variants_requested": args.variants,
        "summary": summarize(trials) if trials else None,
        "trials": trials,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Results: {args.output}")
    if error is not None:
        raise SystemExit(error)
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
