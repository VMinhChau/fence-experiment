"""Measure B5 on the registered catalog and qualify the upstream planner's scope."""

import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from itertools import product
from pathlib import Path

from benchmark.baselines.original import DependencyRollback
from benchmark.followup.b5_source_comparison import UPSTREAM_COMMIT
from benchmark.followup.phase11_b5_carriers import PlannerCarrierRelease, expectation, load_planner, ROLES
from benchmark.followup.phase11_preflight import archived_metrics, comparison_metrics, matrix
from benchmark.followup.suite import simulate
from benchmark.oracle import assess
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from benchmark.scenarios import INITIAL
from benchmark.scheduler import execute


def observe(case, seed, schedule, policy, mechanism):
    plan = case["plan"]
    if schedule["runner"] == "serial":
        service = execute(plan, seed, mechanism)
    else:
        service = simulate(plan, schedule["events"], mechanism)
    verdict = assess(case["gold"], policy, service.ledger)
    metrics = {"ack": verdict.ack_status, "post_ack_violation": verdict.violation,
               "retained": len(verdict.retained), "regenerated": len(verdict.regenerated),
               "effects": len(verdict.effects), "replay_source_reads": service.replay_reads,
               "functional_errors": sum(not effect["functional"] for effect in verdict.effects)}
    return {"metrics": metrics, "ledger": service.ledger, "decisions": service.runtime, "oracle": verdict}


def observations(trace):
    return [{k: v for k, v in event.items() if k != "seq"} for event in trace["ledger"]
            if event["kind"] in {"read", "prepare", "attest", "scheduled", "channel_send", "channel_receive"}
            and event.get("purpose") != "target:replay" and event.get("artifact") != "target:new"]


def verify_projection(case, schedule, policy_id, role, adapter, local, projected):
    old, = (event for event in projected["decisions"] if event["kind"] == "decision"
            and event["artifact"] == "target:old")
    if adapter.repair:
        action = adapter.repair["action"]
    elif old["reason"] == "source_operation_revoked":
        action = "HANDLE_BLOCK"
    else:
        action = "UNCHANGED" if old["allowed"] else "UNPROJECTED"
    expected_action, expected_target = expectation(case["gold"], schedule["events"], policy_id, role)
    verdict = projected["oracle"]
    effects = {effect["unit"]: effect["artifact"] for effect in verdict.effects}
    recipe_unavailable = any(row["kind"] == "no_authorized_replay_recipe" for row in projected["decisions"])
    attempted = projected["metrics"]["replay_source_reads"] > 0 or recipe_unavailable
    matched_inputs = observations(local) == observations(projected)
    valid = (verdict.ack_status == "VALID" and effects.get("sibling") == "sibling:old"
             and all(e["functional"] and e["authorized"] is True for e in verdict.effects))
    planned_cleanup = adapter.repair is None or "m_retired" in adapter.repair["repair"]["delete_memory_ids"]
    return {"action": action, "expected_action": expected_action, "target": effects.get("target"),
            "expected_target": expected_target, "matches_shared_inputs": matched_inputs,
            "matches_legacy": comparison_metrics(projected["metrics"]) == comparison_metrics(local["metrics"]),
            "recipe_unavailable": recipe_unavailable,
            "expected_match": (valid and matched_inputs and planned_cleanup
                               and (action, effects.get("target")) == (expected_action, expected_target)
                               and attempted == (expected_action in ("REPLAY", "HANDLE_BLOCK")))}


def count(counter, row):
    counter.update(runs=1, effects=row["effects"], retained=row["retained"], regenerated=row["regenerated"],
                   invalid_acks=row["ack"] != "VALID", functional_errors=row["functional_errors"],
                   post_ack_violations=row["post_ack_violation"] is True)


def run(output, upstream, results):
    planner = load_planner(upstream)
    cases = matrix()["main_cases"]
    mechanism = DependencyRollback.mechanism_id
    archive = archived_metrics(results, mechanism)
    projected_cases = {case["plan"].scenario for case in cases if case["plan"].chain[:-1].count("memory") == 1}
    if len(cases) != 150 or len(projected_cases) != 102:
        raise ValueError("B5 applicability registration differs from the current catalog")
    output.mkdir(parents=True, exist_ok=False)
    registration = {"mode": "G2-B5-catalog-applicability", "upstream_commit": UPSTREAM_COMMIT,
                    "script_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "cases": cases,
                    "local_baseline_version": DependencyRollback.version, "fidelity": DependencyRollback.fidelity,
                    "projection_version": PlannerCarrierRelease.version, "projected_cases": projected_cases,
                    "scope_rule": "one explicit memory ancestor is required for the upstream planner projection",
                    "without_memory": "local adapter only, no upstream projection or synthetic memory node",
                    "primary_role": "claim", "sensitivity_role": "final_answer", "policies": POLICIES,
                    "replay": "registered recipes only", "model_calls": 0}
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    local_counts = defaultdict(Counter)
    projected_counts = defaultdict(Counter)
    archive_seen = set()
    failures = []
    with (output / "local-runs.jsonl").open("x", encoding="utf-8") as local_rows, \
            (output / "planner-runs.jsonl").open("x", encoding="utf-8") as projected_rows, \
            (output / "traces.jsonl.gz").open("xb") as raw, \
            gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as traces:
        for case in cases:
            plan = case["plan"]
            scope = "explicit_memory" if plan.scenario in projected_cases else "no_explicit_memory"
            for (seed, schedule), policy_id in product(case["schedules"].items(), POLICIES):
                policy = Policy(policy_id, frozenset({plan.root}) if plan.continued_use else frozenset())
                key = (plan.scenario, seed, policy_id)
                common = {"scenario_id": plan.scenario, "seed": seed, "policy": policy_id, "scope": scope}
                local = observe(case, seed, schedule, policy_id, DependencyRollback(policy, INITIAL))
                row = dict(common, mechanism=mechanism, version=DependencyRollback.version,
                           fidelity=DependencyRollback.fidelity, ack_contract=DependencyRollback.ack_kind,
                           **local["metrics"])
                row["archive_match"] = None
                if key in archive:
                    archive_seen.add(key)
                    row["archive_match"] = comparison_metrics(local["metrics"]) == archive[key]
                if row["archive_match"] is False or row["ack"] != "VALID" or row["functional_errors"]:
                    failures.append(dict(common, arm="local"))
                local_rows.write(json_text(row) + "\n")
                count(local_counts[scope], row)
                local_counts[scope].update(archive_matches=int(row["archive_match"] is True), new_keys=int(key not in archive))
                traces.write((json_text({"scope": scope, "local": row, "trace": local}) + "\n").encode())
                if scope == "no_explicit_memory":
                    continue

                for role in ROLES:
                    adapter = PlannerCarrierRelease(policy, role, planner)
                    projected = observe(case, seed, schedule, policy_id, adapter)
                    check = verify_projection(case, schedule, policy_id, role, adapter, local, projected)
                    row = dict(common, role=role, **projected["metrics"], **check)
                    projected_rows.write(json_text(row) + "\n")
                    traces.write((json_text({"planner": row, "trace": projected, "repair": adapter.repair}) + "\n").encode())
                    count(projected_counts[role], row)
                    projected_counts[role].update(matches=check["expected_match"], matches_legacy=check["matches_legacy"],
                                                  absent_replay_recipe=check["recipe_unavailable"])
                    if not check["expected_match"]:
                        failures.append(dict(common, arm=role))
    if archive_seen != archive.keys():
        raise ValueError("Unmatched B5 archive keys")
    summary = {"decision": "HOLD", "local_by_scope": local_counts, "projection_by_role": projected_counts,
               "failed_checks": failures, "model_calls": 0,
               "reason": "upstream projection has limited applicability and main comparison retains its fidelity gate"}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"B5 applicability: {sum(x['runs'] for x in local_counts.values())} local runs, "
          f"{sum(x['matches'] for x in projected_counts.values())}/{sum(x['runs'] for x in projected_counts.values())} "
          f"registered planner outcomes, {len(failures)} failed checks")
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("results"))
    args = parser.parse_args()
    return run(args.output, args.upstream, args.results)


if __name__ == "__main__":
    raise SystemExit(main())
