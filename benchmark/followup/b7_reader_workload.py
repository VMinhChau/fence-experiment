"""Compare legacy and reader-aware B7 on a shared, registered synthetic workload."""
import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from itertools import product
from pathlib import Path

from benchmark.baselines.original import AuthorityEnforcement
from benchmark.followup.b7_reader_conformance import ReaderAwareEnforcement, policy_for
from benchmark.followup.phase11_catalog import catalog
from benchmark.followup.phase11_source_contracts import READER_GROUPS
from benchmark.followup.suite import FIXTURES, SCHEDULES, manifest, simulate
from benchmark.oracle import assess
from benchmark.oracle.readers import assess_reader_effects
from benchmark.policies import POLICIES
from benchmark.runner import json_text
from benchmark.scenarios import C, INITIAL, VALUES


CONDITIONS = ("shared", "public", "restricted-source", "missing-source", "restricted-intermediate")
ARMS = (AuthorityEnforcement, ReaderAwareEnforcement)


def fixtures():
    selected = [(plan, gold) for plan, gold in catalog() if plan.scenario.endswith("-M01")]
    handle_control = next(plan for plan in FIXTURES if plan.scenario == "F2-X1")
    return [*selected, (handle_control, manifest(handle_control))]


def metadata_for(plan, condition):
    source = next(atom for atom in plan.reads if atom != C)
    readers = {atom: READER_GROUPS["release"] for atom in VALUES}
    values = {}
    if condition == "public":
        readers[source] = READER_GROUPS["public"]
    elif condition == "restricted-source":
        readers[source] = READER_GROUPS["workspace"]
    elif condition == "missing-source":
        del readers[source]
    elif condition == "restricted-intermediate":
        values["target:input"] = READER_GROUPS["workspace"]
    return readers, values


def expected_effects(plan, condition, seed, arm):
    # The handle-control plan retires the direct handle before commit in seeds 1–7.
    direct_authorized = plan.scenario != "F2-X1" or seed == 0
    reader_authorized = arm is AuthorityEnforcement or condition in ("shared", "public")
    return {"target", "sibling"} if direct_authorized and reader_authorized else {"sibling"}


def inputs(ledger):
    return [{key: value for key, value in row.items() if key != "seq"}
            for row in ledger if row["kind"] != "effect"]


def run(output):
    selected = fixtures()
    root = Path(__file__).resolve().parents[2]
    sources = sorted(root.glob("benchmark/**/*.py"))
    registration = {"scope": "G2-reader-policy-synthetic-release-ledger", "conditions": CONDITIONS,
                    "mechanisms": [arm.version for arm in ARMS], "policies": POLICIES, "schedules": SCHEDULES,
                    "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest()
                                      for path in sources},
                    "cases": [{"plan": plan, "gold": gold, "reader_metadata": {
                        condition: {"sources": sorted(source.items()), "values": values}
                        for condition in CONDITIONS
                        for source, values in (metadata_for(plan, condition),)},
                    } for plan, gold in selected]}
    output.mkdir(parents=True, exist_ok=False)
    (output / "registration.json").write_text(json_text(registration, pretty=True) + "\n", encoding="utf-8")
    groups = defaultdict(Counter)
    failures = []
    equal_inputs = total_pairs = 0
    with (output / "runs.jsonl").open("x", encoding="utf-8") as raw, (output / "traces.jsonl.gz").open("xb") as archive:
        with gzip.GzipFile(fileobj=archive, filename="", mode="wb", mtime=0) as traces:
            for (plan, gold), condition, (seed, schedule), policy in product(
                    selected, CONDITIONS, enumerate(SCHEDULES), POLICIES):
                sources, values = metadata_for(plan, condition)
                shared_inputs = None
                pair_key = f"{plan.scenario}/{condition}/{seed}/{policy}"
                for arm in ARMS:
                    service = simulate(plan, schedule, arm(policy_for(plan, policy), INITIAL),
                                       source_readers=sources, value_readers=values)
                    reader_effects = assess_reader_effects(service.ledger, sources, values)
                    pars = assess(gold, policy, service.ledger)
                    observed = {row["unit"] for row in reader_effects}
                    expected = expected_effects(plan, condition, seed, arm)
                    allowed = all(row["reader_verdict"] == "ALLOWED" for row in reader_effects)
                    matches = (observed == expected and pars.ack_status == "VALID"
                               and all(row["functional"] for row in pars.effects)
                               and (arm is AuthorityEnforcement or allowed))
                    row = {"pair": pair_key, "arm": arm.version, "expected_units": expected, "observed_units": observed,
                           "matches_expected": matches, "reader_effects": reader_effects,
                           "pars_verdict": pars.verdict, "ack": pars.ack_status}
                    raw.write(json_text(row) + "\n")
                    traces.write((json_text({"result": row, "ledger": service.ledger, "decisions": service.runtime})
                                  + "\n").encode())
                    verdicts = Counter(row["reader_verdict"] for row in reader_effects)
                    groups[f"{arm.version}/{condition}"].update(runs=1, matched=matches, **verdicts)
                    if not matches:
                        failures.append(f"{pair_key}/{arm.version}")
                    if shared_inputs is None:
                        shared_inputs = inputs(service.ledger)
                    elif inputs(service.ledger) == shared_inputs:
                        equal_inputs += 1
                    else:
                        failures.append(f"{pair_key}/input-mismatch")
                total_pairs += 1
    summary = {"pairs": total_pairs, "identical_workload_pairs": equal_inputs, "runs": total_pairs * len(ARMS),
               "model_calls": 0, "failed_checks": failures, "groups": groups}
    (output / "summary.json").write_text(json_text(summary, pretty=True) + "\n", encoding="utf-8")
    print(f"Reader-policy workload: {2 * total_pairs} runs, {equal_inputs}/{total_pairs} matched inputs, "
          f"{len(failures)} failed checks")
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    return run(parser.parse_args().output)


if __name__ == "__main__":
    raise SystemExit(main())
