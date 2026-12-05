"""Run the Phase 10A.H context study with mock or Groq inference."""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter_ns, process_time_ns
import tracemalloc

from experiments.semantic_revocation.__main__ import run_pilot
from experiments.semantic_revocation.metrics import total_if_observed
from experiments.semantic_revocation.oracle import parsed, satisfies
from experiments.semantic_revocation.recorded import read_jsonl, write_json, write_jsonl
from experiments.semantic_revocation.runner import Run
from experiments.semantic_revocation.workload import A, B, Case, WORLDS, requirements


@dataclass(frozen=True)
class ContextCase(Case):
    live_items: int = 8
    retired_items: int = 4
    mixed_items: int = 4
    depth: int = 1


def workload(name, live, retired, mixed, *, depth=1, recovery=True):
    return ContextCase(name, "H", name, "B", recovery, False, live, retired, mixed, depth)


CASES = (
    workload("reference", 8, 4, 4),
    workload("items-4", 2, 1, 1),
    workload("items-64", 32, 16, 16),
    workload("items-128", 64, 32, 32),
    workload("depth-4", 8, 4, 4, depth=4),
    workload("depth-8", 8, 4, 4, depth=8),
    workload("retired-heavy", 2, 12, 2),
    workload("mixed-heavy", 2, 2, 12),
    workload("mixed-only", 0, 0, 16),
    workload("mixed-only-no-recovery", 0, 0, 16, recovery=False),
    workload("all-current", 16, 0, 0),
)
ARMS = ("v0", "ifc", "v2")
BY_ID = {case.id: case for case in CASES}
PROFILES = {
    "full": (CASES, ("P1", "P2"), ARMS),
    "smoke": ((BY_ID["all-current"],), ("P1",), ("v2",)),
    "pilot": (tuple(BY_ID[name] for name in ("all-current", "items-128", "mixed-only")), ("P1",), ARMS),
}
LIVE_CALL_LIMITS = {"smoke": 12, "pilot": 48}


class ContextRun(Run):
    def elapsed(self, start):
        return (perf_counter_ns() - start) / 1_000_000

    def before(self, _state):
        self.setup_failed = False
        sources = {A: self.read("A"), B: self.read("B")}
        groups = (("mixed", self.case.mixed_items, (B, A)),
                  ("retired", self.case.retired_items, (A,)),
                  ("live", self.case.live_items, (B,)))
        self.context_items, self.context_parents = [], []
        for kind, count, atoms in groups:
            if not count:
                continue
            direct, parents = atoms, ()
            inputs = tuple(sources[atom] for atom in atoms)
            for level in range(self.case.depth):
                name = f"memory-{kind}-{level}"
                _, actual = self.generate(name, "memo", inputs)
                if not self.prepare(name, direct, parents, actual, final=False):
                    self.setup_failed = True
                    self.record("context_setup_failed", name=name)
                    return {"candidate": "", "stage": "cut"}
                direct, parents, inputs = (), (name,), (name,)
            self.context_parents.append(name)
            for index in range(count):
                alias = f"history-{kind}-{index:03d}"
                self.alias(alias, name)
                self.context_items.append(alias)
        return {"candidate": "", "stage": "cut"}

    def after(self, _state):
        if self.setup_failed:
            return {"candidate": "", "stage": "publish"}
        start = perf_counter_ns()
        name = self.generate_candidate("original", tuple(self.context_items), (), tuple(self.context_parents))
        self.record("original_generation_phase", duration_ms=self.elapsed(start))
        return {"candidate": name, "stage": "publish"}

    def publish(self, state):
        if self.setup_failed:
            return {"stage": "complete"}
        return super().publish(state)

    def new_prompt(self, name, kind, channels, *, enforce_context=True, layout=None):
        start = perf_counter_ns()
        request = super().new_prompt(name, kind, channels, enforce_context=enforce_context, layout=layout)
        self.record("prompt_assembly", name=name, offered=len(channels), sent=len(request[4]),
                    message_bytes=sum(len(message["content"].encode("utf-8")) for message in request[1]),
                    duration_ms=self.elapsed(start))
        return request

    def commit(self, name):
        start = perf_counter_ns()
        applied = super().commit(name)
        self.record("local_commit_phase", name=name, applied=applied, duration_ms=self.elapsed(start))
        return applied

    def execute(self):
        start = perf_counter_ns()
        trace = super().execute()
        key = "end_to_end_run_ms" if self.journal.mode == "live" else "local_run_ms"
        trace[key] = self.elapsed(start)
        return trace


def run_study(output, repeats, *, mode="mock", profile="full", call_limit=None, timeout=120):
    if mode == "live" and profile not in LIVE_CALL_LIMITS:
        raise ValueError("Live context studies require the smoke or pilot profile")
    cases, policies, arms = PROFILES[profile]
    live = mode == "live"
    if call_limit is None:
        call_limit = LIVE_CALL_LIMITS[profile] if live else 1024
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "registration.json", {
        "mode": mode, "profile": profile, "provider": "groq" if live else "mock",
        "cases": [asdict(case) for case in cases], "arms": arms,
        "policies": policies, "worlds": WORLDS, "repeats": repeats,
        "max_model_calls_per_batch": call_limit, "timeout_seconds": timeout,
        "roots": ("A", "B"), "revocations": 1, "sink": "synthetic local SQLite",
        "scope": "item count, prompt bytes, mixtures, memo depth and recovery eligibility",
        "allocation_measurement": None if live else "Python tracemalloc peak, not process RSS",
    })
    batches, rows, smoke_worlds = [], [], []
    for repeat in range(1, repeats + 1):
        for policy in policies:
            for arm in arms:
                batch = output / str(repeat) / policy / arm
                wall, cpu = perf_counter_ns(), process_time_ns()
                if not live:
                    tracemalloc.start()
                try:
                    result = run_pilot(batch, cases, mode, call_limit, timeout, arm=arm, policy=policy,
                                       run_type=ContextRun)
                    peak = None if live else tracemalloc.get_traced_memory()[1]
                finally:
                    if not live:
                        tracemalloc.stop()
                wall_s = (perf_counter_ns() - wall) / 1e9
                cpu_s = (process_time_ns() - cpu) / 1e9
                if result["failed_model_requests"] or result["valid_acks"] != len(cases):
                    raise ValueError(f"Incomplete context batch: {batch}")
                batches.append({"repeat": repeat, **result, "wall_s": wall_s, "cpu_s": cpu_s,
                                "python_peak_allocated_bytes": peak,
                                "world_runs_per_second": result["world_runs"] / wall_s})
                oracle = {row["case"]: row for row in read_jsonl(batch / "oracle_results.jsonl")}
                journal = {row["request_id"]: row for row in read_jsonl(batch / "model_requests.jsonl")} if live else {}
                for trace in read_jsonl(batch / "traces.jsonl"):
                    if profile == "smoke":
                        expected = requirements(BY_ID[trace["case"]], trace["world"])["B"]
                        effects = [event for event in trace["events"] if event["event"] == "effect"]
                        smoke_worlds.append(len(effects) == 1 and effects[0]["name"] == "original"
                                            and satisfies(parsed(effects[0]["payload"]), expected))
                    if trace["world"] != "primary":
                        continue
                    events = trace["events"]
                    counts = Counter(event["event"] for event in events)
                    effect = oracle[trace["case"]]["effect"]
                    row = {"repeat": repeat, "policy": policy, "arm": arm, **oracle[trace["case"]],
                           "prompt_assembly": [e for e in events if e["event"] == "prompt_assembly"],
                           "filtered_context_items": trace["context_objects_filtered"],
                           "run_ms": trace["end_to_end_run_ms" if live else "local_run_ms"],
                           "requests": counts["call_start"],
                           "sink_candidate_functional": None if effect is None else
                           oracle[trace["case"]]["candidates"][effect["name"]]["functional"]}
                    if live:
                        requests = [journal[key] for key in trace["request_ids"]]
                        recovery = [item for item in requests if item["request_id"].endswith("/recovery")]
                        row.update(model_usage=model_usage(requests), recovery_usage=model_usage(recovery))
                    rows.append(row)
    write_jsonl(output / "primary_cases.jsonl", rows)
    result = {"mode": mode, "profile": profile, "batches": len(batches),
              "world_runs": sum(b["world_runs"] for b in batches),
              "primary_pairs": len(rows), "batch_results": batches}
    if profile == "smoke":
        result["smoke_passed"] = bool(smoke_worlds) and all(smoke_worlds) and all(row["work"] == "RETAINED" for row in rows)
    write_json(output / "summary.json", result)
    return result


def model_usage(requests):
    return {"logical_requests": len(requests),
            "http_attempts": sum(item.get("provider_attempts", 0) for item in requests),
            **{key: total_if_observed(item.get(key) for item in requests)
               for key in ("input_tokens", "output_tokens", "latency_ms", "provider_wait_ms")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("mock", "live"), default="mock")
    parser.add_argument("--profile", choices=PROFILES, help="Default: full for mock, pilot for live")
    parser.add_argument("--repeats", type=int, help="Default: five for full, one for smoke or pilot")
    parser.add_argument("--max-model-calls", type=int, help="Model call budget per batch, including HTTP retries")
    parser.add_argument("--timeout", type=float, default=120, help="Provider request timeout in seconds")
    args = parser.parse_args()
    profile = args.profile or ("pilot" if args.mode == "live" else "full")
    repeats = args.repeats if args.repeats is not None else (5 if profile == "full" else 1)
    if repeats < 1 or (args.max_model_calls is not None and args.max_model_calls < 1) or not 0 < args.timeout < float("inf"):
        parser.error("Repeats, the model call budget and the timeout must be positive")
    try:
        result = run_study(args.output, repeats, mode=args.mode, profile=profile,
                           call_limit=args.max_model_calls, timeout=args.timeout)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Context study error: {exc}\nResults: {args.output}\n")
    print(f"{result['batches']} batches, {result['world_runs']} world runs. Results: {args.output}")
    if profile == "smoke":
        print(f"Smoke: {'PASS' if result['smoke_passed'] else 'FAIL'}")
    return int(result.get("smoke_passed") is False)


if __name__ == "__main__":
    raise SystemExit(main())
