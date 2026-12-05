"""Measure when a protected Git candidate needs a fresh downstream test receipt."""

import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from experiments.semantic_revocation.git_patch_study import REQUESTS_ALIAS, git
from experiments.semantic_revocation.rebind_cost_study import (
    A, REPOSITORY_ARMS, REPOSITORY_TASKS, StudyRun, adapter_class, checkout_trial, elapsed_recovery,
)
from experiments.semantic_revocation.recorded import write_json, write_jsonl


BINDINGS = ("sha", "tree")
REGIMES = ("cached_exact", "acquire_different")
REPEATS = 2


@dataclass(frozen=True)
class TestSubject:
    commit: str
    tree: str
    parent: str
    test_fingerprint: str


@dataclass(frozen=True)
class TestReceipt:
    subject: TestSubject
    passed: bool

    def matches(self, target, binding):
        shared = (self.passed and self.subject.parent == target.parent
                  and self.subject.test_fingerprint == target.test_fingerprint)
        if binding == "sha":
            return shared and self.subject.commit == target.commit and self.subject.tree == target.tree
        if binding == "tree":
            return shared and self.subject.tree == target.tree
        raise ValueError(f"Unknown receipt binding: {binding}")


class DownstreamRun(StudyRun):
    def __init__(self, repo, task, arm, regime, output, evidence_oid, binding, runtime):
        super().__init__(repo, task, arm, regime, output, evidence_oid)
        self.binding = binding
        self.runtime = runtime
        self.original_receipt = None

    def test_subject(self, revision, expected):
        tree, parent = git(self.repo, "show", "-s", "--format=%T%n%P", revision).stdout.strip().splitlines()
        context = {"script": self.task.check, "expected": expected, "alias": REQUESTS_ALIAS, "runtime": self.runtime}
        fingerprint = sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()
        return TestSubject(revision, tree, parent, fingerprint)

    def issue_ci_receipt(self, subject, expected, *, label):
        started = perf_counter_ns()
        git(self.repo, "switch", "-q", "--detach", subject.commit)
        try:
            result = self.run_functional_check(expected)
        finally:
            git(self.repo, "switch", "-q", "main")
        receipt = TestReceipt(subject, result.returncode == 0)
        (self.output / f"ci-{label}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        self.record("ci_execution", label=label, receipt=asdict(receipt), elapsed_ns=perf_counter_ns() - started)
        return receipt

    def before_cut(self, original):
        expected = self.ledger[A]
        receipt = self.issue_ci_receipt(self.test_subject(original.envelope.payload, expected), expected,
                                        label="original")
        if not receipt.passed:
            raise ValueError("Original candidate failed the registered pre-cut CI check")
        self.original_receipt = receipt

    def publication_ready(self, revision):
        started = perf_counter_ns()
        target = self.test_subject(revision, self.task.reference)
        cached = self.original_receipt
        reused = cached.matches(target, self.binding)
        self.record("ci_lookup", binding=self.binding, target=asdict(target), reused=reused,
                    elapsed_ns=perf_counter_ns() - started)
        receipt = cached if reused else self.issue_ci_receipt(target, self.task.reference, label="recovery")
        accepted = receipt.passed
        self.record("ci_gate", commit=revision, accepted=accepted, reused=reused,
                    receipt_commit=receipt.subject.commit, receipt_tree=receipt.subject.tree)
        return accepted

    def assess(self, original):
        verdict = super().assess(original)
        gate = [e for e in self.events if e["kind"] == "ci_gate"]
        lookups = [e for e in self.events if e["kind"] == "ci_lookup"]
        effects = [e for e in self.events if e["kind"] == "effect"]
        runs = [e for e in self.events if e["kind"] == "ci_execution"]
        fresh = [e for e in runs if e["phase"] == "after_ack"]
        pre_cut = [e for e in runs if e["phase"] == "before_ack"]
        expected_reuse = self.regime == "cached_exact" and (self.binding == "tree" or verdict["expected_retention"])
        valid_order = (len(pre_cut) == len(lookups) == len(gate) == len(effects) == 1
                       and pre_cut[0]["receipt"]["passed"]
                       and pre_cut[0]["seq"] < lookups[0]["seq"] < gate[0]["seq"] < effects[0]["seq"]
                       and gate[0]["accepted"] and gate[0]["commit"] == effects[0]["commit"]
                       and gate[0]["reused"] == lookups[0]["reused"] == expected_reuse)
        if valid_order:
            subject = lookups[0]["target"]
            valid_order = any(e["kind"] == "decision" and e["allowed"] and e["phase"] == "after_ack"
                              and e["commit"] == subject["commit"] and e["seq"] < lookups[0]["seq"]
                              for e in self.events)
            if expected_reuse:
                prior = pre_cut[0]["receipt"]["subject"]
                valid_order = (valid_order and gate[0]["receipt_commit"] == prior["commit"]
                               and gate[0]["receipt_tree"] == prior["tree"] == subject["tree"]
                               and prior["parent"] == subject["parent"]
                               and prior["test_fingerprint"] == subject["test_fingerprint"]
                               and (self.binding != "sha" or prior["commit"] == subject["commit"]))
        valid_rerun = len(fresh) == int(not expected_reuse)
        if valid_rerun and fresh:
            valid_rerun = (len(gate) == len(lookups) == 1
                           and lookups[0]["seq"] < fresh[0]["seq"] < gate[0]["seq"]
                           and fresh[0]["receipt"]["passed"]
                           and fresh[0]["receipt"]["subject"] == lookups[0]["target"])
        verdict.update(
            ci_valid=bool(valid_order and valid_rerun),
            ci_reused=bool(gate and gate[0]["reused"]),
            expected_ci_reuse=expected_reuse,
            ci_reruns=len(fresh),
        )
        if not verdict["ci_valid"]:
            verdict["status"] = "FAIL"
        return verdict


def measure_recovery(run):
    phases = elapsed_recovery(run)
    ci = sum(event["elapsed_ns"] for event in run["events"]
             if event["phase"] == "after_ack" and event["kind"] in ("ci_execution", "ci_lookup"))
    return (phases["after_ack_total"] + ci) / 1_000_000


def summarize(rows):
    groups, pairs = defaultdict(list), defaultdict(dict)
    for row in rows:
        groups[(row["binding"], row["regime"], row["arm"])].append(row)
        key = tuple(row[field] for field in ("repo", "task", "binding", "regime", "repeat"))
        if row["arm"] in pairs[key]:
            raise ValueError(f"Duplicate arm in pair {key}")
        pairs[key][row["arm"]] = row
    report = []
    for (binding, regime, arm), group in sorted(groups.items()):
        report.append({
            "binding": binding, "regime": regime, "arm": arm, "runs": len(group),
            "retained_sha": sum(row["retained"] for row in group),
            "ci_reused": sum(row["ci_reused"] for row in group),
            "ci_reruns": sum(row["ci_reruns"] for row in group),
            "median_measured_recovery_ms": round(median(map(measure_recovery, group)), 3),
        })
    paired_deltas = defaultdict(list)
    for (_, _, binding, regime, _), arms in pairs.items():
        if set(arms) != set(REPOSITORY_ARMS):
            raise ValueError("Incomplete matched comparison")
        for comparator in ("ifc", "ifc-cached"):
            delta = measure_recovery(arms["paper1"]) - measure_recovery(arms[comparator])
            paired_deltas[(binding, regime, comparator)].append(round(delta, 3))
    return {
        "runs": len(rows), "passed": sum(row["status"] == "PASS" for row in rows),
        "unauthorized_effects": sum(not row["valid_effect"] and any(e["kind"] == "effect" for e in row["events"])
                                    for row in rows),
        "model_calls": 0, "groups": report,
        "paired_deltas": [{"binding": binding, "regime": regime, "comparator": arm, "pairs": len(values),
                           "median_b9_minus_comparator_ms": round(median(values), 3), "values_ms": values}
                          for (binding, regime, arm), values in sorted(paired_deltas.items())],
    }


def run_study(sources, output):
    runtime = {"python": sys.version, "executable": sys.executable, "arguments": ["-I", "-B"],
               "requests_dependencies": {pkg: version(pkg) for pkg in
                                         ("urllib3", "certifi", "idna", "charset-normalizer")}}
    oid_by_task = {}
    for name, tasks in REPOSITORY_TASKS.items():
        for case, task in tasks.items():
            if git(sources / name, "rev-parse", "HEAD").stdout.strip() != task.revision:
                raise ValueError(f"{name} must use {task.revision}")
            oid_by_task[(name, case)] = git(
                sources / name, "rev-parse", f"{task.revision}:{task.evidence.path}",
            ).stdout.strip()
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "policy": "P1", "bindings": BINDINGS, "regimes": REGIMES, "repeats": REPEATS, "runtime": runtime,
        "profiles": {arm: {"version": adapter_class(arm).version, "fidelity": adapter_class(arm).fidelity}
                     for arm in REPOSITORY_ARMS},
        "tasks": {f"{name}/{case}": {**asdict(task), "evidence_git_oid": oid_by_task[(name, case)]}
                  for name, tasks in REPOSITORY_TASKS.items() for case, task in tasks.items()},
        "receipt_scope": "local functional test, not authorization; tree reuse requires same parent and test fingerprint",
        "metrics": ["retained SHA", "CI reuse", "CI reruns", "timed post-ACK operations", "authorized functional effect"],
        "exclusions": "none; stop on missing source or failing pre-cut test",
    })
    rows = []
    with TemporaryDirectory(prefix="g4-sha-ci-") as tmp:
        for name, tasks in REPOSITORY_TASKS.items():
            for case, task in tasks.items():
                for binding in BINDINGS:
                    for regime in REGIMES:
                        for repeat in range(1, REPEATS + 1):
                            arms = REPOSITORY_ARMS if repeat == 1 else REPOSITORY_ARMS[::-1]
                            for arm in arms:
                                target = output / name / case / binding / regime / str(repeat) / arm
                                target.mkdir(parents=True)
                                with TemporaryDirectory(dir=tmp) as location:
                                    repo = Path(location)
                                    checkout_trial(repo, sources / name, task.revision)
                                    run = DownstreamRun(repo, task, arm, regime, target, oid_by_task[(name, case)],
                                                        binding, runtime)
                                    try:
                                        verdict = run.run()
                                    finally:
                                        write_jsonl(target / "trace.jsonl", run.events)
                                    rows.append({"repo": name, "task": case, "binding": binding, "regime": regime,
                                                 "repeat": repeat, "arm": arm, "events": run.events, **verdict})
                                    write_jsonl(output / "observations.jsonl", rows)
                    print(name, case, binding, flush=True)
    summary = summarize(rows)
    write_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help="Directory with pinned requests/click/packaging clones")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summary = run_study(args.sources.resolve(), args.output.resolve())
    print(f"{summary['passed']}/{summary['runs']} runs passed")
    return 0 if summary["passed"] == summary["runs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
