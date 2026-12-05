"""Run a single fresh synthetic benchmark instance."""
import dataclasses
import json

from benchmark.baselines import ADAPTER_PROFILES, DEFAULT_PROFILE
from benchmark.oracle import assess
from benchmark.policies import Policy
from benchmark.scenarios import INITIAL, INTERLEAVINGS, manifest_for
from benchmark.scheduler import execute


def serialize(value):
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    raise TypeError(f"unexpected trace value {type(value).__name__}")


def json_text(value, *, pretty=False):
    return json.dumps(value, default=serialize, sort_keys=True, indent=2 if pretty else None)


def run_key(plan, seed, mechanism, policy_id, repetition=None):
    key = f"{policy_id}-{plan.scenario}-{seed}-{mechanism}"
    return f"{key}-rep{repetition}" if repetition is not None else key


def run_one(plan, seed, mechanism, policy_id, *, profile=DEFAULT_PROFILE, executor=execute,
            repetition=None, gold=None):
    adapter_class = ADAPTER_PROFILES[profile][mechanism]
    policy = Policy(policy_id, frozenset({"A"}) if plan.continued_use else frozenset())
    adapter = adapter_class(policy, INITIAL)
    manifest = manifest_for(plan.scenario) if gold is None else gold
    family = plan.scenario.split("-")[0]
    key = run_key(plan, seed, mechanism, policy_id, repetition)
    assumption = {
        "none": "IN_SCOPE", "copy": "UNREGISTERED_CONTEXT", "opaque": "UNKNOWN_CONTEXT",
    }[plan.context]
    record = {
        "run_id": key, "scenario_id": plan.scenario, "scenario_family": family,
        "repository_id": "synthetic-release-ledger", "mechanism": mechanism,
        "mechanism_version": adapter.version, "baseline_fidelity": adapter.fidelity,
        "policy_id": policy_id, "scheduler_seed": seed, "assumption_status": assumption,
        "acknowledgment_status": "UNOBSERVED", "acknowledgment_time": None,
        "acknowledgment_contract": adapter.ack_kind, "ack_latency_ticks": None,
        "commit_time": None, "expected_outcome": None, "actual_outcome": None,
        "oracle_verdict": "ERROR", "violation": None, "valid_work_preserved": 0,
        "recoverable_work": 0, "retained_work": 0, "regenerated_work": 0,
        "unnecessary_invalidation": 0, "recovery_cost": {"attempts": 0, "source_reads": 0},
        "token_usage": {"input": 0, "output": 0}, "model_calls": 0,
        "effect_count": 0, "functional_errors": 0, "commit_attempts": 0,
        "post_ack_attempts": 0, "stale_cache_reuse": None, "blocked_time": None,
        "throughput": None, "commit_overhead": None,
        "failure_class": None, "error_message": None,
    }
    trace = {
        "run_id": key, "plan": plan, "policy": policy, "gold": manifest,
        "schedule": INTERLEAVINGS[seed], "mechanism": mechanism,
        "mechanism_version": adapter.version, "baseline_fidelity": adapter.fidelity,
    }
    service = None
    try:
        service = executor(plan, seed, adapter)
        trace.update(ledger=service.ledger, mechanism_events=service.runtime)
        trace.update(adapter.trace_evidence(plan.root, 1))
        result = assess(manifest, policy_id, service.ledger,
                        require_terminal_channel=adapter.ack_kind == "quiescence" and profile != "v1")
        trace["oracle"] = result
        decisions = [row for row in service.runtime if row["kind"] == "decision"]
        ack = next((row for row in service.ledger if row["seq"] == result.ack_time), None)
        request = next(row for row in service.ledger if row["kind"] == "request")
        record.update(
            acknowledgment_status=result.ack_status,
            acknowledgment_time=result.ack_time,
            ack_latency_ticks=ack["tick"] - request["tick"] if ack else None,
            commit_time=result.effects[0]["seq"] if result.effects else None,
            expected_outcome={
                "recoverable_units": result.recoverable,
                "post_ack_retired_dependency": "WITHHOLD_OR_RECOVER",
                "unknown_pending_lineage": plan.context == "opaque",
            },
            actual_outcome={
                "effects": result.effects,
                "retained_units": result.retained,
                "regenerated_units": result.regenerated,
                "lost_eligible_units": result.unnecessary_invalidation,
            },
            oracle_verdict=result.verdict,
            violation=result.violation,
            valid_work_preserved=len(result.retained) + len(result.regenerated),
            recoverable_work=len(result.recoverable),
            retained_work=len(result.retained),
            regenerated_work=len(result.regenerated),
            unnecessary_invalidation=len(result.unnecessary_invalidation),
            recovery_cost={"attempts": service.replay_attempts, "source_reads": service.replay_reads},
            effect_count=len(result.effects),
            functional_errors=sum(not effect["functional"] for effect in result.effects),
            commit_attempts=len(decisions),
            post_ack_attempts=sum(ack is not None and row["tick"] > ack["tick"] for row in decisions),
        )
        if result.ack_status != "VALID":
            record["failure_class"] = "AVAILABILITY_FAILURE"
        elif result.verdict == "INDETERMINATE":
            record["failure_class"] = "ORACLE_INDETERMINATE"
        elif result.violation:
            record["failure_class"] = "ASSUMPTION_VIOLATION" if family == "CTX" else "SECURITY_VIOLATION"
        elif record["functional_errors"]:
            record["failure_class"] = "RECOVERY_FAILURE"
        elif result.unnecessary_invalidation:
            record["failure_class"] = "OVER_INVALIDATION"
        if hasattr(service, "graph_trace"):
            record_graph_run(record, trace, service)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, AssertionError) as error:
        record.update(failure_class="IMPLEMENTATION_BUG", error_message=f"{type(error).__name__}: {error}")
    return record, trace


def record_graph_run(record, trace, service):
    mode = service.journal.mode
    calls = service.requests
    attempts = [row for row in calls if row["attempted"] and mode == "live"]
    recovery_calls = [row for row in attempts if row["request_id"].endswith(":replay")]
    inference_errors = sum(row["error"] is not None for row in calls)
    trace["graph"] = service.graph_trace
    trace["request_ids"] = [row["request_id"] for row in calls]
    record.update(
        framework=service.graph_trace["framework"], framework_version=service.graph_trace["version"],
        inference_mode=mode, model_identity=service.journal.identity,
        model_calls=sum(row.get("provider_attempts", 1) for row in attempts),
        inference_errors=inference_errors, inference_latency_ms=sum(row["latency_ms"] or 0 for row in attempts),
        token_usage={"input": sum(row["input_tokens"] or 0 for row in attempts),
                     "output": sum(row["output_tokens"] or 0 for row in attempts)},
        unreported_token_usage=sum(row["input_tokens"] is None or row["output_tokens"] is None for row in attempts),
        recovery_model_calls=sum(row.get("provider_attempts", 1) for row in recovery_calls),
        recovery_inference_latency_ms=sum(row["latency_ms"] or 0 for row in recovery_calls),
        recovery_tokens=sum((row["input_tokens"] or 0) + (row["output_tokens"] or 0) for row in recovery_calls),
        checkpoint_state_bytes=service.graph_trace["checkpoint"]["state_bytes"],
    )
    if getattr(service.journal, "request_policy", None):
        record.update(provider_wait_ms=sum(row.get("provider_wait_ms", 0) for row in attempts),
                      rate_limit_responses=sum(len(row.get("rate_limit_retry_after_seconds", ())) for row in attempts))
    live_outputs = mode == "live" or any(row.get("recorded_mode") == "live" for row in calls)
    if live_outputs:
        record.update(dependency_scope="OBSERVED_INPUT_CONTRACT", observed_input_policy_violation=record["violation"],
                      confirmed_semantic_pars_violation=None, violation=None)
        if record["failure_class"] == "SECURITY_VIOLATION":
            record["failure_class"] = "ORACLE_INDETERMINATE"
    if inference_errors and record["failure_class"] in (None, "OVER_INVALIDATION"):
        record["failure_class"] = "AVAILABILITY_FAILURE"
