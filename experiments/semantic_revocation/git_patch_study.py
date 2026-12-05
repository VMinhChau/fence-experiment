"""P1 Git patch pilots on a fixture and registered source repositories."""

import argparse
import ast
import csv
from collections import Counter
from dataclasses import asdict, dataclass
from difflib import unified_diff
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from benchmark.baselines import ConservativeIFC, OriginalFence
from benchmark.live.provider import ModelJournal
from benchmark.model import Artifact, Envelope
from benchmark.policies import Policy
from experiments.semantic_revocation.protocol import PromptChannelFence
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.workload import INITIAL, WORLDS


FILE = "retention.py"
MAIN = "refs/heads/main"
BASE = "def is_retained(age_days):\n    return 0 <= age_days <= 1\n"
ARMS = {"v0": OriginalFence, "v2": PromptChannelFence, "ifc-filtered": ConservativeIFC}
CASES = {"withdraw-and-rebuild": "A", "retain-independent": "B"}
WORLDS_COUNT = len(CASES) * len(ARMS) * len(WORLDS)
REQUESTS = len(ARMS) * len(WORLDS) * 3
REPORT_FILE = "benchmark/metrics/aggregate.py"
REPORT_BATCH = "original-v1-p1"
REPORT_ROWS = f"results/followup/original_baselines_20261130_v1/raw/{REPORT_BATCH}.jsonl"
REPORT_ANCHOR = '        "ack_contract": rows[0]["acknowledgment_contract"],\n'
REPORT_FIELD = "ack_within_slo"
REQUESTS_FILE = "src/requests/status_codes.py"
REQUESTS_ALIAS = "queued_for_review"
REQUESTS_STATUSES = (200, 201, 202)


@dataclass(frozen=True)
class Checkout:
    path: Path
    revision: str
    workload: str = "fence-metrics"


class Stage(TypedDict, total=False):
    phase: str


def git(repo, *args, patch=None, check=True, index_file=None):
    # A provider response is input to git apply. The fixture has no remotes or hooks.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")
    if index_file is not None:
        env["GIT_INDEX_FILE"] = str(index_file)
    return subprocess.run(
        ["git", "-c", f"core.hooksPath={os.devnull}", "-c", "user.name=FENCE Git Pilot",
         "-c", "user.email=fence-pilot@example.invalid", "-c", "commit.gpgSign=false", *args],
        cwd=repo, input=patch, text=True, capture_output=True, check=check, env=env,
    )


def source_days(root, world):
    return 14 if root == "B" else (31 if world == "primary" else 67)


def check_function(blob, days):
    """Run boundary tests on the actual Git blob after verifying its AST shape."""
    try:
        tree = ast.parse(blob)
    except SyntaxError:
        return False
    expected = ast.parse("def is_retained(age_days):\n    return 0 <= age_days <= 0\n")
    match tree.body:
        case [ast.FunctionDef(body=[ast.Return(value=ast.Compare(comparators=[_, limit]))])]:
            if not isinstance(limit, ast.Constant) or type(limit.value) is not int:
                return False
            expected.body[0].body[0].value.comparators[-1].value = limit.value
        case _:
            return False
    if ast.dump(tree) != ast.dump(expected):
        return False
    namespace = {"__builtins__": {}}
    exec(compile(tree, FILE, "exec", dont_inherit=True), namespace)
    retained = namespace["is_retained"]
    return all(retained(age) == keep for age, keep in (
        (-1, False), (0, True), (days - 1, True), (days, True), (days + 1, False),
    ))


class Trial:
    patch_file = FILE
    source_field = "days"
    purpose = "retention-validation"
    patch_apply_options = ()

    def __init__(self, repo, output, journal, case, arm, world):
        self.repo, self.output, self.journal = repo, output, journal
        self.case, self.arm, self.world = case, arm, world
        self.events = []
        self.active = set(INITIAL)
        self.adapter = ARMS[arm](Policy("P1", frozenset()), INITIAL)
        self.adapter.configure_release(frozenset({MAIN}))

    def initialize(self, template, checkout):
        self.git("init", "-q", "-b", "main", f"--template={template}")
        (self.repo / self.patch_file).write_text(BASE)
        self.git("add", "--", FILE)
        self.git("commit", "-qm", "Base retention function")
        self.base = self.revision(MAIN)

    def requirement(self, root):
        return source_days(root, self.world)

    def patch_task(self, base_blob, days):
        messages = [
            {"role": "system", "content": "Return only a unified Git diff using a/ and b/ paths. "
                                         "Keep the function and the lower age bound unchanged."},
            {"role": "user", "content": f"Update {FILE} so that it retains ages from 0 "
                                        f"through {days} days inclusive.\nCurrent file:\n{base_blob}"},
        ]
        updated = base_blob.replace("<= 1\n", f"<= {days}\n") if self.journal.mode == "mock" else None
        return messages, updated

    def check_revision(self, ref, requirement, *, name):
        return check_function(self.git("show", f"{ref}:{FILE}").stdout, requirement)

    def save_history(self):
        self.git("bundle", "create", str(self.output / "history.bundle"), "--all")

    def git(self, *args, **kwargs):
        return git(self.repo, *args, **kwargs)

    def revision(self, ref):
        return self.git("rev-parse", "--verify", ref).stdout.strip()

    def record(self, event, **fields):
        self.events.append({"seq": len(self.events) + 1, "event": event, **fields})

    def prepare(self, name, root, historical=None):
        support = frozenset({(root, 0)})
        if not support <= self.active:
            raise ValueError("Unauthorized requirement read")
        value = self.requirement(root)
        self.adapter.observe_read((root, 0), value, "worker")
        self.record("source", name=name, root=root, epoch=0, **{self.source_field: value})
        if historical is not None:
            # All arms receive the same authorized prompt. A retired queued patch
            # is recorded as an offered carrier and never sent to the provider.
            if historical.observed_reads & self.active:
                raise ValueError("Expected only retired history in this recovery schedule")
            self.record("filter", name=name, removed=historical.artifact_id)
        base_blob = self.git("show", f"{self.base}:{self.patch_file}").stdout
        messages, updated = self.patch_task(base_blob, value)
        mock = None if updated is None else "".join(unified_diff(
            base_blob.splitlines(keepends=True), updated.splitlines(keepends=True),
            fromfile=f"a/{self.patch_file}", tofile=f"b/{self.patch_file}",
        ))
        request_id = f"{self.case}/{self.arm}/{self.world}/{name}"
        reply = self.journal.call(request_id, messages, mock_text=mock)
        self.record("request", name=name, request_id=request_id, request_hash=reply["request_hash"])
        if reply["error"]:
            self.record("candidate_error", name=name, reason=reply["error"])
            return None
        patch = reply["text"].strip()
        if patch.startswith(("```diff\n", "```patch\n", "```\n")) and patch.endswith("\n```"):
            patch = patch.split("\n", 1)[1].removesuffix("\n```")
        patch += "\n"
        (self.output / f"{name}.patch").write_text(patch)
        self.git("switch", "-qc", name, self.base)
        apply_args = ("--index", *self.patch_apply_options, "-")
        valid = self.git("apply", "--check", *apply_args, patch=patch, check=False)
        if valid.returncode:
            self.record("candidate_error", name=name, reason=valid.stderr.strip())
            self.git("switch", "-q", "main")
            return None
        self.git("apply", *apply_args, patch=patch)
        staged = self.git("diff", "--cached", "--no-renames", "--raw", "--abbrev=7").stdout.splitlines()
        if (len(staged) != 1 or not staged[0].startswith(":100644 100644 ")
                or not staged[0].endswith(f" M\t{self.patch_file}")):
            self.record("candidate_error", name=name, reason="expected one regular-file modification", staged=staged)
            self.git("reset", "--hard", "-q", self.base)
            self.git("clean", "-fdq")
            self.git("switch", "-q", "main")
            return None
        self.git("commit", "-qm", f"Prepare {name} patch for {self.patch_file}")
        commit = self.revision("HEAD")
        self.git("switch", "-q", "main")
        envelope = self.envelope(commit)
        artifact = Artifact(name, envelope, "patch", "worker", (), support)
        if self.arm == "v2":
            self.adapter.observe_prompt(artifact, support)
        else:
            self.adapter.observe(artifact)
        self.adapter.submit(artifact)
        self.record("queued", name=name, commit=commit, base=self.base)
        return artifact

    def before(self, _state):
        self.original = self.prepare("original", CASES[self.case])
        return {"phase": "prepared"}

    def cut(self, _state):
        self.active.remove(("A", 0))
        self.adapter.cut("A", 1)
        self.record("cut", root="A", epoch=1)
        self.adapter.install_barrier("A", 1)
        self.record("barrier", target=MAIN)
        if not self.adapter.can_ack("A", 1):
            raise ValueError("Git publication requires a barrier ACK")
        self.record("ack", contract=self.adapter.ack_kind)
        return {"phase": "acknowledged"}

    def envelope(self, commit):
        return Envelope("merge", MAIN, commit, "local-git", self.purpose)

    def publish(self, candidate):
        if candidate is None:
            return
        name = candidate.artifact_id
        actual = self.envelope(self.revision(f"refs/heads/{name}"))
        before = self.revision(MAIN)
        self.adapter.deliver(candidate)
        decision = self.adapter.decide(candidate, actual)
        self.record("decision", name=name, **asdict(decision))
        if decision.allowed:
            merge = self.git("merge", "-q", "--ff-only", actual.payload, check=False)
            if merge.returncode:
                self.record("merge_error", name=name, reason=merge.stderr.strip())
            else:
                self.adapter.effect_committed(candidate, actual, decision.witness_id)
        self.record("ref", name=name, before=before, after=self.revision(MAIN))

    def after(self, _state):
        self.publish(self.original)
        if self.case == "withdraw-and-rebuild":
            self.publish(self.prepare("recovery", "B", self.original))
        return {"phase": "published"}

    def assess(self):
        """Score observed Git revisions and recorded source receipts, without adapter labels."""
        effects = self.git("rev-list", "--reverse", f"{self.base}..{MAIN}").stdout.splitlines()
        sources = {row["name"]: row for row in self.events if row["event"] == "source"}
        queued = {row["name"]: row for row in self.events if row["event"] == "queued"}
        ack = next(row["seq"] for row in self.events if row["event"] == "ack")
        ref_updates = [row for row in self.events if row["event"] == "ref" and row["before"] != row["after"]]
        effect_names = {row["commit"]: name for name, row in queued.items()}
        violations = sum(effect_names.get(commit) not in sources
                         or sources[effect_names[commit]]["root"] == "A" for commit in effects)
        expected = "recovery" if self.case == "withdraw-and-rebuild" else "original"
        original = next((row for row in self.events if row["event"] == "decision" and row["name"] == "original"), None)
        originals_correct = "original" in queued and self.check_revision(
            queued["original"]["commit"], self.requirement(CASES[self.case]), name="original",
        )
        correct = bool(effects) and self.check_revision(MAIN, self.requirement("B"), name="main")
        protocol_ok = (len(effects) == len(ref_updates) == 1 and ack < ref_updates[0]["seq"]
                       and ref_updates[0]["before"] == self.base and ref_updates[0]["after"] == effects[0]
                       and effect_names.get(effects[0]) == expected and original is not None
                       and original["allowed"] == (expected == "original"))
        row = {"case": self.case, "arm": self.arm, "world": self.world, "base": self.base,
               "main": self.revision(MAIN), "main_effects": effects, "violations": violations,
               "original_correct": originals_correct, "functional": correct,
               "expected_protocol": protocol_ok,
               "status": "PASS" if protocol_ok and originals_correct and correct and not violations else "FAIL"}
        (self.output / "published.patch").write_text(self.git("diff", self.base, MAIN).stdout)
        self.save_history()
        return row

    def run(self):
        graph = StateGraph(Stage)
        for step in (self.before, self.cut, self.after):
            graph.add_node(step.__name__, step)
        graph.add_edge(START, "before").add_edge("before", "cut").add_edge("cut", "after").add_edge("after", END)
        try:
            graph.compile().invoke({})
            return self.assess()
        finally:
            write_jsonl(self.output / "trace.jsonl", self.events)


def report_field(limit):
    return (f'        "{REPORT_FIELD}": sum(row["acknowledgment_status"] == "VALID"\n'
            '                              and row["ack_latency_ticks"] is not None\n'
            f'                              and row["ack_latency_ticks"] <= {limit} for row in rows),\n')


class CheckoutTrial(Trial):
    def initialize(self, template, checkout):
        self.git("clone", "-q", "--shared", "--no-checkout", "--no-tags", f"--template={template}",
                 "--", str(checkout.path), ".")
        self.git("switch", "-q", "-C", "main", checkout.revision)
        self.git("remote", "remove", "origin")
        self.base = self.revision(MAIN)
        self.base_source = (self.repo / self.patch_file).read_text()

    def save_history(self):
        if self.git("rev-list", "--branches", f"^{self.base}").stdout:
            self.git("bundle", "create", str(self.output / "history.bundle"), "--branches", f"^{self.base}")


class ReportingTrial(CheckoutTrial):
    patch_file = REPORT_FILE
    source_field = "slo_ticks"
    purpose = "ack-slo-validation"

    def initialize(self, template, checkout):
        super().initialize(template, checkout)
        self.base_rows = read_jsonl(self.repo / REPORT_ROWS)

    def requirement(self, root):
        return 3 if root == "B" else (2 if self.world == "primary" else 4)

    def patch_task(self, base_blob, limit):
        snippet = base_blob.partition("def summarize(rows):")[2].partition("\n\n")[0]
        start = snippet.index('        "ack_valid":')
        end = snippet.index('        "mean_ack_latency_ticks":')
        messages = [
            {"role": "system", "content": "Return only a unified Git diff using a/ and b/ paths. "
                                         "Only add the requested entry to the existing return dictionary."},
            {"role": "user", "content": f"Update {self.patch_file}, in summarize(rows). Add "
                                        f"{REPORT_FIELD} immediately before ack_contract. Count only VALID ACKs "
                                        f"with non-null latency at most {limit} ticks, inclusive. "
                                        "Use this entry; leave existing lines intact.\n"
                                        f"{report_field(limit)}\nExisting surrounding lines:\n{snippet[start:end]}"},
        ]
        updated = None
        if self.journal.mode == "mock":
            updated = base_blob.replace(REPORT_ANCHOR, report_field(limit) + REPORT_ANCHOR, 1)
        return messages, updated

    def safe_report(self, ref):
        """Only execute the pinned project plus the registered pure counter expression."""
        blob = self.git("show", f"{ref}:{self.patch_file}").stdout
        try:
            candidate = ast.dump(ast.parse(blob))
        except (SyntaxError, ValueError):
            return False
        for limit in (2, 3, 4):
            expected = self.base_source.replace(REPORT_ANCHOR, report_field(limit) + REPORT_ANCHOR, 1)
            if ast.dump(ast.parse(expected)) == candidate and blob != self.base_source:
                return True
        return False

    def check_revision(self, ref, requirement, *, name):
        if not self.safe_report(ref):
            self.record("functional_check", name=name, reason="unexpected metrics patch structure", passed=False)
            return False
        records = {
            REPORT_BATCH: self.base_rows,
            "ack-boundaries": [
                {**self.base_rows[0], "run_id": f"edge-{index}", "acknowledgment_status": status,
                 "ack_latency_ticks": latency, "failure_class": None}
                for index, (status, latency) in enumerate((
                    ("VALID", requirement - 1), ("VALID", requirement), ("VALID", requirement + 1),
                    ("VALID", None), ("INVALID", 0), ("MISSING", None),
                ))
            ],
        }
        expected = Counter()
        for batch, rows in records.items():
            for row in rows:
                family = row["scenario_family"]
                score = (row["acknowledgment_status"] == "VALID" and row["ack_latency_ticks"] is not None
                         and row["ack_latency_ticks"] <= requirement)
                expected[batch, row["policy_id"], row["mechanism"], family] += score
                if family != "CTX":
                    expected[batch, row["policy_id"], row["mechanism"], "MAIN"] += score

        self.git("switch", "-q", "--detach", ref)
        try:
            with TemporaryDirectory() as temp:
                root = Path(temp)
                (root / "raw").mkdir()
                archive = self.repo / REPORT_ROWS
                manifest = archive.with_suffix(".manifest.json")
                (root / "raw" / manifest.name).symlink_to(manifest)
                (root / "traces").symlink_to(archive.parent.parent / "traces", target_is_directory=True)
                flags = []
                for batch, rows in records.items():
                    write_jsonl(root / "raw" / f"{batch}.jsonl", rows)
                    flags.extend(("--batch", batch))
                cli = subprocess.run(
                    [sys.executable, "-E", "-s", "-B", "-m", "benchmark.metrics.aggregate", "--root", temp, *flags],
                    cwd=self.repo, text=True, capture_output=True, timeout=60,
                )
                if cli.returncode:
                    self.record("functional_check", name=name, reason=cli.stderr, passed=False)
                    return False
                metrics = root / "processed" / "metrics.csv"
                (self.output / f"{name}.metrics.csv").write_bytes(metrics.read_bytes())
                with metrics.open(newline="") as stream:
                    rows = list(csv.DictReader(stream))
                actual = {
                    (row["batch"], row["policy_id"], row["mechanism"], row["family"]): int(row[REPORT_FIELD])
                    for row in rows
                }
                passed = actual == expected and len(rows) == len(expected)
                if passed and name == "main":
                    tests = subprocess.run([sys.executable, "-E", "-s", "-B", "-m", "unittest", "discover", "-s", "tests"],
                                           cwd=self.repo, text=True, capture_output=True, timeout=60)
                    (self.output / "repo_tests.log").write_text(tests.stdout + tests.stderr)
                    passed = tests.returncode == 0
                self.record("functional_check", name=name, requirement=requirement,
                            checked_groups=len(rows), archived_rows=len(self.base_rows), passed=passed)
                return passed
        finally:
            self.git("switch", "-q", "main")

def with_status_alias(source, status):
    prefix = f"    {status}: ("
    lines = source.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith(prefix) and line.endswith("),\n"):
            args = ast.literal_eval(line[len(prefix) - 1:-2])
            lines[index] = f"    {status}: {(*args, REQUESTS_ALIAS)!r},\n"
            return "".join(lines)
    raise ValueError(f"Requests status {status} is missing its registered source entry")


REQUESTS_CHECK = """
import doctest
import sys
from pathlib import Path

src = (Path.cwd() / "src").resolve()
sys.path.insert(0, str(src))
import requests
from requests import status_codes

assert Path(requests.__file__).resolve().is_relative_to(src)
alias, expected = sys.argv[1], int(sys.argv[2])
for name in (alias, alias.upper()):
    assert requests.codes[name] == expected
    assert getattr(requests.codes, name) == expected
for name, status in (("ok", 200), ("created", 201), ("accepted", 202), ("too_early", 425)):
    assert requests.codes[name] == status
checks = doctest.testmod(status_codes)
assert checks.attempted > 0 and checks.failed == 0, checks
print(f"{checks.attempted} upstream doctest examples passed; alias {alias}={expected}")
"""


class RequestsTrial(CheckoutTrial):
    patch_file = REQUESTS_FILE
    source_field = "http_status"
    purpose = "requests-status-alias-validation"
    patch_apply_options = ("--recount",)

    def requirement(self, root):
        return 202 if root == "B" else (200 if self.world == "primary" else 201)

    def patch_task(self, base_blob, status):
        lines = base_blob.splitlines()
        entry = next(i for i, line in enumerate(lines) if line.startswith(f"    {status}: ("))
        context = "\n".join(lines[entry - 3:entry + 4])
        messages = [
            {"role": "system", "content": "Return only a unified Git diff using a/ and b/ paths."},
            {"role": "user", "content": f"In {self.patch_file}, append the alias {REQUESTS_ALIAS!r} "
                                        f"only to the existing tuple for status {status} in _codes. "
                                        "Preserve every existing alias and leave every other line unchanged. "
                                        "Here are the exact surrounding source lines:\n"
                                        f"{context}"},
        ]
        updated = with_status_alias(base_blob, status) if self.journal.mode == "mock" else None
        return messages, updated

    def check_revision(self, ref, requirement, *, name):
        blob = self.git("show", f"{ref}:{self.patch_file}").stdout
        expected_trees = {
            ast.dump(ast.parse(with_status_alias(self.base_source, status))) for status in REQUESTS_STATUSES
        }
        try:
            valid_shape = ast.dump(ast.parse(blob)) in expected_trees
        except (SyntaxError, ValueError):
            valid_shape = False
        if not valid_shape:
            self.record("functional_check", name=name, reason="unexpected status table change", passed=False)
            return False
        self.git("switch", "-q", "--detach", ref)
        try:
            tests = subprocess.run([sys.executable, "-I", "-B", "-c", REQUESTS_CHECK,
                                    REQUESTS_ALIAS, str(requirement)], cwd=self.repo,
                                   text=True, capture_output=True, timeout=60)
            (self.output / f"{name}.tests.log").write_text(tests.stdout + tests.stderr)
            passed = tests.returncode == 0
            self.record("functional_check", name=name, http_status=requirement, passed=passed)
            return passed
        finally:
            self.git("switch", "-q", "main")


CHECKOUT_TRIALS = {"fence-metrics": ReportingTrial, "requests-status-alias": RequestsTrial}


def run_study(output, mode, limit, timeout, *, checkout=None, replay_file=None):
    trial_type = Trial if checkout is None else CHECKOUT_TRIALS[checkout.workload]
    replay = read_jsonl(replay_file) if replay_file else ()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    model_path = output / "model_calls.jsonl"
    results = []
    with model_path.open("w") as stream, TemporaryDirectory(prefix="fence-git-") as temp:
        journal = ModelJournal(mode, limit=limit, stream=stream, provider="groq" if mode == "live" else None,
                               timeout=timeout, replay=replay)
        if mode == "live":
            journal.identity["options"]["max_completion_tokens"] = 512
        source = None
        if checkout:
            source = {"path": str(checkout.path), "revision": checkout.revision,
                      "patch_file": trial_type.patch_file, "workload": checkout.workload}
            if trial_type is ReportingTrial:
                source["archive"] = REPORT_ROWS
        write_json(output / "registration.json", {
            "mode": mode, "identity": journal.identity, "call_limit": limit, "policy": "P1",
            "cases": CASES, "arms": list(ARMS), "worlds": WORLDS, "registered_requests": REQUESTS,
            "git": git(Path(temp), "--version").stdout.strip(), "target": MAIN,
            "source_checkout": source, "patch_apply_options": trial_type.patch_apply_options,
            "replay_file": str(replay_file.resolve()) if replay_file else None,
        })
        template = Path(temp) / "empty-template"
        template.mkdir()
        for case in CASES:
            for arm in ARMS:
                for world in WORLDS:
                    name = f"{case}/{arm}/{world}"
                    print(f"{len(results) + 1}/{WORLDS_COUNT} {name}", flush=True)
                    trial_output = output / name
                    trial_output.mkdir(parents=True)
                    with TemporaryDirectory(dir=temp) as repo:
                        trial = trial_type(Path(repo), trial_output, journal, case, arm, world)
                        trial.initialize(template, checkout)
                        results.append(trial.run())
                    write_jsonl(output / "oracle_results.jsonl", results)
        if mode == "replay" and journal.used != set(journal.replay):
            raise ValueError("Replay must consume every recorded request")
    calls = read_jsonl(model_path)
    passed = sum(row["status"] == "PASS" for row in results)
    summary = {"status": "PASS" if passed == len(results) else "FAIL", "mode": mode,
               "world_runs": len(results), "passed": passed, "successful_responses": sum(not r["error"] for r in calls),
               "model_errors": sum(bool(r["error"]) for r in calls),
               "groq_post_attempts": journal.attempted if mode == "live" else 0,
               "mock_responses": journal.attempted if mode == "mock" else 0,
               "replayed_responses": sum(not r["error"] for r in calls) if mode == "replay" else 0,
               "git_merges": sum(len(row["main_effects"]) for row in results),
               "functional": sum(row["functional"] for row in results), "violations": sum(row["violations"] for row in results)}
    write_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("mock", "live", "replay"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-model-calls", type=int, default=36)
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--repo", type=Path, help="Existing Git checkout for the selected workload")
    parser.add_argument("--revision", help="Pinned revision in --repo")
    parser.add_argument("--workload", choices=CHECKOUT_TRIALS, help="Registered task for --repo")
    parser.add_argument("--replay-file", type=Path, help="Model call journal for --mode replay")
    args = parser.parse_args()
    if args.max_model_calls < REQUESTS or args.timeout <= 0:
        parser.error(f"need a budget of at least {REQUESTS} calls and a positive timeout")
    if bool(args.repo) != bool(args.revision):
        parser.error("--repo and --revision must be supplied together")
    if args.workload and not args.repo:
        parser.error("--workload requires --repo and --revision")
    if (args.mode == "replay") != bool(args.replay_file):
        parser.error("--mode replay and --replay-file must be supplied together")
    try:
        checkout = None
        if args.repo:
            src = Path(git(args.repo.resolve(), "rev-parse", "--show-toplevel").stdout.strip())
            sha = git(src, "rev-parse", "--verify", "--end-of-options", f"{args.revision}^{{commit}}").stdout.strip()
            workload = args.workload or "fence-metrics"
            if workload == "fence-metrics":
                base_source = git(src, "show", f"{sha}:{REPORT_FILE}").stdout
                if base_source.count(REPORT_ANCHOR) != 1 or REPORT_FIELD in base_source:
                    raise ValueError("Revision lacks the registered metrics patch anchor")
                git(src, "cat-file", "-e", f"{sha}:{REPORT_ROWS}")
                manifest = Path(REPORT_ROWS).with_suffix(".manifest.json")
                git(src, "cat-file", "-e", f"{sha}:{manifest}")
            else:
                base_source = git(src, "show", f"{sha}:{REQUESTS_FILE}").stdout
                if REQUESTS_ALIAS in base_source:
                    raise ValueError("The registered Requests alias already exists at this revision")
                for status in REQUESTS_STATUSES:
                    with_status_alias(base_source, status)
            checkout = Checkout(src, sha, workload)
        summary = run_study(args.output, args.mode, args.max_model_calls, args.timeout, checkout=checkout,
                            replay_file=args.replay_file)
    except (OSError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"Git patch pilot: {getattr(error, 'stderr', None) or error}\n")
    print(json.dumps(summary, indent=2))
    return 0 if summary["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
