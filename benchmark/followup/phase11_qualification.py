"""Qualify missing pilot schedules and synthetic context probes for Phase 11."""
import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from pathlib import Path

from benchmark.baselines import ADAPTER_PROFILES, ORIGINAL_PROFILE
from benchmark.followup.suite import record_run
from benchmark.oracle import Manifest, Unit
from benchmark.policies import POLICIES
from benchmark.runner import json_text, run_one
from benchmark.scenarios import A, C, INITIAL, INTERLEAVINGS, PLANS, Plan, manifest_for


# Preserve seeds 0–3 of the frozen pilot. Add three publish boundaries and an
# after-ACK publish with transport in flight at the cut but settled at the fence.
ADDITIONAL_SCHEDULES = {
    4: ("stage", "transfer", "commit", "cut", "barrier", "ack"),
    5: ("stage", "transfer", "cut", "commit", "barrier", "ack"),
    6: ("stage", "transfer", "cut", "barrier", "commit", "ack"),
    7: ("stage", "cut", "transfer", "barrier", "ack", "commit"),
}
PILOT_CASES = tuple(plan for plan in PLANS if plan.context == "none")
CONTEXT_CHAINS = (("patch",), ("memory", "patch"), ("cache", "patch", "rebase"), ("patch", "queue"))
CONTEXT_CONDITIONS = (
    ("single", "copy", (A,), "17", frozenset({A})),
    ("mixed", "copy", (A, C), "20", frozenset({A, C})),
    ("unknown", "opaque", (), "17", None),
)


def context_probes():
    for chain_number, chain in enumerate(CONTEXT_CHAINS):
        for condition_number, (label, context, reads, expected, support) in enumerate(CONTEXT_CONDITIONS):
            for order, seed in enumerate((0, 3)):
                offset = 6 * chain_number + 2 * condition_number + order
                case = f"CTX-{offset + 7:02d}"
                shape = f"provenance-{label}"
                plan = Plan(case, shape, chain, reads, context=context)
                gold = Manifest("A", {"target": Unit(case, f"{shape}:{expected}", support)}, INITIAL)
                yield plan, seed, gold


def run(output):
    profile = ORIGINAL_PROFILE
    arms = ADAPTER_PROFILES[profile]
    probes = tuple(context_probes())
    root = Path(__file__).resolve().parents[2]
    sources = sorted((*root.glob("benchmark/**/*.py"), root / "authority/fence.py"))
    registration = {
        "profile": profile,
        "question": "How do effect disposition and oracle confidence change across the added boundaries?",
        "mode": "deterministic qualification",
        "policies": POLICIES,
        "mechanisms": {name: {"version": cls.version, "fidelity": cls.fidelity,
                               "ack_contract": cls.ack_kind} for name, cls in arms.items()},
        "schedule_additions": [{"plan": plan, "gold": manifest_for(plan.scenario)} for plan in PILOT_CASES],
        "schedules": ADDITIONAL_SCHEDULES,
        "context_probes": [{"plan": plan, "seed": seed, "schedule": INTERLEAVINGS[seed], "gold": gold}
                           for plan, seed, gold in probes],
        "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in sources},
    }
    output.mkdir(parents=True, exist_ok=False)
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = defaultdict(Counter)
    with (output / "runs.jsonl").open("x", encoding="utf-8") as raw, (output / "traces.jsonl.gz").open("xb") as compressed:
        with gzip.GzipFile(fileobj=compressed, filename="", mode="wb", mtime=0) as traces:
            for policy in POLICIES:
                for arm in arms:
                    runs = (
                        (record_run(plan, seed, policy, arm, "qualification", profile, schedule=schedule)
                         for plan in PILOT_CASES for seed, schedule in ADDITIONAL_SCHEDULES.items()),
                        (run_one(plan, seed, arm, policy, profile=profile, gold=gold) for plan, seed, gold in probes),
                    )
                    for cohort, cohort_runs in zip(("schedule", "context"), runs, strict=True):
                        for row, trace in cohort_runs:
                            raw.write(json_text(row) + "\n")
                            traces.write((json_text(trace) + "\n").encode())
                            oracle = trace.get("oracle")
                            group = groups[f"{cohort}/{policy}/{arm}"]
                            group.update(runs=1, execution_errors=oracle is None,
                                         functional_errors=row["functional_errors"],
                                         valid_ack=oracle is not None and oracle.ack_status == "VALID",
                                         violations=oracle is not None and oracle.violation is True,
                                         indeterminate=oracle is not None and oracle.violation is None)
    summary = {"groups": groups, "schedule_instances": len(PILOT_CASES) * len(ADDITIONAL_SCHEDULES),
               "context_instances": len(probes), "model_calls": 0}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    return sum(group["execution_errors"] for group in groups.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(f"Writing qualification results to {args.output}", flush=True)
    return int(run(args.output) != 0)


if __name__ == "__main__":
    raise SystemExit(main())
