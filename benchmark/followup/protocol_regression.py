"""Compare the protocol inherited by V2 against the frozen Original F-suite."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from benchmark.followup.suite import FIXTURES, SCHEDULES, manifest, simulate
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL, instances
from benchmark.scheduler import execute
from experiments.semantic_revocation.protocol import PromptChannelFence

ARCHIVE = Path("results/followup/original_baselines_20261130_v1")


def rows(path):
    return (json.loads(line) for line in path.read_text().splitlines())


def run(output, archive):
    output.mkdir(parents=True, exist_ok=False)
    original = {(row["result"]["policy"], row["result"]["scenario_id"], row["result"]["seed"]): row["events"]
                for row in rows(archive / "extension_traces.jsonl") if row["result"]["mechanism"] == "fence"}
    for policy in POLICIES:
        for row in rows(archive / "raw" / f"original-v1-{policy.lower()}.jsonl"):
            if row["mechanism"] == "fence" and row["scenario_family"] != "CTX":
                original[policy, row["scenario_id"], row["scheduler_seed"]] = json.loads(
                    (archive / row["trace_path"]).read_text())["ledger"]
    selection = [(plan, seed, False) for plan, seed in instances("pilot") if plan.context == "none"]
    selection.extend((plan, seed, True) for plan in FIXTURES if plan.scenario[:2] in ("F1", "F2", "F3", "F4")
                     for seed in range(len(SCHEDULES)))
    summary = {"scope": "inherited_protocol", "prompt_channel_coverage": False, "runs": 0,
               "paired_ledger_matches": 0, "functional_errors": 0, "post_ack_violations": 0,
               "valid_acks": 0, "quarantine_events": 0, "restored_checkpoints": 0,
               "cache_hits": 0, "offline_returns": 0, "delayed_dispatches": 0, "work": {}}
    expected = {(policy, plan.scenario, seed) for policy in POLICIES for plan, seed, _ in selection}
    if len(selection) != 100 or original.keys() != expected:
        raise ValueError("Archive does not match the registered 100 main instances")
    root = Path(__file__).resolve().parents[2]
    inputs = [archive / "extension_traces.jsonl"]
    inputs.extend(archive / "raw" / f"original-v1-{policy.lower()}.jsonl" for policy in POLICIES)
    sources = [Path(__file__), root / "experiments/semantic_revocation/protocol.py"]
    sources.extend(root / name for name in ("benchmark/baselines/__init__.py", "benchmark/scheduler/__init__.py",
                                            "benchmark/followup/suite.py", "authority/fence.py"))
    registration = {"profile": PromptChannelFence.version, "coverage": "inherited_protocol",
                    "prompt_channels": False, "paired_instances": sorted(expected),
                    "archive": str(archive), "input_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in inputs},
                    "source_sha256": {str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sources}}
    (output / "manifest.json").write_text(json_text(registration, pretty=True) + "\n")
    with (output / "traces.jsonl").open("x") as raw:
        for policy in POLICIES:
            summary["work"][policy] = {"retained": 0, "regenerated": 0}
            for plan, seed, extension in selection:
                gate = PromptChannelFence(Policy(policy, frozenset({"A"}) if plan.continued_use else frozenset()), INITIAL)
                service = simulate(plan, SCHEDULES[seed], gate) if extension else execute(plan, seed, gate)
                ledger_key = policy, plan.scenario, seed
                equal = json.loads(json_text(service.ledger)) == original[ledger_key]
                verdict = assess(manifest(plan), policy, service.ledger)
                kinds = [item["kind"] for item in service.ledger]
                if gate.frontiers["main"].get(plan.root) != 1 or kinds.index("barrier") >= kinds.index("ack"):
                    raise ValueError(f"Frontier or ACK ordering mismatch in {ledger_key}")
                summary["runs"] += 1
                summary["paired_ledger_matches"] += equal
                summary["functional_errors"] += sum(not effect["functional"] for effect in verdict.effects)
                summary["post_ack_violations"] += verdict.violation is True
                summary["valid_acks"] += verdict.ack_status == "VALID"
                summary["quarantine_events"] += sum(e["kind"] == "quarantine" for e in service.runtime)
                for name, event in (("restored_checkpoints", "worker_restarted"), ("cache_hits", "cache_hit"),
                                    ("offline_returns", "worker_returned"), ("delayed_dispatches", "dequeue_dispatch")):
                    summary[name] += kinds.count(event)
                summary["work"][policy]["retained"] += len(verdict.retained)
                summary["work"][policy]["regenerated"] += len(verdict.regenerated)
                raw.write(json_text({
                    "policy": policy, "scenario": plan.scenario, "seed": seed, "adapter": gate.version,
                    "prompt_channel_coverage": False, "matches_original_ledger": equal,
                    "ledger": service.ledger, "mechanism_events": service.runtime, "oracle": verdict,
                    "frontiers": {branch: {root: frontier.get(root) for root in gate.roots}
                                  for branch, frontier in gate.frontiers.items()},
                    "parents": {name: item.parents for name, item in gate.artifacts.items()},
                    "fenced_writers": gate.writers_fenced, "quarantined": gate.quarantined,
                }) + "\n")
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    result = run(args.output, args.archive)
    print(json_text(result, pretty=True))
    return int(result["paired_ledger_matches"] != result["runs"] or result["functional_errors"]
               or result["post_ack_violations"] or result["valid_acks"] != result["runs"])


if __name__ == "__main__":
    raise SystemExit(main())
