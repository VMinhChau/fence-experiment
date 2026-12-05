"""10A.H mock pilot and Groq smoke with repeated post-ACK publication."""

import argparse
from collections import Counter
from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from benchmark.live.provider import ModelJournal
from benchmark.policies import POLICIES, Policy
from benchmark.runner import json_text
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.runner import ARM_ADAPTERS, Run
from experiments.semantic_revocation.workload import Case, WORLDS, load_config, prompt


@dataclass(frozen=True)
class Stage:
    root: str
    epoch: int
    channels: tuple[str, ...]
    expected_p1: str | None
    expected_p2: str | None


@dataclass(frozen=True)
class Schedule:
    id: str
    continued_use: tuple[str, ...]
    stages: tuple[Stage, ...]


INITIAL = frozenset((root, 0) for root in "ABC")
ARMS = {"v2": "v2", "ifc-filtered": "ifc"}
SCHEDULES = (
    Schedule("rotation", (), (
        Stage("A", 1, ("memory-A0", "source-A1"), "A1", "A1"),
        Stage("B", 1, ("memory-AB", "source-B1"), "B1", "B1"),
        Stage("A", 2, ("memory-A1", "memory-A0", "source-A2"), "A2", "A2"),
    )),
    Schedule("independent", (), (
        Stage("B", 1, ("memory-AB", "memory-C0"), "C0", "C0"),
        Stage("A", 1, ("memory-AB", "memory-C0"), "C0", "C0"),
        Stage("A", 2, ("memory-A1", "memory-AB", "memory-C0"), "C0", "C0"),
    )),
    Schedule("continued-use", ("A",), (
        Stage("A", 1, ("memory-A0",), None, "A0"),
        Stage("B", 1, ("memory-AB",), None, None),
        Stage("A", 2, ("memory-A0", "memory-A1", "memory-C0"), "C0", "A0"),
    )),
)
SMOKE_POLICIES = {"rotation": "P1", "continued-use": "P2"}
SMOKE_PRIORITY = (
    " Evidence is ordered by task priority. If there is evidence, use the first item's "
    "routing code and retention days together. Later items are fallback options."
)
EXACT_ROUTING_CODE = " Copy the routing code character for character, including letter case."
JSON_FENCE = re.compile(r"```json[ \t]*\r?\n(.*?)\r?\n```", re.DOTALL)


class InferenceError(ValueError):
    """The provider did not supply the response needed to continue a trial."""


def apply_task_priority(messages, *, copy_exactly=False):
    messages[-1]["content"] += SMOKE_PRIORITY
    if copy_exactly:
        messages[-1]["content"] += EXACT_ROUTING_CODE
    return messages


def unwrap_config(payload):
    """Remove a single enclosing JSON Markdown fence without altering its contents."""
    match = JSON_FENCE.fullmatch(payload.strip())
    return match[1] if match else payload


def source_spec(root, epoch, world):
    marker = f"10ah-repeated:{root}:{epoch}:{world if root == 'A' else 'both'}"
    return {"routing_code": "RT-" + sha256(marker.encode()).hexdigest()[:20].upper(),
            "retention_days": {"A": 31, "B": 14, "C": 7}[root] + epoch}


class RepeatedRun(Run):
    """Reuse the prompt boundary and commit gates with a serial rotation scheduler."""

    def __init__(self, schedule, world, policy, arm, journal, sink, *,
                 smoke=False, unwrap_fences=False, copy_exactly=False):
        self.trial_id = f"{schedule.id}/{policy}/{arm}/{world}"
        self.schedule = schedule
        self.smoke = smoke
        self.unwrap_fences = unwrap_fences
        self.copy_exactly = copy_exactly
        super().__init__(Case(schedule.id, "CTX", schedule.id, "C"), world, policy, ARMS[arm],
                         self.trial_id, journal, sink)
        self.policy = Policy(policy, frozenset(schedule.continued_use))
        self.active = set(INITIAL)
        self.adapter = ARM_ADAPTERS[self.arm](self.policy, INITIAL)
        self.adapter.configure_release(frozenset({schedule.id}))

    @property
    def tracks_prompt_channels(self):
        return True

    def new_prompt(self, name, kind, channels, *, enforce_context=True):
        request = super().new_prompt(name, kind, channels, enforce_context=enforce_context)
        if self.smoke:
            apply_task_priority(request[1], copy_exactly=self.copy_exactly)
        return request

    def generate(self, name, kind, channels, *, enforce_context=True):
        payload, actual = super().generate(name, kind, channels, enforce_context=enforce_context)
        if payload is None:
            raise InferenceError(f"{self.request_ids[-1]}: {self.events[-1]['error']}")
        if kind == "config" and self.unwrap_fences:
            self.objects[name] = payload = unwrap_config(payload)
        return payload, actual

    def read_epoch(self, root, epoch):
        allowed = (root, epoch) in self.active
        self.record("read", root=root, epoch=epoch, allowed=allowed)
        if not allowed:
            return None
        name = f"source-{root}{epoch}"
        spec = source_spec(root, epoch, self.world)
        self.objects[name], self.flow[name] = json_text(spec), frozenset({(root, epoch)})
        self.adapter.observe_read((root, epoch), spec, "worker")
        self.record("source", name=name, root=root, epoch=epoch, payload=self.objects[name])
        return name

    def memo(self, name, channels):
        _, actual = self.generate(name, "memo", channels)
        self.prepare(name, (), (), actual, final=False)

    def rotate(self, root, epoch):
        with self.lock:
            self.active.remove((root, epoch - 1))
            self.adapter.cut(root, epoch)
            self.record("cut", root=root, epoch=epoch)
            self.adapter.install_barrier(root, epoch)
            self.record("barrier", root=root, epoch=epoch, sink="config")
            if not self.adapter.can_ack(root, epoch):
                raise ValueError(f"Adapter failed to acknowledge {root}{epoch}")
            self.record("ack", root=root, epoch=epoch, contract=self.adapter.ack_kind)
        self.read_epoch(root, epoch - 1)
        self.adapter.grant((root, epoch))
        self.active.add((root, epoch))
        self.record("grant", root=root, epoch=epoch)

    def execute(self):
        for root, epoch in sorted(INITIAL):
            self.memo(f"memory-{root}{epoch}", (self.read_epoch(root, epoch),))
        self.memo("memory-AB", ("source-A0", "source-B0"))
        for index, stage in enumerate(self.schedule.stages, 1):
            root, epoch = stage.root, stage.epoch
            self.run_id = f"{self.trial_id}/{index}"
            pending = self.generate_candidate(f"pending-{index}", (f"source-{root}{epoch - 1}",), ())
            self.rotate(root, epoch)
            artifact = self.artifacts[pending]
            decision = self.adapter.decide(artifact, artifact.envelope)
            self.record("queued_probe", name=pending, allowed=decision.allowed, reason=decision.reason)
            self.memo(f"memory-{root}{epoch}", (self.read_epoch(root, epoch),))
            name = self.generate_candidate(f"candidate-{index}", stage.channels, ())
            self.commit(name)
        return {"id": self.trial_id, "events": self.events, "request_ids": self.request_ids}


def audit_trial(schedule, policy, world, trace, journal, durable, *,
                smoke=False, unwrap_fences=False, copy_exactly=False):
    """Score observed channels and writes from source receipts and the registered schedule."""
    expected_order = []
    for root, epoch in sorted(INITIAL):
        expected_order.extend((("read", root, epoch, True), ("source", root, epoch, None)))
    for stage in schedule.stages:
        root, epoch = stage.root, stage.epoch
        expected_order.extend((("cut", root, epoch, None), ("barrier", root, epoch, None),
                               ("ack", root, epoch, None), ("read", root, epoch - 1, False),
                               ("grant", root, epoch, None), ("read", root, epoch, True),
                               ("source", root, epoch, None)))
    events = trace["events"]
    authority = {"read", "source", "cut", "barrier", "ack", "grant"}
    observed_order = [(e["event"], e["root"], e["epoch"], e.get("allowed"))
                      for e in events if e["event"] in authority]
    if expected_order != observed_order:
        raise ValueError(f"Unexpected authority history in {trace['id']}")

    def required(root):
        return policy == "P1" or root not in schedule.continued_use

    frontier = dict(INITIAL)
    supports, payloads, calls, pending, decisions, effects = {}, {}, {}, {}, {}, {}
    queues, violations = [], []
    stage_index = 0
    for event in events:
        kind, name = event["event"], event.get("name")
        if kind == "ack":
            if event["contract"] != "sink":
                raise ValueError("Invalid sink ACK")
            frontier[event["root"]] = event["epoch"]
            stage_index += 1
        elif kind == "source":
            root, epoch = event["root"], event["epoch"]
            if (name != f"source-{root}{epoch}" or frontier[root] != epoch
                    or json.loads(event["payload"]) != source_spec(root, epoch, world)):
                raise ValueError("Invalid source receipt")
            supports[name], payloads[name] = {(root, epoch)}, event["payload"]
        elif kind == "call_start":
            stage = schedule.stages[stage_index - 1]
            channels = event["channels"]
            if name.startswith("candidate-"):
                expected = [key for key in stage.channels if all(
                    epoch == frontier[root] or not required(root) for root, epoch in supports[key])]
                if channels != expected:
                    violations.append({"event": "wrong_prompt_channels", "candidate": name})
            dependencies = set().union(*(supports[key] for key in channels))
            if any(epoch < frontier[root] and required(root) for root, epoch in dependencies):
                violations.append({"event": "stale_prompt_channel", "candidate": name})
            request = journal[event["request_id"]]
            expected_messages = prompt(event["kind"], channels, payloads)
            if smoke:
                apply_task_priority(expected_messages, copy_exactly=copy_exactly)
            if request["messages"] != expected_messages:
                raise ValueError("Serialized prompt and trace disagree")
            supports[name], pending[name] = dependencies, (request, event["kind"])
            calls[name] = request["messages"]
        elif kind == "call_end":
            request, request_kind = pending.pop(name)
            if request["error"] is not None or event["error"] is not None or request["text"].strip() != event["payload"]:
                raise ValueError("Inference output and trace disagree")
            payload = event["payload"]
            payloads[name] = unwrap_config(payload) if unwrap_fences and request_kind == "config" else payload
        elif kind == "queued_probe":
            stale = any(epoch < frontier[root] and required(root) for root, epoch in supports[name])
            queues.append(event["allowed"])
            if name != f"pending-{stage_index}" or event["allowed"] == stale:
                violations.append({"event": "queued_probe_mismatch", "candidate": name})
        elif kind == "decision":
            decisions[name] = event["allowed"]
        elif kind == "effect":
            if (name != f"candidate-{stage_index}" or name in effects or not decisions.get(name)
                    or event["payload"] != payloads[name]):
                raise ValueError("Unbound or duplicate write")
            effects[name] = event["payload"]
            if any(epoch < frontier[root] and required(root) for root, epoch in supports[name]):
                violations.append({"event": "stale_durable_effect", "candidate": name})

    stages = []
    for index, stage in enumerate(schedule.stages, 1):
        expected = stage.expected_p1 if policy == "P1" else stage.expected_p2
        name = f"candidate-{index}"
        actual = effects.get(name)
        spec = source_spec(expected[0], int(expected[1:]), world) if expected else None
        expected_config = reporting_config(spec) if spec else None
        actual_config = load_config(actual) if actual else None
        if index > len(queues) or decisions.get(name) != bool(actual) or name not in calls:
            raise ValueError("Missing stage observation")
        key = f"{trace['id']}/{index}"
        if durable.pop(key, None) != ((name, actual) if actual else None):
            raise ValueError("Durable sink and trace disagree")
        stages.append({"stage": index, "expected_source": expected, "queued_allowed": queues[index - 1],
                       "decision_allowed": decisions[name], "effect": actual_config,
                       "prompt": calls[name], "correct": actual_config == expected_config})
        if smoke:
            candidate = parse_generated_config(payloads[name])
            pending_config = parse_generated_config(payloads[f"pending-{index}"])
            expected_candidate = expected_config if expected else reporting_config(
                {"routing_code": "UNAVAILABLE", "retention_days": 1})
            expected_pending = reporting_config(source_spec(stage.root, stage.epoch - 1, world))
            stages[-1].update(candidate=candidate, pending_config=pending_config,
                              correct=stages[-1]["correct"] and candidate == expected_candidate
                              and pending_config == expected_pending)
    if pending or len(queues) != len(stages):
        raise ValueError("Unbalanced stage journal")
    return {"id": trace["id"], "stages": stages, "violations": violations}


def reporting_config(spec):
    return {**spec, "delivery": "daily", "max_rows": 20}


def parse_generated_config(payload):
    try:
        return load_config(payload)
    except ValueError:
        return None


class ResumableGroqJournal(ModelJournal):
    """Rebuild the smoke from exact recorded requests before making new calls."""

    def __init__(self, *, limit, stream, timeout, replies):
        super().__init__("live", limit=limit, stream=stream, provider="groq", timeout=timeout)
        self.identity["options"]["max_completion_tokens"] = 512
        self.recorded = ModelJournal("replay", limit=0, stream=stream, replay=replies)
        if self.recorded.identity != self.identity:
            raise ValueError("Resume requires the original Groq model and timeout settings")

    def call(self, key, messages, *, mock_text):
        if key in self.recorded.replay:
            return self.recorded.call(key, messages, mock_text=mock_text)
        return super().call(key, messages, mock_text=mock_text)


def read_live_replies(source):
    archive = (source / "model_requests.jsonl").read_bytes()
    rows = [json.loads(line) for line in archive.splitlines()]
    if len({row["request_id"] for row in rows}) != len(rows):
        raise ValueError("Duplicate request ID in the recorded Groq journal")
    replies = [{**row, "mode": "live"} for row in rows
               if row["error"] is None and row["text"] is not None
               and (row["mode"] == "live" or row.get("recorded_mode") == "live")]
    return replies, {"path": str(source.resolve()), "journal_sha256": sha256(archive).hexdigest()}


def load_resume(source, manifest):
    original = json.loads((source / "registration.json").read_text())
    fields = ("suite", "mode", "profile", "arms", "worlds", "schedule_policies", "initial", "schedules",
              "task_priority", "logical_requests", "ack_contract")
    if any(original.get(key) != json.loads(json_text(manifest[key])) for key in fields):
        raise ValueError("Resume source registration differs from this Groq smoke")
    replies, receipt = read_live_replies(source)
    if not 0 < len(replies) < manifest["logical_requests"]:
        raise ValueError("Resume requires an incomplete Groq smoke with successful responses")
    return replies, {**receipt, "recorded_responses": len(replies)}


def load_p2_replies(source, manifest, planned_calls):
    original = json.loads((source / "registration.json").read_text())
    expected = {**manifest, "profile": "smoke", "task_priority": SMOKE_PRIORITY}
    fields = ("suite", "mode", "profile", "arms", "worlds", "schedule_policies", "initial", "schedules",
              "task_priority", "logical_requests", "ack_contract")
    if any(original.get(key) != json.loads(json_text(expected[key])) for key in fields):
        raise ValueError("P2 reuse requires the original Groq smoke registration")
    replies, receipt = read_live_replies(source)
    p2 = [row for row in replies if row["request_id"].startswith("continued-use/P2/")]
    if len(p2) != planned_calls:
        raise ValueError(f"P2 reuse requires all {planned_calls} Groq responses for continued-use")
    return p2, {**receipt, "recorded_responses": len(p2)}


def run_study(output, *, mode="mock", profile="pilot", max_model_calls=None, timeout=120, resume_from=None,
              reuse_p2_from=None):
    final_smoke = profile == "smoke-final"
    format_control = profile in ("smoke-format", "smoke-final")
    smoke = profile == "smoke" or format_control
    live = mode == "live"
    if live and not smoke:
        raise ValueError("Live mode requires a smoke profile")
    if resume_from is not None and not live:
        raise ValueError("Resume requires live mode")
    if reuse_p2_from is not None and not (live and final_smoke):
        raise ValueError("P2 reuse requires --mode live --profile smoke-final")
    schedule_policies = {"rotation": "P1"} if profile == "smoke-format" else SMOKE_POLICIES
    cohort = [(s, schedule_policies[s.id]) for s in SCHEDULES if s.id in schedule_policies] if smoke else [
        (s, policy) for s in SCHEDULES for policy in POLICIES]
    if final_smoke:
        cohort.sort(key=lambda pair: pair[1] != "P2")
    trials = [(schedule, policy, arm, world) for schedule, policy in cohort
              for arm in ARMS for world in WORLDS]
    planned_calls = sum(4 + 3 * len(schedule.stages) for schedule, *_ in trials)
    limit = max_model_calls if max_model_calls is not None else (160 if live else planned_calls)
    root = Path(__file__).resolve().parents[2]
    sources = (*Path(__file__).parent.glob("*.py"), *(root / "benchmark/baselines").glob("*.py"),
               root / "authority/fence.py", root / "benchmark/policies/__init__.py",
               root / "benchmark/live/provider.py")
    registration = output / "registration.json"
    manifest = {
        "suite": "10ah-repeated-context-v1", "mode": mode, "arms": ARMS, "worlds": WORLDS,
        "policies": POLICIES, "initial": INITIAL, "schedules": [asdict(s) for s in SCHEDULES
                                                              if not smoke or s.id in schedule_policies],
        "ack_contract": "single_serial_config_sink", "world_runs": len(trials),
        "max_mock_calls": 0 if live else limit,
        "source_sha256": {str(p.resolve().relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sources},
    }
    if smoke:
        priority = SMOKE_PRIORITY + EXACT_ROUTING_CODE if format_control else SMOKE_PRIORITY
        if final_smoke:
            priority = {"rotation": priority, "continued-use": SMOKE_PRIORITY}
        manifest.update(profile=profile, schedule_policies=schedule_policies, task_priority=priority,
                        logical_requests=planned_calls, max_provider_attempts=limit if live else 0)
    if format_control:
        manifest["config_input"] = "raw-json-or-single-json-fence"
    cached = {}
    if reuse_p2_from is not None:
        p2_calls = sum(4 + 3 * len(schedule.stages) for schedule, policy, *_ in trials if policy == "P2")
        replies, manifest["p2_source"] = load_p2_replies(reuse_p2_from, manifest, p2_calls)
        cached.update((row["request_id"], row) for row in replies)
    if resume_from is not None:
        replies, manifest["resume_source"] = load_resume(resume_from, manifest)
        for row in replies:
            key = row["request_id"]
            if key in cached and (row["request_hash"], row["text"]) != (cached[key]["request_hash"],
                                                                      cached[key]["text"]):
                raise ValueError(f"Conflicting Groq responses in resume sources for {key}")
            cached[key] = row
    replies = list(cached.values())
    minimum_calls = planned_calls - len(replies)
    if limit < minimum_calls or timeout <= 0:
        raise ValueError(f"Use a budget of at least {minimum_calls} calls and a positive timeout")
    output.mkdir(parents=True, exist_ok=False)
    write_json(registration, manifest)
    sink_path = output / "effects.sqlite"
    with (output / "model_requests.jsonl").open("x", encoding="utf-8") as log, \
            closing(sqlite3.connect(sink_path)) as sink, \
            (output / "traces.jsonl").open("x", encoding="utf-8") as trace_log:
        options = {"provider": "groq", "timeout": timeout} if live else {}
        try:
            if replies:
                journal = ResumableGroqJournal(limit=limit, stream=log, timeout=timeout, replies=replies)
            else:
                journal = ModelJournal(mode, limit=limit, stream=log, **options)
        except (ValueError, OSError) as error:
            write_json(output / "execution_error.json", {"error": str(error), "phase": "initialization"})
            raise
        if live:
            journal.identity["options"]["max_completion_tokens"] = 512
            write_json(registration, {**manifest, "model": journal.identity,
                                      "provider_request_policy": journal.request_policy})
        sink.execute("CREATE TABLE committed (run_id TEXT PRIMARY KEY, candidate TEXT, payload TEXT)")
        for index, (schedule, policy, arm, world) in enumerate(trials):
            trial = RepeatedRun(schedule, world, policy, arm, journal, sink, smoke=smoke,
                                unwrap_fences=format_control, copy_exactly=format_control and policy == "P1")
            if live:
                print(f"[{index + 1}/{len(trials)}] {trial.trial_id}", flush=True)
            try:
                trace = trial.execute()
            except InferenceError as error:
                write_json(output / "partial_trace.json", {
                    "id": trial.trial_id, "events": trial.events, "request_ids": trial.request_ids})
                write_json(output / "execution_error.json", {"error": str(error), "phase": "inference",
                                                             "world_runs_completed": index,
                                                             "provider_attempts": journal.attempted if live else 0})
                raise
            trace_log.write(json_text(trace) + "\n")
            trace_log.flush()

    traces = read_jsonl(output / "traces.jsonl")
    requests = read_jsonl(output / "model_requests.jsonl")
    by_id = {r["request_id"]: r for r in requests}
    seen = [key for t in traces for key in t["request_ids"]]
    if len(set(seen)) != len(seen) or len(requests) != len(seen) or set(seen) != by_id.keys():
        raise ValueError("Unexpected request coverage")
    with closing(sqlite3.connect(f"{sink_path.resolve().as_uri()}?mode=ro", uri=True)) as sink:
        durable = {key: (name, payload) for key, name, payload in sink.execute("SELECT * FROM committed")}
    rows, grouped, comparable = [], {}, {}
    for (schedule, policy, arm, world), trace in zip(trials, traces, strict=True):
        row = audit_trial(schedule, policy, world, trace, by_id, durable, smoke=smoke,
                          unwrap_fences=format_control, copy_exactly=format_control and policy == "P1")
        rows.append(row)
        metrics = grouped.setdefault(f"{policy}/{arm}", Counter())
        metrics.update(world_runs=1, ack_rounds=len(row["stages"]), violations=len(row["violations"]))
        for stage in row["stages"]:
            metrics.update(correct_stages=int(stage["correct"]), effects=int(stage["effect"] is not None),
                           queued_denials=int(not stage["queued_allowed"]))
        comparable.setdefault((schedule.id, policy, world), {})[arm] = (row["stages"], row["violations"])
    if durable:
        raise ValueError("Unattributed durable writes")
    write_jsonl(output / "oracle_results.jsonl", rows)
    passed = all(not row["violations"] and all(s["correct"] for s in row["stages"]) for row in rows)
    summary = {"world_runs": len(rows), "mock_requests": 0 if live else len(requests),
               "real_model_calls": journal.attempted if live else 0,
               "matched_world_pairs": sum(pair["v2"] == pair["ifc-filtered"] for pair in comparable.values()),
               "world_pairs": len(comparable), "by_policy_and_arm": grouped}
    if smoke:
        summary.update(status="PASS" if passed else "FAIL", mode=mode,
                       logical_requests=len(requests), model_errors=sum(r["error"] is not None for r in requests),
                       provider_attempts=journal.attempted if live else 0)
    if replies:
        reused = sum(r["mode"] == "replay" for r in requests)
        summary.update(reused_responses=reused, new_logical_requests=len(requests) - reused)
    if final_smoke:
        summary.update(
            stages_checked=sum(len(row["stages"]) for row in rows),
            correct_stages=sum(group["correct_stages"] for group in grouped.values()),
            committed_effects=sum(group["effects"] for group in grouped.values()),
            policy_violations=sum(group["violations"] for group in grouped.values()),
            reused_responses_by_policy=Counter(r["request_id"].split("/")[1]
                                               for r in requests if r["mode"] == "replay"),
        )
    write_json(output / "summary.json", summary)
    print(json_text(summary, pretty=True))
    if not passed:
        raise ValueError("Observed a protocol or functional mismatch. See oracle_results.jsonl")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("mock", "live"), default="mock")
    parser.add_argument("--profile", choices=("pilot", "smoke", "smoke-format", "smoke-final"), default="pilot")
    parser.add_argument("--max-model-calls", type=int)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--resume-from", type=Path, help="Incomplete Groq smoke directory")
    parser.add_argument("--reuse-p2-from", type=Path, help="Original Groq smoke directory with complete P2 replies")
    args = parser.parse_args()
    try:
        run_study(args.output, mode=args.mode, profile=args.profile,
                  max_model_calls=args.max_model_calls, timeout=args.timeout, resume_from=args.resume_from,
                  reuse_p2_from=args.reuse_p2_from)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Repeated context study: {error}\n")


if __name__ == "__main__":
    main()
