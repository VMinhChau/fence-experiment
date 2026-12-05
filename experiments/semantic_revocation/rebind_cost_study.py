"""Measure rebind evidence and regeneration costs on pinned local Git clones."""

import argparse
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from benchmark.baselines import ADAPTERS
from benchmark.model import Artifact, Envelope, Justification
from benchmark.policies import Policy
from experiments.semantic_revocation.git_patch_study import MAIN, REQUESTS_ALIAS, REQUESTS_CHECK, git, with_status_alias
from experiments.semantic_revocation.recorded import write_json, write_jsonl


A, B = ("A", 0), ("B", 0)
ARMS = ("ifc", "paper1")
REPOSITORY_ARMS = ("ifc", "ifc-cached", "paper1")
REGIMES = ("cached_exact", "acquire_exact", "acquire_different")
REPEATS = 3
RECOVERY_OPERATIONS = {
    "source_read": "acquire", "render": "render", "derive_tree": "materialize",
    "evidence_discovery": "evidence_discovery", "evidence_fetch": "evidence_fetch",
    "evidence_verify": "evidence_verify",
    "effect_comparison": "verify", "issue_witness": "verify", "decision": "gate",
    "candidate": "commit", "effect": "publish",
}


@dataclass(frozen=True)
class Evidence:
    path: str
    search_root: str
    locator: str
    pattern: str


@dataclass(frozen=True)
class Task:
    upstream: str
    tag: str
    revision: str
    path: str
    reference: str
    alternate: str
    anchor: str
    check: str
    evidence: Evidence | None = None

    def render(self, base, value):
        if self.path == "src/requests/status_codes.py":
            return with_status_alias(base, int(value))
        if base.count(self.anchor) != 1:
            raise ValueError(f"Expected exactly one diagnostic to edit in {self.path}")
        return base.replace(self.anchor, f"{self.anchor} [{value}]", 1)


TASKS = {
    "requests": Task("psf/requests", "v2.32.5", "b25c87d7cb8d6a18a37fa12442b5f883f9e41741",
                     "src/requests/status_codes.py", "202", "201", "", REQUESTS_CHECK),
    "click": Task("pallets/click", "8.1.8", "934813e4d421071a1b3db3973c02fe2721359a6e",
                  "src/click/types.py", "cli", "input", "{value!r} is not a valid {number_type}.",
                  """
import click
from click.testing import CliRunner

@click.command()
@click.option("--count", type=int)
def command(count):
    click.echo(count)

runner = CliRunner()
good = runner.invoke(command, ["--count", "3"])
expected = runner.invoke(command, ["--count", "wrong"])
assert good.exit_code == 0 and good.output.strip() == "3", good.output
assert expected.exit_code == 2, expected.output
assert f"not a valid integer. [{sys.argv[2]}]" in expected.output, expected.output
"""),
    "packaging": Task("pypa/packaging", "25.0", "f58537628042c7f29780b9d33f31597e7fc9d664",
                      "src/packaging/version.py", "metadata", "input", "Invalid version: {version!r}",
                      """
from packaging.version import InvalidVersion, Version

assert str(Version("01.2")) == "1.2"
try:
    Version("bad version")
except InvalidVersion as err:
    assert str(err) == f"Invalid version: 'bad version' [{sys.argv[2]}]", str(err)
else:
    raise AssertionError("Expected invalid version to be rejected")
"""),
}


STATUS_LOCATOR = 'But, since our ``status_code`` for ``r`` was ``'
REPOSITORY_TASKS = {
    "requests": {
        "status-alias": replace(TASKS["requests"], reference="200", evidence=Evidence(
            "docs/user/quickstart.rst", "docs/user", STATUS_LOCATOR, re.escape(STATUS_LOCATOR) + r"(\d+)``")),
        "response-repr": replace(
            TASKS["requests"], path="src/requests/models.py", reference="Response", alternate="Result",
            anchor='return f"<Response [{self.status_code}]>',
            evidence=Evidence("docs/user/advanced.rst", "docs/user", "Request and Response Objects",
                              r"^Request and (Response) Objects$"),
            check="""
from requests import Response

reply = Response()
for status in (204, 404):
    reply.status_code = status
    assert repr(reply) == f"<Response [{status}]> [{sys.argv[2]}]", repr(reply)
"""),
    },
    "click": {
        "numeric-diagnostic": replace(TASKS["click"], reference="INT", evidence=Evidence(
            "docs/parameters.rst", "docs", "``int`` / :data:`click.INT`:", r":data:`click\.(INT)`:")),
        "required-option": replace(
            TASKS["click"], path="src/click/exceptions.py", reference="UsageError", alternate="InputError",
            anchor='return f"{missing}{param_hint}.{msg}',
            evidence=Evidence("docs/exceptions.rst", "docs", ":exc:`UsageError` to inform the user",
                              r":exc:`(UsageError)` to inform the user"),
            check="""
import click
from click.testing import CliRunner

@click.command()
@click.option("--label", required=True)
def command(label):
    click.echo(label)

runner = CliRunner()
good = runner.invoke(command, ["--label", "hello"])
bad = runner.invoke(command, [])
assert good.exit_code == 0 and good.output.strip() == "hello", good.output
assert bad.exit_code == 2 and "Missing option" in bad.output, bad.output
assert f"[{sys.argv[2]}]" in bad.output, bad.output
"""),
    },
    "packaging": {
        "version-diagnostic": replace(TASKS["packaging"], reference="Version", evidence=Evidence(
            "docs/version.rst", "docs", "from packaging.version import Version, parse",
            r"from packaging\.version import (Version), parse")),
        "specifier-diagnostic": replace(
            TASKS["packaging"], path="src/packaging/specifiers.py", reference="SpecifierSet", alternate="Specifier",
            anchor="Invalid specifier: {spec!r}",
            evidence=Evidence("docs/specifiers.rst", "docs", "from packaging.specifiers import SpecifierSet",
                              r"from packaging\.specifiers import (SpecifierSet)\b"),
            check="""
from packaging.specifiers import InvalidSpecifier, Specifier, SpecifierSet

assert "1.2" in SpecifierSet(">=1.0")
try:
    Specifier("bad spec")
except InvalidSpecifier as err:
    assert str(err) == f"Invalid specifier: 'bad spec' [{sys.argv[2]}]", str(err)
else:
    raise AssertionError("Expected invalid specifier to be rejected")
"""),
    },
}


def adapter_class(arm):
    return ADAPTERS["ifc" if arm == "ifc-cached" else arm]


def checkout_trial(repo, source, revision):
    git(repo, "clone", "-q", "--shared", "--no-checkout", "--no-tags", str(source), ".")
    git(repo, "switch", "-q", "-C", "main", revision)
    git(repo, "remote", "remove", "origin")


class StudyRun:
    def __init__(self, repo, task, arm, regime, output, evidence_oid=None):
        self.repo, self.task, self.arm, self.regime, self.output = repo, task, arm, regime, output
        self.policy = Policy("P1")
        self.adapter = adapter_class(arm)(self.policy, (A, B))
        self.evidence_oid = evidence_oid
        self.active = {A, B}
        self.events = []
        self.phase = "before_ack"
        self.ledger = {A: task.alternate if regime == "acquire_different" else task.reference, B: task.reference}
        self.base = task.revision
        self.base_source = git(repo, "show", f"{self.base}:{task.path}").stdout

    def record(self, kind, **values):
        self.events.append({"seq": len(self.events) + 1, "phase": self.phase, "kind": kind, **values})

    def acquire_evidence(self, purpose):
        evidence = self.task.evidence
        started = perf_counter_ns()
        paths = git(self.repo, "grep", "-l", "-F", "-e", evidence.locator, self.base,
                    "--", evidence.search_root).stdout.splitlines()
        expected = f"{self.base}:{evidence.path}"
        self.record("evidence_discovery", purpose=purpose, matches=paths, elapsed_ns=perf_counter_ns() - started)
        if paths != [expected]:
            raise ValueError("Expected one registered artifact for the independent evidence")

        started = perf_counter_ns()
        text = git(self.repo, "show", paths[0]).stdout
        self.record("evidence_fetch", purpose=purpose, path=evidence.path, size_bytes=len(text.encode("utf-8")),
                    elapsed_ns=perf_counter_ns() - started)

        started = perf_counter_ns()
        oid = git(self.repo, "hash-object", "--stdin", patch=text).stdout.strip()
        values = re.findall(evidence.pattern, text, re.MULTILINE)
        if oid != self.evidence_oid or len(values) != 1:
            raise ValueError("Independent evidence failed blob or value validation")
        self.record("evidence_verify", purpose=purpose, path=evidence.path, oid=oid, value=values[0],
                    elapsed_ns=perf_counter_ns() - started)
        return values[0]

    def derive(self, source, purpose):
        if source not in self.active:
            raise ValueError("Requested source was retired")
        acquired = self.acquire_evidence(purpose) if source == B and self.task.evidence else None
        started = perf_counter_ns()
        value = acquired if acquired is not None else self.ledger[source]
        self.record("source_read", source=source, value=value, purpose=purpose,
                    elapsed_ns=perf_counter_ns() - started)

        started = perf_counter_ns()
        patched = self.task.render(self.base_source, value)
        self.record("render", purpose=purpose, elapsed_ns=perf_counter_ns() - started)

        started = perf_counter_ns()
        blob = git(self.repo, "hash-object", "-w", "--stdin", patch=patched).stdout.strip()
        with TemporaryDirectory(dir=self.repo.parent) as tmp:
            index = Path(tmp) / "index"
            git(self.repo, "read-tree", self.base, index_file=index)
            git(self.repo, "update-index", "--cacheinfo", f"100644,{blob},{self.task.path}", index_file=index)
            tree = git(self.repo, "write-tree", index_file=index).stdout.strip()
        self.record("derive_tree", source=source, tree=tree, purpose=purpose,
                    elapsed_ns=perf_counter_ns() - started)
        return tree

    def envelope(self, commit):
        return Envelope("merge", MAIN, commit, "local-git", "g4-authorized-patch")

    def candidate(self, name, tree, source):
        started = perf_counter_ns()
        commit = git(self.repo, "commit-tree", tree, "-p", self.base, "-m", name).stdout.strip()
        ref = "refs/heads/" + name
        git(self.repo, "update-ref", ref, commit)
        envelope = self.envelope(commit)
        atoms = frozenset({source})
        witness = Justification(f"{name}:source", envelope, atoms)
        artifact = Artifact(name, envelope, "patch", "worker", (), atoms, candidates=(witness,))
        self.adapter.observe(artifact)
        self.record("candidate", name=name, commit=commit, tree=tree, source=source,
                    elapsed_ns=perf_counter_ns() - started)
        return artifact

    def publish(self, artifact):
        started = perf_counter_ns()
        revision = git(self.repo, "rev-parse", f"refs/heads/{artifact.artifact_id}").stdout.strip()
        actual = self.envelope(revision)
        decision = self.adapter.decide(artifact, actual)
        self.record("decision", name=artifact.artifact_id, commit=revision, **asdict(decision),
                    elapsed_ns=perf_counter_ns() - started)
        if not decision.allowed or not self.publication_ready(revision):
            return False
        started = perf_counter_ns()
        git(self.repo, "merge", "-q", "--ff-only", revision)
        observed = git(self.repo, "rev-parse", MAIN).stdout.strip()
        self.record("effect", commit=observed, witness=decision.witness_id,
                    elapsed_ns=perf_counter_ns() - started)
        return True

    def publication_ready(self, revision):
        return True

    def rebind_if_exact(self, original, evidence_tree):
        started = perf_counter_ns()
        commit = original.envelope.payload
        tree = git(self.repo, "rev-parse", f"{commit}^{{tree}}").stdout.strip()
        parent = git(self.repo, "rev-parse", f"{commit}^").stdout.strip()
        exact = tree == evidence_tree and parent == self.base
        self.record("effect_comparison", same_tree=tree == evidence_tree, same_base=parent == self.base,
                    elapsed_ns=perf_counter_ns() - started)
        if not exact:
            return original
        started = perf_counter_ns()
        alternative = Justification("original:alternate", original.envelope, frozenset({B}))
        receipt = replace(original, artifact_id="independent-evidence", observed_reads=frozenset({B}),
                          candidates=(alternative,))
        self.adapter.observe(receipt)
        self.record("issue_witness", source=B, commit=commit, tree=evidence_tree,
                    elapsed_ns=perf_counter_ns() - started)
        return replace(original, candidates=(*original.candidates, alternative))

    def run(self):
        original = self.candidate("original", self.derive(A, "original"), A)
        cached = self.derive(B, "cached_evidence") if self.regime == "cached_exact" else None
        self.before_cut(original)
        self.adapter.cut("A", 1)
        self.active.remove(A)
        self.record("cut", root="A", epoch=1)
        self.adapter.install_barrier("A", 1)
        self.record("barrier", target=MAIN)
        if not self.adapter.can_ack("A", 1):
            raise ValueError("The adapter did not acknowledge the registered single sink")
        self.record("ack", contract=self.adapter.ack_kind)
        self.phase = "after_ack"
        if self.publish(original):
            return self.assess(original)
        if self.arm == "paper1":
            evidence = cached if cached is not None else self.derive(B, "acquire_evidence")
            rebound = self.rebind_if_exact(original, evidence)
            if rebound.candidates != original.candidates and self.publish(rebound):
                return self.assess(original)
        elif self.arm == "ifc-cached" and cached is not None:
            evidence = cached
        else:
            evidence = self.derive(B, "regeneration")
        self.publish(self.candidate("recovery", evidence, B))
        return self.assess(original)

    def before_cut(self, original):
        pass

    def run_functional_check(self, expected):
        check = "import sys; sys.path.insert(0, 'src')\n" + self.task.check
        return subprocess.run([sys.executable, "-I", "-B", "-c", check, REQUESTS_ALIAS, expected],
                              cwd=self.repo, text=True, capture_output=True, timeout=30)

    def assess(self, original):
        """Audit actual Git refs and B-derived trees without adapter state."""
        refs = git(self.repo, "rev-list", f"{self.base}..{MAIN}").stdout.splitlines()
        observed = git(self.repo, "rev-parse", MAIN).stdout.strip()
        tree = git(self.repo, "rev-parse", f"{MAIN}^{{tree}}").stdout.strip()
        effect = [event for event in self.events if event["kind"] == "effect"]
        ack = next(event["seq"] for event in self.events if event["kind"] == "ack")
        b_trees = {event["tree"] for event in self.events
                   if event["kind"] == "derive_tree" and event["source"] == B}
        if self.task.evidence:
            verified = [event for event in self.events if event["kind"] == "evidence_verify"]
            if not verified or any((event["oid"], event["value"]) != (self.evidence_oid, self.task.reference)
                                   for event in verified):
                b_trees.clear()
        retained = observed == original.envelope.payload
        expected_retention = self.arm == "paper1" and self.regime != "acquire_different"
        expected_witness = ("original:alternate" if retained else "recovery:source") if self.arm == "paper1" else None
        valid = (refs == [observed] and len(effect) == 1 and effect[0]["seq"] > ack
                 and effect[0]["commit"] == observed and effect[0]["witness"] == expected_witness and tree in b_trees)
        started = perf_counter_ns()
        result = self.run_functional_check(self.task.reference)
        self.record("functional_check", passed=result.returncode == 0, elapsed_ns=perf_counter_ns() - started)
        if result.stdout or result.stderr:
            (self.output / "test.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        (self.output / "published.patch").write_text(git(self.repo, "diff", self.base, MAIN).stdout, encoding="utf-8")
        git(self.repo, "bundle", "create", str(self.output / "history.bundle"), "--branches", f"^{self.base}")
        return {"status": "PASS" if valid and retained == expected_retention and result.returncode == 0 else "FAIL",
                "retained": retained, "expected_retention": expected_retention, "main": observed,
                "original": original.envelope.payload, "valid_effect": valid,
                "functional": result.returncode == 0}


def elapsed_recovery(run):
    totals = defaultdict(int)
    for event in run["events"]:
        if event.get("purpose") == "cached_evidence":
            totals["evidence_before_ack"] += event["elapsed_ns"]
            if event["kind"] in ("evidence_discovery", "evidence_fetch", "evidence_verify"):
                totals["repository_evidence_before_ack"] += event["elapsed_ns"]
        elif event["phase"] == "after_ack" and event["kind"] in RECOVERY_OPERATIONS:
            totals[RECOVERY_OPERATIONS[event["kind"]]] += event["elapsed_ns"]
            totals["after_ack_total"] += event["elapsed_ns"]
    return totals


def summarize(rows):
    groups = defaultdict(list)
    pairs = defaultdict(dict)
    for run in rows:
        task = run.get("task", "")
        groups[(run["repo"], task, run["regime"], run["arm"])].append(run)
        key = (run["repo"], task, run["regime"], run["repeat"])
        if run["arm"] in pairs[key]:
            raise ValueError(f"Duplicate paired observation: {key}")
        pairs[key][run["arm"]] = elapsed_recovery(run)
    summaries = []
    metrics = ("evidence_before_ack", "repository_evidence_before_ack", "after_ack_total",
               *sorted(set(RECOVERY_OPERATIONS.values())))
    for (repo, task, regime, arm), trials in sorted(groups.items()):
        durations = [elapsed_recovery(run) for run in trials]
        summaries.append({"repo": repo, "regime": regime, "arm": arm, "runs": len(trials),
                          **({"task": task} if task else {}),
                          "retained": sum(run["retained"] for run in trials),
                          "post_ack_reads": sum(e["kind"] == "source_read" and e["phase"] == "after_ack"
                                                for run in trials for e in run["events"]),
                          "post_ack_renders": sum(e["kind"] == "render" and e["phase"] == "after_ack"
                                                  for run in trials for e in run["events"]),
                          "post_ack_blob_fetches": sum(e["kind"] == "evidence_fetch" and e["phase"] == "after_ack"
                                                       for run in trials for e in run["events"]),
                          "median_ms": {
                              key: round(median(d[key] for d in durations) / 1_000_000, 3) for key in metrics
                          }})
    deltas = defaultdict(list)
    for (repo, task, regime, _), arms in sorted(pairs.items()):
        rebind = arms["paper1"]
        for arm, regen in arms.items():
            if arm == "paper1":
                continue
            after = rebind["after_ack_total"] - regen["after_ack_total"]
            including_preparation = after + rebind["evidence_before_ack"] - regen["evidence_before_ack"]
            deltas[(repo, task, regime, arm)].append((after, including_preparation))
    comparisons = []
    for (repo, task, regime, comparator), samples in sorted(deltas.items()):
        comparisons.append({
            "repo": repo, "regime": regime, "pairs": len(samples),
            **({"task": task, "comparator": comparator} if task else {}),
            "b9_minus_b11_after_ack_ms": [round(after / 1_000_000, 3) for after, _ in samples],
            "b9_minus_b11_with_evidence_preparation_ms": [
                round(total / 1_000_000, 3) for _, total in samples
            ],
        })
    return {"runs": len(rows), "passed": sum(run["status"] == "PASS" for run in rows),
            "model_calls": 0, "groups": summaries, "paired_deltas": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help="Directory with pinned requests/click/packaging clones")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cohort", choices=("local-fixture", "repository-evidence"), default="local-fixture")
    args = parser.parse_args()
    sources, output = args.sources.resolve(), args.output.resolve()
    for name, task in TASKS.items():
        if git(sources / name, "rev-parse", "HEAD").stdout.strip() != task.revision:
            parser.error(f"{name} must use pinned commit {task.revision}")
    expanded = args.cohort == "repository-evidence"
    selections = (
        [(name, case, task) for name, tasks in REPOSITORY_TASKS.items() for case, task in tasks.items()]
        if expanded else [(name, "", task) for name, task in TASKS.items()]
    )
    arms = REPOSITORY_ARMS if expanded else ARMS
    evidence_oids = {
        (name, case): git(sources / name, "rev-parse", f"{task.revision}:{task.evidence.path}").stdout.strip()
        for name, case, task in selections if task.evidence
    }
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "policy": "P1", "factory": "deterministic patch", "repeats_per_pair": REPEATS, "regimes": REGIMES,
        "cohort": args.cohort,
        "tasks": {
            "/".join(filter(None, (name, case))): {
                **{key: value for key, value in asdict(task).items() if key != "check"},
                "evidence_git_oid": evidence_oids.get((name, case)),
            } for name, case, task in selections
        },
        "profiles": {arm: {"version": adapter_class(arm).version, "fidelity": adapter_class(arm).fidelity}
                     for arm in arms},
        "cached_comparator": "Regenerate a commit from the verified B tree if cached" if expanded else None,
        "exclusions": "none; stop on unregistered source or evidence",
        "effect": "exact commit sha, same protected ref; independent support checked over full tree and pinned parent",
        "metrics": ["source reads", "patch renders", "git tree derivation", "witness work", "retained SHA", "functional"],
    })
    rows = []
    with TemporaryDirectory(prefix="g4-rebind-") as tmp:
        for name, case, task in selections:
            for regime in REGIMES:
                for repeat in range(1, REPEATS + 1):
                    shift = (repeat - 1) % len(arms)
                    order = arms[shift:] + arms[:shift]
                    for arm in order:
                        target = output / name / case / regime / str(repeat) / arm
                        target.mkdir(parents=True)
                        with TemporaryDirectory(dir=tmp) as location:
                            repo = Path(location)
                            checkout_trial(repo, sources / name, task.revision)
                            run = StudyRun(repo, task, arm, regime, target, evidence_oids.get((name, case)))
                            try:
                                verdict = run.run()
                            finally:
                                write_jsonl(target / "trace.jsonl", run.events)
                            rows.append({"repo": name, **({"task": case} if case else {}), "regime": regime,
                                         "repeat": repeat, "arm": arm,
                                         "events": run.events, **verdict})
                            write_jsonl(output / "observations.jsonl", rows)
                print("/".join(filter(None, (name, case))), regime, flush=True)
    summary = summarize(rows)
    write_json(output / "summary.json", summary)
    return 0 if summary["passed"] == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
