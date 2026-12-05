"""Run the remaining synthetic F1–F7 fixtures with locally reproduced mechanisms."""
import argparse
from collections import Counter
from dataclasses import fields
import gzip
from hashlib import sha256
from pathlib import Path

from benchmark.baselines import ORIGINAL_PROFILE
from benchmark.followup.coverage import COVERAGE_CASES, D_NEXT
from benchmark.followup.lifecycle import expected
from benchmark.followup.suite import FIXTURES, SCHEDULES, record_run
from benchmark.policies import POLICIES
from benchmark.runner import json_text
from benchmark.scenarios import A, B, C, D, NEXT, PLANS, Plan


TARGET_COUNTS = dict(zip((f"F{i}" for i in range(1, 8)), (28, 26, 22, 20, 24, 18, 12), strict=True))
CONTROL_BASELINES = ("naive", "reset", "restart", "epoch")

# Explicit effect and proof contracts, independent of the release renderer.
# A mismatched alternate is offered to the runner but has no place in gold.
CONDITIONS = {
    "retired-only": (17, dict(reads=(A,))),
    "mixed-replay": (20, dict(reads=(A, C), replay=(B, C))),
    "continued": (20, dict(reads=(A, C), continued_use=True)),
    "independent": (20, dict(reads=(B, C))),
    "handle-replay": (20, dict(reads=(B, C), handles=(A,), replay=(B, C))),
    "live-handle": (20, dict(reads=(A, C), handles=(D,), replay=(B, C))),
    "old-handle": (20, dict(reads=(B, C), handles=(A,))),
    "exact-only": (20, dict(reads=(A, C), alternate=(B, C))),
    "mismatched": (20, dict(reads=(A, C), alternate=(B,), replay=(B, C))),
    "a-successor": (26, dict(reads=(A, D), replay=(NEXT, D), rotate=True)),
    "exact-live-handle": (20, dict(reads=(A, C), alternate=(B, C), replay=(B, C), handles=(B,))),
    "exact-three-input": (29, dict(reads=(A, C, D), alternate=(B, C, D), replay=(B, C, D))),
    "exact-continued": (20, dict(reads=(A, C), alternate=(B, C), continued_use=True)),
    "exact-single-input": (17, dict(reads=(A,), alternate=(B,))),
    "d-current-independent": (20, dict(reads=(A, C), root="D", rotate=True)),
    "d-successor": (26, dict(reads=(A, D), root="D", rotate=True, replay=(A, D_NEXT))),
    "d-continued": (26, dict(reads=(B, D), root="D", rotate=True, continued_use=True, replay=(B, D_NEXT))),
    "rotated-handle": (26, dict(reads=(B, D), handles=(D,), root="D", rotate=True, replay=(B, D_NEXT))),
}

STANDARD = ("retired-only", "mixed-replay", "continued", "independent",
            "handle-replay", "live-handle", "exact-only", "mismatched")

# Each carrier chain corresponds to a different materialization path. The
# crossing is declared before execution and does not depend on baseline output.
FAMILY_DESIGN = {
    "F1": tuple((chain, STANDARD) for chain in (("patch",), ("memory", "patch"), ("memory", "patch", "queue"))),
    "F2": tuple((chain, (*STANDARD, "old-handle", "a-successor", "exact-live-handle")) for chain in
                (("memory", "patch", "queue"), ("cache", "memory", "queue"))),
    "F3": tuple((chain, (*STANDARD, "old-handle")) for chain in
                (("offline", "patch", "rebase"), ("memory", "cache", "offline", "rebase"))),
    "F4": tuple((chain, STANDARD) for chain in (("patch", "restart"), ("memory", "cache", "patch", "restart"))),
    "F5": ((("memory", "patch", "rebase", "queue"), (*STANDARD, "old-handle")),
           (("memory", "cache", "patch", "rebase", "queue"), STANDARD)),
    "F6": ((("memory", "patch", "rebase"), ("exact-only", "exact-live-handle", "exact-three-input",
                                         "exact-continued", "exact-single-input", "mismatched")),
           (("cache", "memory", "patch", "rebase", "queue"), ("exact-only", "exact-live-handle",
                                                            "exact-three-input", "exact-continued", "mismatched"))),
    "F7": ((("memory", "cache", "patch", "queue"), ("d-current-independent", "d-successor", "d-continued",
                                                  "rotated-handle", "a-successor")),),
}
FAMILY_EVENTS = {
    "F1": {"cache_hit"}, "F2": {"dequeue_dispatch"}, "F3": {"worker_offline", "worker_returned"},
    "F4": {"worker_crash", "worker_restarted"}, "F5": {"prepare:rebase"}, "F6": {"attest"}, "F7": {"grant"},
}


def catalog():
    for family, paths in FAMILY_DESIGN.items():
        number = 0
        for chain, conditions in paths:
            for condition in conditions:
                number += 1
                case = f"{family}-M{number:02d}"
                value, inputs = CONDITIONS[condition]
                plan = Plan(case, condition, chain, **inputs)
                alternate = () if condition == "mismatched" else plan.alternate
                gold = expected(case, f"{condition}:{value}", plan.reads, plan.replay, alternate=alternate,
                                handles=plan.handles, root=plan.root,
                                replacement=((plan.root, 1),) if plan.rotate else (),
                                continued_use=(plan.root,) if plan.continued_use else ())
                yield plan, gold


def register(cases):
    existing = (*[plan for plan in PLANS if plan.context == "none"], *FIXTURES, *COVERAGE_CASES)
    plans = (*existing, *(plan for plan, _ in cases))
    counts = Counter(plan.scenario.split("-")[0] for plan in plans)
    if counts != TARGET_COUNTS or len({plan.scenario for plan in plans}) != len(plans):
        raise ValueError(f"Unexpected case inventory: {counts}")
    behavior_fields = [field.name for field in fields(Plan) if field.name not in ("scenario", "shape")]
    seen = {(plan.scenario.split("-")[0], *(getattr(plan, key) for key in behavior_fields)) for plan in existing}
    for plan, _ in cases:
        signature = (plan.scenario.split("-")[0], *(getattr(plan, key) for key in behavior_fields))
        if signature in seen:
            raise ValueError(f"Duplicate behavioral configuration: {plan.scenario}")
        seen.add(signature)
    root = Path(__file__).resolve().parents[2]
    sources = sorted((*root.glob("benchmark/**/*.py"), root / "authority/fence.py"))
    return {"scope": "synthetic-release-ledger", "stage": "fixture-validation", "profile": ORIGINAL_PROFILE,
            "policies": POLICIES, "mechanism": "fence", "family_totals": counts, "schedules": SCHEDULES,
            "fixtures": [{"runtime": plan, "gold": gold} for plan, gold in cases],
            "source_sha256": {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sources}}


def run(output, mechanism="fence"):
    cases = tuple(catalog())
    registration = register(cases)
    registration["mechanism"] = mechanism
    if mechanism != "fence":
        registration["stage"] = "matched-fence-ifc-comparison" if mechanism == "ifc" else "local-control-comparison"
    output.mkdir(parents=True, exist_ok=False)
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = {family: Counter() for family in TARGET_COUNTS}
    failed = []
    require_safety = mechanism not in CONTROL_BASELINES
    with (output / "runs.jsonl").open("x", encoding="utf-8") as raw, (output / "traces.jsonl.gz").open("xb") as archive:
        with gzip.GzipFile(fileobj=archive, filename="", mode="wb", mtime=0) as traces:
            for plan, gold in cases:
                for seed in range(len(SCHEDULES)):
                    for policy in POLICIES:
                        row, trace = record_run(plan, seed, policy, mechanism, "catalog", ORIGINAL_PROFILE, gold=gold)
                        raw.write(json_text(row) + "\n")
                        traces.write((json_text(trace) + "\n").encode())
                        oracle = trace["oracle"]
                        valid_effects = all(e["authorized"] is True and e["functional"] for e in oracle.effects)
                        events = trace["events"]
                        event_types = {event["kind"] for event in events}
                        event_types.update(f"prepare:{event['carrier']}" for event in events if event["kind"] == "prepare")
                        observed_family = FAMILY_EVENTS[row["family"]] <= event_types
                        schedule = tuple(event["action"] for event in events if event["kind"] == "scheduled")
                        effects_by_unit = Counter(effect["unit"] for effect in oracle.effects)
                        positive_control = effects_by_unit["sibling"] == 1 and (seed != 0 or effects_by_unit["target"] == 1)
                        if (row["ack"] != "VALID" or row["functional_errors"] or schedule != SCHEDULES[seed]
                                or not observed_family or (require_safety and not (valid_effects and positive_control))):
                            failed.append(row["run_id"])
                        groups[row["family"]].update(runs=1, valid_ack=row["ack"] == "VALID", effects=row["effects"],
                                                    valid_effect_runs=valid_effects, positive_controls=positive_control,
                                                    observed_family=observed_family, retained=row["retained"],
                                                    regenerated=row["regenerated"],
                                                    lost_eligible=len(oracle.unnecessary_invalidation))
                        if not require_safety:
                            groups[row["family"]].update(post_ack_violations=oracle.violation is True,
                                                        unauthorized_pre_ack_effects=row["unauthorized_pre_ack_effects"])
    summary = {"new_base_cases": len(cases), "new_scenario_schedules": len(cases) * len(SCHEDULES),
               "model_calls": 0, "groups": groups, "failed_checks": failed}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"Fixture validation: {len(cases)} cases, {sum(g['runs'] for g in groups.values())} runs, {len(failed)} failed checks")
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", choices=("fence", "ifc", *CONTROL_BASELINES), default="fence")
    args = parser.parse_args()
    return run(args.output, args.baseline)


if __name__ == "__main__":
    raise SystemExit(main())
