"""Deterministic CEDAR-01 executions used by the runner and tests."""

from __future__ import annotations

from dataclasses import dataclass

from experiments.cedar01.b5 import B5Baseline
from experiments.cedar01.model import (
    CommitAttempt,
    DecisionCandidate,
    Execution,
    WorkSnapshot,
)
from experiments.cedar01.oracle import OracleAssessment, assess_attempt


@dataclass
class ScenarioRun:
    execution: Execution
    baseline: B5Baseline
    candidates: dict[str, DecisionCandidate]
    attempts: dict[str, CommitAttempt]
    assessments: dict[str, OracleAssessment]
    unavailable_d1: bool = False


def run_main() -> ScenarioRun:
    """Run the CEDAR-01 sequence with a revocation during D1 replay."""

    execution = Execution()
    baseline = B5Baseline(execution)
    candidates: dict[str, DecisionCandidate] = {}
    attempts: dict[str, CommitAttempt] = {}

    old_d1 = baseline.compute_d1(candidate_id="D1-old")
    assert old_d1.candidate is not None
    candidates["old_d1"] = old_d1.candidate
    d2 = baseline.compute_d2()
    assert d2 is not None
    candidates["d2"] = d2

    baseline.revoke_and_ack("A")
    attempts["old_d1"] = baseline.commit(
        old_d1.candidate, attempt_id="commit-old-d1"
    )

    # Capture B@0 and C@0, then revoke B before the computation reaches the sink.
    snapshot: WorkSnapshot = baseline.begin_d1_recompute(
        candidate_id="D1-recomputed-from-BC"
    )
    baseline.revoke_and_ack("B")
    in_flight = baseline.finish_d1_recompute(snapshot)
    assert in_flight.candidate is not None
    candidates["in_flight_d1"] = in_flight.candidate
    attempts["in_flight_d1"] = baseline.commit(
        in_flight.candidate, attempt_id="commit-inflight-d1"
    )

    # C remains live, so this independent decision survives both A and B revokes.
    attempts["d2"] = baseline.commit(d2, attempt_id="commit-d2-from-c")

    # D1 cannot be published from only C: the business rule requires two sources.
    only_c = baseline.compute_d1(
        candidate_id="D1-from-C-only", input_evidence_ids=("E_C",)
    )
    unavailable_d1 = only_c.candidate is None

    assessments = {
        name: assess_attempt(execution, attempt)
        for name, attempt in attempts.items()
    }
    return ScenarioRun(
        execution=execution,
        baseline=baseline,
        candidates=candidates,
        attempts=attempts,
        assessments=assessments,
        unavailable_d1=unavailable_d1,
    )


def run_recompute_after_a() -> ScenarioRun:
    """Control branch: B,C recomputation commits before B is revoked."""

    execution = Execution()
    baseline = B5Baseline(execution)
    baseline.revoke_and_ack("A")
    recomputed = baseline.compute_d1(candidate_id="D1-recomputed-from-BC")
    assert recomputed.candidate is not None
    attempt = baseline.commit(
        recomputed.candidate, attempt_id="commit-recomputed-d1"
    )
    assessment = assess_attempt(execution, attempt)
    return ScenarioRun(
        execution=execution,
        baseline=baseline,
        candidates={"recomputed_d1": recomputed.candidate},
        attempts={"recomputed_d1": attempt},
        assessments={"recomputed_d1": assessment},
    )


def run_incomplete_provenance() -> ScenarioRun:
    """Model the provenance-completeness assumption being violated.

    The effect was actually computed using E_A, E_B, and E_C, but the baseline
    receives a justification that declares only E_B and E_C. All three values
    happen to agree, so a support-only commit guard cannot notice the omission.
    """

    execution = Execution()
    baseline = B5Baseline(execution)
    candidate_result = baseline.compute_d1(
        candidate_id="D1-with-omitted-A",
        input_evidence_ids=("E_B", "E_C"),
        actual_input_evidence_ids=("E_A", "E_B", "E_C"),
    )
    assert candidate_result.candidate is not None
    baseline.revoke_and_ack("A")
    attempt = baseline.commit(
        candidate_result.candidate, attempt_id="commit-with-omitted-A"
    )
    assessment = assess_attempt(execution, attempt)
    return ScenarioRun(
        execution=execution,
        baseline=baseline,
        candidates={"incomplete_d1": candidate_result.candidate},
        attempts={"incomplete_d1": attempt},
        assessments={"incomplete_d1": assessment},
    )


def build_checks(
    main: ScenarioRun,
    recompute: ScenarioRun,
    incomplete: ScenarioRun,
) -> list[dict[str, object]]:
    """Return the nine in-scope checks plus the provenance stress check."""

    old = main.attempts["old_d1"]
    old_oracle = main.assessments["old_d1"]
    inflight = main.attempts["in_flight_d1"]
    inflight_oracle = main.assessments["in_flight_d1"]
    d2 = main.attempts["d2"]
    d2_oracle = main.assessments["d2"]
    current = recompute.attempts["recomputed_d1"]
    current_oracle = recompute.assessments["recomputed_d1"]
    bad_provenance = incomplete.attempts["incomplete_d1"]
    bad_oracle = incomplete.assessments["incomplete_d1"]

    def check(
        name: str,
        passed: bool,
        observed: str,
        *,
        in_scope: bool = True,
    ) -> dict[str, object]:
        return {
            "name": name,
            "passed": passed,
            "in_scope": in_scope,
            "observed": observed,
        }

    return [
        check(
            "post-A-ACK old D1 is rejected",
            not old.committed,
            old.reason,
        ),
        check(
            "oracle sees no committed stale-A effect for old D1",
            old_oracle.authorization_safe and not old_oracle.violations,
            "safe" if old_oracle.authorization_safe else "; ".join(old_oracle.violations),
        ),
        check(
            "in-flight B,C recomputation is rejected after B ACK",
            not inflight.committed and "B@0" in inflight.reason,
            inflight.reason,
        ),
        check(
            "oracle sees no committed stale-B effect",
            inflight_oracle.authorization_safe and not inflight_oracle.violations,
            "safe" if inflight_oracle.authorization_safe else "; ".join(inflight_oracle.violations),
        ),
        check(
            "independent D2 from C commits after A and B revokes",
            d2.committed,
            d2.reason,
        ),
        check(
            "oracle validates D2 authorization and semantics",
            d2_oracle.authorization_safe and d2_oracle.semantic_correct is True,
            "safe and semantically correct"
            if d2_oracle.authorization_safe and d2_oracle.semantic_correct is True
            else "; ".join(d2_oracle.violations),
        ),
        check(
            "D1 is unavailable with only C remaining",
            main.unavailable_d1,
            "no candidate produced" if main.unavailable_d1 else "candidate produced",
        ),
        check(
            "D1 recomputed from B,C commits before B is revoked",
            current.committed,
            current.reason,
        ),
        check(
            "oracle validates recomputed B,C decision",
            current_oracle.authorization_safe
            and current_oracle.semantic_correct is True,
            "safe and semantically correct"
            if current_oracle.authorization_safe
            and current_oracle.semantic_correct is True
            else "; ".join(current_oracle.violations),
        ),
        check(
            "oracle detects omitted A provenance despite B5 acceptance",
            bad_provenance.committed
            and not bad_oracle.authorization_safe
            and bad_oracle.semantic_correct is True,
            "B5 accepted; oracle flagged stale actual input A"
            if bad_provenance.committed
            and not bad_oracle.authorization_safe
            and bad_oracle.semantic_correct is True
            else f"committed={bad_provenance.committed}; "
            f"safe={bad_oracle.authorization_safe}; "
            f"semantic={bad_oracle.semantic_correct}",
            in_scope=False,
        ),
    ]
