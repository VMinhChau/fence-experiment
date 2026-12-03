"""Reconstruct recorded support in an archived live release cohort offline."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

from benchmark.oracle import assess
from benchmark.runner import json_text
from benchmark.scenarios import manifest_for


def atoms(values):
    return frozenset(map(tuple, values))


def joins(sets):
    return frozenset().union(*sets)


def rate(values):
    scored = [value for value in values if value is not None]
    return {"violations": sum(scored), "applicable": len(scored),
            "rate": sum(scored) / len(scored) if scored else None}


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def write_json(path, value):
    path.write_text(json_text(value, pretty=True) + "\n")


def write_jsonl(path, values):
    path.write_text("".join(json_text(value) + "\n" for value in values))


def reconstruct(trace, manifest, policy, ack):
    """Compute the union from checked direct receipts and earlier parent events."""
    purposes = {"target:input": "original", "sibling:old": "independent_sibling",
                "target:new": "target:replay", "sibling:new": "sibling:replay"}
    active = set(manifest.initial)
    source_reads = defaultdict(set)
    prepared = {}
    effects = []
    for entry in trace["ledger"]:
        kind = entry["kind"]
        if kind == "cut":
            active = {a for a in active if a[0] != entry["root"] or a[1] >= entry["epoch"]}
        elif kind == "grant" and tuple(entry["atom"]) in manifest.replacement:
            active.add(tuple(entry["atom"]))
        elif kind == "read" and entry["granted"] and tuple(entry["atom"]) in active:
            source_reads[entry["purpose"]].add(tuple(entry["atom"]))
        elif kind == "prepare":
            name = entry["artifact"]
            direct = atoms(entry["observed_reads"])
            parents = [prepared.get(parent, (None, None))[1] for parent in entry["parents"]]
            support = None
            if (entry["provenance_complete"] and None not in parents
                    and direct == source_reads[purposes.get(name)]):
                candidate = direct | joins(parents)
                if candidate == atoms(entry["reads"]):
                    support = candidate
            prepared[name] = entry, support
        elif kind == "effect" and ack is not None and entry["seq"] > ack:
            receipt, support = prepared.get(entry["artifact"], (None, None))
            handles = atoms(receipt["handles"]) if receipt else frozenset()
            if receipt is None or entry["envelope"] != receipt["envelope"]:
                support = None
            stale = None if support is None else sorted(a for a in support if a not in active)
            policy_stale = None if stale is None else sorted(
                a for a in stale if policy == "P1" or a[0] not in manifest.continued_use)
            effects.append({"artifact": entry["artifact"], "sequence": entry["seq"],
                            "recorded_support": support, "retired_support": stale,
                            "policy_retired_support": policy_stale, "retired_handles": handles - active,
                            "selected_witness": entry["witness"]})
    return effects


def audit(archive, output):
    raw = archive / "raw/live-p1.jsonl"
    original = read_jsonl(raw)
    results = []
    groups = defaultdict(list)
    for run in original:
        trace = json.loads((archive / run["trace_path"]).read_text())
        manifest = manifest_for(run["scenario_id"])
        arm = run["mechanism"]
        policy = run["policy_id"]
        if trace["run_id"] != run["run_id"] or json.loads(json_text(manifest)) != trace["gold"]:
            raise ValueError("Trace and registered manifest disagree")
        grade = assess(manifest, policy, trace["ledger"], require_terminal_channel=arm == "paper2")
        if grade.ack_time != run["acknowledgment_time"] or grade.violation != run["observed_input_policy_violation"]:
            raise ValueError("Archived scope and independent observed-input grade disagree")
        effects = reconstruct(trace, manifest, policy, grade.ack_time)
        complete = grade.ack_status == "VALID" and all(e["retired_support"] is not None for e in effects)
        row = {"run_id": run["run_id"], "mechanism": arm, "policy": policy,
               "ack_valid": grade.ack_status == "VALID", "post_ack_effects": effects,
               "recorded_support_pav": any(e["retired_support"] for e in effects) if complete else None,
               "recorded_policy_pav": any(e["policy_retired_support"] or e["retired_handles"]
                                          for e in effects) if complete else None,
               "observed_input_pav": grade.violation,
               "semantic_pav": run["confirmed_semantic_pars_violation"],
               "work": run["valid_work_preserved"], "recoverable": run["recoverable_work"],
               "recovery_tokens": run["recovery_tokens"], "recovery_cost": run["recovery_cost"]}
        results.append(row)
        groups[policy, arm].append(row)
    if len({r["run_id"] for r in results}) != len(original):
        raise ValueError("Duplicate archived run ID")
    metrics = {}
    for (policy, arm), rows in sorted(groups.items()):
        metrics[f"{policy}/{arm}"] = {
            "runs": len(rows), "valid_acks": sum(r["ack_valid"] for r in rows),
            "post_ack_effects": sum(len(r["post_ack_effects"]) for r in rows),
            "work": sum(r["work"] for r in rows), "recoverable": sum(r["recoverable"] for r in rows),
            "recovery_tokens": sum(r["recovery_tokens"] for r in rows),
            "recovery_reads": sum(r["recovery_cost"]["source_reads"] for r in rows),
            **{key: rate([r[key] for r in rows]) for key in (
                "recorded_support_pav", "recorded_policy_pav", "observed_input_pav", "semantic_pav")},
        }
    output.mkdir(parents=True, exist_ok=False)
    write_jsonl(output / "runs.jsonl", results)
    write_json(output / "summary.json", {"raw_sha256": sha256(raw.read_bytes()).hexdigest(),
                                        "by_mechanism": metrics})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    audit(args.archive, args.output)


if __name__ == "__main__":
    main()
