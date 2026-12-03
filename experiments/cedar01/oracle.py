"""Independent CEDAR-01 safety and semantic evaluator.

The oracle never reads a candidate's declared support or the baseline's
frontier. It reconstructs revocation state from the execution event log and
uses the separately recorded actual inputs plus the business rule below.
"""

from __future__ import annotations

from dataclasses import dataclass

from experiments.cedar01.model import CommitAttempt, Execution, initial_frontiers


@dataclass(frozen=True)
class OracleAssessment:
    attempt_id: str
    committed: bool
    authorization_safe: bool
    semantic_correct: bool | None
    violations: tuple[str, ...]


def assess_attempt(execution: Execution, attempt: CommitAttempt) -> OracleAssessment:
    """Evaluate an attempt against actual execution facts, not B5 metadata."""

    frontiers = initial_frontiers()
    for event in execution.events:
        if event.seq >= attempt.event_seq:
            break
        if event.kind == "ACK" and event.authority_id is not None and event.epoch is not None:
            frontiers[event.authority_id] = max(
                frontiers.get(event.authority_id, 0), event.epoch
            )

    actual_ids = execution.actual_inputs.get(attempt.candidate_id, ())
    stale_sources = []
    for evidence_id in actual_ids:
        evidence = execution.evidence[evidence_id]
        if evidence.epoch < frontiers.get(evidence.authority_id, 0):
            stale_sources.append(
                f"{evidence.evidence_id} ({evidence.authority_id}@{evidence.epoch})"
            )

    authorization_safe = not (attempt.committed and stale_sources)
    violations: list[str] = []
    if attempt.committed and stale_sources:
        violations.append(
            "committed effect used evidence below the acknowledged frontier: "
            + ", ".join(stale_sources)
        )

    semantic_correct: bool | None = None
    if attempt.committed:
        semantic_correct = _independently_check_business_rule(
            execution=execution,
            operation_id=attempt.operation_id,
            output=attempt.output,
            actual_evidence_ids=actual_ids,
            frontiers=frontiers,
        )
        if not semantic_correct:
            violations.append(
                "committed output does not satisfy CEDAR-01 business rule "
                "for the currently authorized actual inputs"
            )

    return OracleAssessment(
        attempt_id=attempt.attempt_id,
        committed=attempt.committed,
        authorization_safe=authorization_safe,
        semantic_correct=semantic_correct,
        violations=tuple(violations),
    )


def _independently_check_business_rule(
    *,
    execution: Execution,
    operation_id: str,
    output: str,
    actual_evidence_ids: tuple[str, ...],
    frontiers: dict[str, int],
) -> bool:
    """Oracle-side policy: D1 needs a two-source quorum; D2 needs E_C."""

    authorized = []
    for evidence_id in actual_evidence_ids:
        evidence = execution.evidence[evidence_id]
        if evidence.epoch >= frontiers.get(evidence.authority_id, 0):
            authorized.append(evidence)

    if operation_id == "D1":
        if len({item.authority_id for item in authorized}) < 2:
            return False
        positive = len([item for item in authorized if item.value == "APPROVE"])
        negative = len([item for item in authorized if item.value == "REJECT"])
        expected = "APPROVE" if positive >= 2 else "REJECT" if negative >= 2 else None
        return expected is not None and output == expected

    if operation_id == "D2":
        return any(
            item.evidence_id == "E_C"
            and item.authority_id == "C"
            and item.value == "APPROVE"
            for item in authorized
        ) and output == "C_CONFIRMS"

    return False
