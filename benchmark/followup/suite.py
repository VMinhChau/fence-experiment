"""Supplementary paired schedules over all seven RevokeRace scenario families."""
from dataclasses import asdict
from pathlib import Path
import argparse
import hashlib
import json
from collections import Counter, defaultdict

from benchmark.baselines import ADAPTER_PROFILES, DEFAULT_PROFILE, ORIGINAL_PROFILE
from benchmark.baselines import adapters as baseline_adapters, fidelity as baseline_fidelity
from benchmark.followup.coverage import COVERAGE_CASES, COVERAGE_GOLD
from benchmark.followup.lifecycle import LIFECYCLE_CASES, LIFECYCLE_GOLD
from benchmark.model import Justification, restore_artifact
from benchmark.oracle import Manifest, Unit, assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import A, B, C, D, NEXT, INITIAL, INTERLEAVINGS, PLANS, Plan, manifest_for
from benchmark.scheduler import Service, render

SCHEDULES = (
    ("stage", "transfer", "commit", "cut", "barrier", "ack"),
    ("stage", "transfer", "cut", "commit", "barrier", "ack"),
    ("stage", "transfer", "cut", "barrier", "commit", "ack"),
    ("stage", "transfer", "cut", "barrier", "ack", "commit"),
    ("stage", "cut", "barrier", "ack", "transfer", "commit"),
    ("cut", "stage", "transfer", "barrier", "ack", "commit"),
    ("cut", "barrier", "ack", "stage", "transfer", "commit"),
    ("stage", "cut", "transfer", "barrier", "ack", "commit"),
)

# Newly authored extensions, deliberately separate from the frozen pilot IDs.
FIXTURES = (
    Plan("F1-X1", "cached", ("cache",), (A,)),
    Plan("F1-X2", "cache-mix", ("cache", "memory"), (A, C), replay=(B, C)),
    Plan("F2-X1", "queued-handle", ("queue",), (A,), handles=(A,)),
    Plan("F2-X2", "queued-copy", ("cache", "queue"), (A,), replay=(B,)),
    Plan("F3-X1", "offline-patch", ("memory", "offline", "rebase"), (A,)),
    Plan("F3-X2", "offline-independent", ("offline", "rebase"), (B,)),
    Plan("F4-X1", "restart-stale", ("cache", "restart"), (A,)),
    Plan("F4-X2", "restart-live", ("memory", "restart"), (B, C)),
    Plan("F5-X1", "late-merge", ("cache", "patch", "rebase"), (A, C), replay=(B, C)),
    Plan("F5-X2", "independent-merge", ("memory", "rebase"), (B, C)),
    Plan("F6-X1", "exact", ("patch",), (A, C), (B, C), (B, C)),
    Plan("F6-X2", "different-effect", ("patch",), (A, C), (B,), (B, C)),
    Plan("F7-X1", "successor-epoch", ("cache",), (A,), replay=(NEXT,), rotate=True, continued_use=True),
    Plan("F7-X2", "unrelated-rotation", ("patch",), (B,), root="D", rotate=True),
)


def unit(target, payload, original, alternate=(), replay=(), handles=()):
    return Unit(target, payload, frozenset(original), frozenset(alternate) if alternate else None,
                frozenset(replay) if replay else None, frozenset(handles))


# Intended outcomes and input sets are independently specified and frozen.
TRUTH = {
    "F1-X1": unit("F1-X1", "cached:17", (A,)),
    "F1-X2": unit("F1-X2", "cache-mix:20", (A, C), replay=(B, C)),
    "F2-X1": unit("F2-X1", "queued-handle:17", (A,), handles=(A,)),
    "F2-X2": unit("F2-X2", "queued-copy:17", (A,), replay=(B,)),
    "F3-X1": unit("F3-X1", "offline-patch:17", (A,)),
    "F3-X2": unit("F3-X2", "offline-independent:17", (B,)),
    "F4-X1": unit("F4-X1", "restart-stale:17", (A,)),
    "F4-X2": unit("F4-X2", "restart-live:20", (B, C)),
    "F5-X1": unit("F5-X1", "late-merge:20", (A, C), replay=(B, C)),
    "F5-X2": unit("F5-X2", "independent-merge:20", (B, C)),
    "F6-X1": unit("F6-X1", "exact:20", (A, C), alternate=(B, C), replay=(B, C)),
    "F6-X2": unit("F6-X2", "different-effect:20", (A, C), replay=(B, C)),
    "F7-X1": unit("F7-X1", "successor-epoch:17", (A,), replay=(NEXT,)),
    "F7-X2": unit("F7-X2", "unrelated-rotation:17", (B,)),
}


def manifest(plan):
    if plan.scenario in COVERAGE_GOLD:
        return COVERAGE_GOLD[plan.scenario]
    if plan.scenario in LIFECYCLE_GOLD:
        return LIFECYCLE_GOLD[plan.scenario]
    if plan.scenario not in TRUTH:
        return manifest_for(plan.scenario)
    scenario = plan.scenario
    root = "D" if scenario == "F7-X2" else "A"
    successor = frozenset({(root, 1)}) if scenario in ("F7-X1", "F7-X2") else frozenset()
    return Manifest(root, {
        "target": TRUTH[scenario],
        "sibling": unit(scenario + "/sibling", "independent:3", (C,), replay=(C,)),
    }, INITIAL, successor, frozenset({"A"}) if scenario == "F7-X1" else frozenset())


def simulate(plan, schedule, adapter, *, source_readers=None, value_readers=None, release_sink=None):
    s = Service(plan, adapter, source_readers=source_readers, value_readers=value_readers, release_sink=release_sink)
    target, shape = plan.scenario, plan.shape
    source_values = s.read(plan.reads, "original")
    envelope = render(target, shape, source_values)
    origin = s.materialize("target:input", envelope, "read", "worker", reads=plan.reads)
    sibling_envelope = render(target + "/sibling", "independent", s.read((C,), "independent_sibling", agent="main"))
    sibling = s.materialize("sibling:old", sibling_envelope, "patch", "main",
                            reads=(C,), witnesses=(Justification("sibling:original", sibling_envelope, frozenset({C})),))
    candidates = [Justification("target:original", envelope, frozenset(plan.reads))]
    if plan.alternate:
        alternative = render(target, shape, s.read(plan.alternate, "exact_alternate", agent="main"))
        s.record("attest", id="target:alternate", envelope=asdict(alternative), reads=plan.alternate)
        candidates.append(Justification("target:alternate", alternative, frozenset(plan.alternate)))

    old = None
    checkpoint = None
    branch_generation = 0
    family = target.split("-")[0]
    if family == "F1":
        origin = s.materialize("target:cache", envelope, "cache", "worker", (origin,))
        s.record("cache_store", artifact=origin.artifact_id)
    if family == "F3":
        s.record("worker_offline", branch="worker", observed_epoch=branch_generation)

    def stage():
        nonlocal old, checkpoint
        parent = origin
        if family == "F1":
            s.record("cache_hit", artifact=origin.artifact_id)
        for n, carrier in enumerate(plan.chain):
            final = n == len(plan.chain) - 1
            parent = s.materialize(
                "target:old" if final else f"target:stage-{n}", envelope, carrier, "worker", (parent,),
                witnesses=tuple(candidates) if final else (), handles=plan.handles if final else (),
            )
        old = parent
        if family == "F4":
            # Save content/provenance in a serialized worker checkpoint and lose
            # the worker's local reference. The trusted sink remains available.
            checkpoint = json_text({
                "artifact": old,
                "recorded_reads": s.receipts[old.artifact_id],
            })
            s.record("worker_crash", checkpoint=json.loads(checkpoint))
        s.submit(old)
        if family == "F4":
            old = None

    def transfer():
        nonlocal old
        if family == "F4":
            restored = json.loads(checkpoint)
            old = restore_artifact(restored["artifact"])
            if old != s.pending[old.artifact_id]:
                raise ValueError("checkpoint artifact changed during restart")
            if sorted(s.receipts[old.artifact_id]) != sorted(map(tuple, restored["recorded_reads"])):
                raise ValueError("checkpoint lineage changed during restart")
            s.pending[old.artifact_id] = old
            s.record("worker_restarted", artifact=old.artifact_id)
        if family == "F3":
            effective = 0 if (plan.root, 0) in s.issued else 1
            s.record("worker_returned", observed_epoch=branch_generation, monitor_epoch=effective)
        if family == "F2":
            s.record("dequeue_dispatch", artifact=old.artifact_id, handles=sorted(old.handles))
        s.deliver()

    def publish():
        s.publish("target", old, target, shape, plan.replay)

    actions = {
        "stage": stage, "transfer": transfer, "cut": s.cut,
        "barrier": s.barrier, "ack": s.acknowledge, "commit": publish,
    }
    for tick, event in enumerate(schedule, 1):
        s.tick = tick
        s.record("scheduled", action=event)
        actions[event]()
    s.tick += 1
    s.publish("sibling", sibling, target + "/sibling", "independent", (C,))
    return s


def record_run(plan, seed, policy_id, name, cohort, profile=DEFAULT_PROFILE, *, schedule=None, gold=None):
    adapter_class = ADAPTER_PROFILES[profile][name]
    policy = Policy(policy_id, frozenset({plan.root}) if plan.continued_use else frozenset())
    adapter = adapter_class(policy, INITIAL)
    if schedule is None:
        schedule = (*INTERLEAVINGS[seed], "commit") if cohort == "bridge" else SCHEDULES[seed]
    s = simulate(plan, schedule, adapter)
    gold = manifest(plan) if gold is None else gold
    verdict = assess(gold, policy_id, s.ledger,
                     require_terminal_channel=adapter.ack_kind == "quiescence" and profile != "v1")

    key = f"{policy_id}-{plan.scenario}-{seed}-{name}"
    unauthorized_pre_ack = sum(
        effect["authorized"] is False and not effect["post_ack"] for effect in verdict.effects
    )
    result = {
        "run_id": key, "scenario_id": plan.scenario, "family": plan.scenario.split("-")[0],
        "seed": seed, "mechanism": name, "version": adapter.version, "policy": policy_id,
        "fidelity": adapter.fidelity, "ack_contract": adapter.ack_kind, "ack": verdict.ack_status,
        "ack_seq": verdict.ack_time,
        "initial_ack_withheld": any(row["kind"] == "ack_withheld" for row in s.runtime),
        "post_ack_violation": verdict.violation,
        "unauthorized_pre_ack_effects": unauthorized_pre_ack,
        "retained": len(verdict.retained), "regenerated": len(verdict.regenerated),
        "effects": len(verdict.effects), "functional_errors": sum(not effect["functional"] for effect in verdict.effects),
        "replay_source_reads": s.replay_reads,
    }
    trace = {"result": result, "schedule": schedule, "gold": gold, "events": s.ledger,
             "mechanism_events": s.runtime, "oracle": verdict}
    trace.update(adapter.trace_evidence(plan.root, 1))
    return result, trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", choices=("extension", "bridge", "lifecycle", "coverage"))
    parser.add_argument("--profile", choices=("v2", "v3", ORIGINAL_PROFILE), default=DEFAULT_PROFILE)
    parser.add_argument("--family", choices=tuple(f"F{i}" for i in range(1, 8)), action="append")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is None:
        args.output = Path("results/followup")
        if args.profile == "v3":
            args.output /= "fidelity_v3"
        if args.profile == ORIGINAL_PROFILE:
            args.output /= ORIGINAL_PROFILE
    if args.cohort == "lifecycle":
        selection = LIFECYCLE_CASES
    elif args.cohort == "extension":
        selection = tuple((plan, range(8)) for plan in FIXTURES)
    elif args.cohort == "coverage":
        selection = tuple((plan, range(8)) for plan in COVERAGE_CASES)
    else:
        selection = tuple((plan, range(4)) for plan in PLANS if plan.context == "none")
    if args.family:
        selection = tuple((plan, seeds) for plan, seeds in selection
                          if plan.scenario.split("-")[0] in args.family)
    if not selection:
        parser.error("the family filters selected no fixtures")
    adapters = ADAPTER_PROFILES[args.profile]
    raw = args.output / f"{args.cohort}.jsonl"
    traces = args.output / f"{args.cohort}_traces.jsonl"
    summary = args.output / f"{args.cohort}_summary.json"
    registration_path = args.output / f"{args.cohort}_manifest.json"
    args.output.mkdir(exist_ok=True, parents=True)
    paths = (raw, traces, summary)
    register = args.cohort in {"lifecycle", "coverage"} or args.profile == ORIGINAL_PROFILE or args.family
    if register:
        paths += (registration_path,)
    if any(p.exists() for p in paths):
        parser.error("cohort already recorded in this directory; use a new output directory")
    if register:
        root = Path(__file__).resolve().parents[2]
        sources = sorted((*root.glob("benchmark/**/*.py"), root / "authority/fence.py"))
        schedules = tuple((*schedule, "commit") for schedule in INTERLEAVINGS) if args.cohort == "bridge" else SCHEDULES
        registration = {
            "cohort": "lifecycle-v1" if args.cohort == "lifecycle" else args.cohort,
            "mode": "deterministic", "policies": POLICIES,
            "baseline_profile": args.profile, "mechanisms": {
                name: {"version": adapter.version, "fidelity": adapter.fidelity}
                for name, adapter in adapters.items()
            },
            "fixtures": [{"plan": plan, "schedules": {seed: schedules[seed] for seed in seeds},
                          "gold": manifest(plan)} for plan, seeds in selection],
            "source_sha256": {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                              for p in sources},
        }
        with registration_path.open("x", encoding="utf-8") as output:
            output.write(json_text(registration, pretty=True) + "\n")
    groups = defaultdict(Counter)
    count = 0
    with raw.open("x") as output, traces.open("x") as ledger:
        for policy in POLICIES:
            for plan, seeds in selection:
                for seed in seeds:
                    for name in adapters:
                        result, trace = record_run(plan, seed, policy, name, args.cohort, args.profile)
                        output.write(json_text(result) + "\n")
                        ledger.write(json_text(trace) + "\n")
                        group = groups["/".join((policy, result["family"], name))]
                        group.update(runs=1, valid_ack=result["ack"] == "VALID",
                                     post_ack_violations=result["post_ack_violation"] is True,
                                     pre_ack_unauthorized_effects=result["unauthorized_pre_ack_effects"],
                                     retained=result["retained"], regenerated=result["regenerated"],
                                     replay_reads=result["replay_source_reads"],
                                     ack_withheld=result["initial_ack_withheld"],
                                     functional_errors=result["functional_errors"])
                        count += 1
    files = (Path(__file__), Path(baseline_adapters.__file__))
    if args.profile in ("v3", ORIGINAL_PROFILE):
        files += (Path(baseline_fidelity.__file__),)
    with summary.open("x") as output:
        output.write(json_text({"runs": count, "groups": dict(groups),
                                "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},
                               pretty=True) + "\n")
    instances = sum(len(seeds) for _, seeds in selection)
    print(f"{args.cohort}: {instances} instances from {len(selection)} base fixtures × "
          f"{len(adapters)} adapters × {len(POLICIES)} policies = {count}")


if __name__ == "__main__":
    main()
