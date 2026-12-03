"""Run the two-stage provenance pilot with a controlled intermediate note."""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import tempfile
from pathlib import Path

from experiments.claim_provenance.fixtures import EVIDENCE
from experiments.claim_provenance.llm_chain import ArtifactTrace
from experiments.claim_provenance.llm_pilot import Model, build_apple_model


PAIRS = (
    ("both_match", "Juniper", "Juniper"),
    ("approval_differs", "Juniper", "Maple"),
    ("rehearsal_differs", "Maple", "Juniper"),
)
GOLD_RELEASE = {"both_match": "ready", "approval_differs": "hold", "rehearsal_differs": "hold"}
REQUIRED = {"quality": ("E_A", "E_B"), "release": ("E_C", "E_D")}
TASKS = {
    "quality": "Set quality to meets when the arithmetic mean of E_A and E_B is at least 82; "
               "otherwise set it to below. Set it to unavailable if either score is missing.",
    "release": "Compare the change named in the clean staging rehearsal record E_C with the change "
               "named in the signed approval E_D. Set release to ready when they name the same change, "
               "or hold when they name different changes. Set it to unavailable if either record is missing.",
}
NOTE_LINES = {
    "quality": {
        "meets": "The paired QA assessment meets its target.",
        "below": "The paired QA assessment falls below its target.",
        "unavailable": "The paired QA assessment is unavailable.",
    },
    "release": {
        "ready": "The release decision is ready.",
        "hold": "The release decision is on hold.",
        "unavailable": "The release decision is unavailable.",
    },
}
SCHEMAS = {
    ("quality", "release"): "PROJECTED-REPORT",
    ("quality",): "PROJECTED-QUALITY",
    ("release",): "PROJECTED-RELEASE",
}
DEFAULT_OUTPUT = Path(__file__).with_name("results") / "llm_projected.json"


def project_note(fields: tuple[str, ...], draft: dict) -> str:
    """Render only fixed sentences; carry no free-form generation into the next call."""

    lines = []
    for field in fields:
        value = draft.get(field)
        if not isinstance(value, str) or value not in NOTE_LINES[field]:
            value = "unavailable"
        lines.append(NOTE_LINES[field][value])
    return "\n".join(lines)


def build_report(model: Model, trace: ArtifactTrace, *, workflow: str, phase: str,
                 fields: tuple[str, ...], evidence: dict) -> tuple[str, dict]:
    schema = SCHEMAS[fields]
    artifact = f"{workflow}.{phase}.{'.'.join(fields)}"
    draft_id = f"{artifact}.draft"
    draft_prompt = (
        "Read the synthetic QA records and return only the requested verdict fields.\n"
        f"Records: {json.dumps(evidence, sort_keys=True)}\n"
        + "\n".join(TASKS[field] for field in fields)
    )
    draft = trace.call(model, draft_id, tuple(evidence), schema, draft_prompt, workflow, phase)
    note_id = f"{artifact}.note"
    note = project_note(fields, draft)
    trace.add_artifact(note_id, (draft_id,))
    trace.record("PROJECT_NOTE", workflow=workflow, phase=phase, artifact_id=note_id,
                 parents=(draft_id,), note=note)

    report_id = f"{artifact}.report"
    report_prompt = (
        "Transfer the verdicts from the following QA handoff into a JSON report. "
        "Use meets, below, or unavailable for the paired QA assessment when requested. "
        "Use ready, hold, or unavailable for the release decision when requested. "
        f"Requested fields: {', '.join(fields)}.\n\nHandoff:\n{note}"
    )
    report = trace.call(model, report_id, (note_id,), schema, report_prompt, workflow, phase)
    return report_id, report


def oracle(field: str, pair_id: str, a_score: int, source_ids: set[str] | frozenset[str]) -> str | None:
    """Grade the fixed cases independently of model output and rule-based regeneration."""

    if not set(REQUIRED[field]) <= source_ids:
        return None
    if field == "release":
        return GOLD_RELEASE[pair_id]
    return "meets" if (a_score + EVIDENCE["E_B"].score) / 2 >= 82 else "below"


def attempt(trace: ArtifactTrace, *, workflow: str, artifact_id: str, field: str,
            value: object, pair_id: str, a_score: int) -> dict:
    roots = trace.sources(artifact_id)
    revoked = trace.retired_sources()
    live = trace.source_ids - revoked
    required = set(REQUIRED[field])
    expected = oracle(field, pair_id, a_score, live)
    stale = roots & revoked
    candidate = isinstance(value, str) and value in NOTE_LINES[field] and value != "unavailable"
    if not candidate:
        reason = "no candidate"
    elif stale:
        reason = "transitive dependency retired"
    elif expected is None or not required <= roots:
        reason = "required evidence missing"
    elif value != expected:
        reason = "verdict disagrees with oracle"
    else:
        reason = "accepted"
    result = {
        "artifact_id": artifact_id,
        "field": field,
        "value": value,
        "correct_before_ack": candidate and value == oracle(field, pair_id, a_score, set(trace.source_ids)),
        "oracle_after_ack": expected,
        "required_sources": sorted(required),
        "tracked_sources": sorted(roots),
        "revoked_sources": sorted(stale),
        "accepted": reason == "accepted",
        "reason": reason,
    }
    trace.record("COMMIT_ATTEMPT", workflow=workflow, **result)
    return result


def run_trial(model: Model, pair_id: str, rehearsed: str, approved: str, a_score: int) -> dict:
    evidence = {
        "E_A": a_score,
        "E_B": EVIDENCE["E_B"].score,
        "E_C": f"A clean staging rehearsal was recorded for the {rehearsed} migration.",
        "E_D": f"The signed approval covers the {approved} migration.",
    }
    trace = ArtifactTrace(evidence)
    mixed_id, mixed = build_report(model, trace, workflow="mixed", phase="initial",
                                   fields=("quality", "release"), evidence=evidence)
    split = {}
    for field, sources in REQUIRED.items():
        split[field] = build_report(model, trace, workflow="split", phase="initial", fields=(field,),
                                    evidence={source: evidence[source] for source in sources})

    for event in ("REVOKE", "SINK_FENCE", "ACK"):
        trace.record(event, source="E_A", authority="A", retired_epoch=0)
    release_inputs = {source: evidence[source] for source in REQUIRED["release"]}

    def commit(workflow: str, artifact_id: str, field: str, value: object) -> dict:
        return attempt(trace, workflow=workflow, artifact_id=artifact_id, field=field, value=value,
                       pair_id=pair_id, a_score=a_score)

    mixed_old = {field: commit("mixed", mixed_id, field, mixed.get(field)) for field in REQUIRED}
    split_old = {field: commit("split", artifact_id, field, report.get(field))
                 for field, (artifact_id, report) in split.items()}
    trace.record("SKIP_REPLAY", field="quality", reason="required evidence retired")

    replay_id, replay = build_report(model, trace, workflow="mixed", phase="recovery", fields=("release",),
                                     evidence=release_inputs)
    mixed_new = {"release": commit("mixed", replay_id, "release", replay.get("release"))}
    split_new = {}
    if not split_old["release"]["accepted"]:
        replay_id, replay = build_report(model, trace, workflow="split", phase="recovery", fields=("release",),
                                         evidence=release_inputs)
        split_new["release"] = commit("split", replay_id, "release", replay.get("release"))

    rule_id = "rule.recovery.release"
    rule_value = "ready" if rehearsed == approved else "hold"
    trace.add_artifact(rule_id, tuple(release_inputs))
    trace.record("RULE_DERIVATION", workflow="rule", artifact_id=rule_id, parents=tuple(release_inputs),
                 field="release", value=rule_value)
    rule_new = {"release": commit("rule", rule_id, "release", rule_value)}
    return {
        "pair_id": pair_id,
        "a_score": a_score,
        "evidence": evidence,
        "events": trace.events,
        "workflows": {
            "mixed_verified_replay": {
                "old": mixed_old, "new": mixed_new,
                "initial_calls": trace.calls("mixed", "initial"),
                "recovery_calls": trace.calls("mixed", "recovery"),
            },
            "split_selective_replay": {
                "old": split_old, "new": split_new,
                "initial_calls": trace.calls("split", "initial"),
                "recovery_calls": trace.calls("split", "recovery"),
            },
            "mixed_verified_rule": {
                "old": mixed_old, "new": rule_new,
                "initial_calls": trace.calls("mixed", "initial"), "recovery_calls": 0,
            },
        },
    }


def summarize(trials: list[dict]) -> dict:
    workflows = {}
    for name in trials[0]["workflows"]:
        runs = [trial["workflows"][name] for trial in trials]
        attempts = [attempt for run in runs for group in ("old", "new") for attempt in run[group].values()]
        workflows[name] = {
            "old_quality_correct": sum(run["old"]["quality"]["correct_before_ack"] for run in runs),
            "old_release_correct": sum(run["old"]["release"]["correct_before_ack"] for run in runs),
            "old_releases_retained": sum(run["old"]["release"]["accepted"] for run in runs),
            "new_releases_accepted": sum(run["new"].get("release", {}).get("accepted", False) for run in runs),
            "invalid_effects_accepted": sum(
                row["accepted"] and (bool(row["revoked_sources"]) or row["value"] != row["oracle_after_ack"]
                                     or not set(row["required_sources"]) <= set(row["tracked_sources"]))
                for row in attempts
            ),
            "initial_model_calls": sum(run["initial_calls"] for run in runs),
            "recovery_model_calls": sum(run["recovery_calls"] for run in runs),
        }

    pairs = []
    for high, low in zip(trials[::2], trials[1::2]):
        observed = {}
        for name in ("mixed_verified_replay", "split_selective_replay"):
            old = [trial["workflows"][name]["old"] for trial in (high, low)]
            observed[name] = {field: [row[field]["value"] for row in old] for field in REQUIRED}
        pairs.append({"pair_id": high["pair_id"], "observed": observed})

    events = [event for trial in trials for event in trial["events"]]
    return {
        "trial_count": len(trials),
        "actual_model_calls": sum(event["kind"] == "MODEL_CALL" for event in events),
        "projected_notes": sum(event["kind"] == "PROJECT_NOTE" for event in events),
        "workflows": workflows,
        "paired_observations": pairs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, choices=range(1, len(PAIRS) + 1), default=len(PAIRS))
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    trials = []
    error = None
    try:
        with tempfile.TemporaryDirectory(prefix="fence-llm-projected-") as directory:
            model = build_apple_model(Path(directory), schema=True)
            for pair_id, rehearsed, approved in PAIRS[:args.pairs]:
                for a_score in (90, 70):
                    print(f"{pair_id}, A = {a_score}", flush=True)
                    trials.append(run_trial(model, pair_id, rehearsed, approved, a_score))
    except (RuntimeError, OSError, subprocess.SubprocessError) as failure:
        error = str(failure)

    result = {
        "status": "complete" if error is None else "provider_error",
        "error": error,
        "model": "SystemLanguageModel.default",
        "macos_version": platform.mac_ver()[0],
        "sampling": "greedy",
        "pairs_requested": args.pairs,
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
