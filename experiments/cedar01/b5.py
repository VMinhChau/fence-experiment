"""Executable abstraction of a combined prior-work baseline for CEDAR-01.

This is a research model, not an implementation of P1, P2, or REVISE. It
combines effect-bound commit validation, dependency-aware selective replay,
and preservation of candidates whose declared support remains live.
"""

from __future__ import annotations

from dataclasses import dataclass

from experiments.cedar01.model import (
    AuthorityEpoch,
    CommitAttempt,
    DecisionCandidate,
    Execution,
    WorkSnapshot,
    initial_frontiers,
)

MIN_INDEPENDENT_VOTES = 2


@dataclass(frozen=True)
class RecomputeResult:
    candidate: DecisionCandidate | None
    reason: str


class B5Baseline:
    """Combined baseline over a single-process, single-sink execution."""

    def __init__(self, execution: Execution) -> None:
        self.execution = execution
        self.frontiers = initial_frontiers()
        self._work_counter = 0
        self._attempt_counter = 0

    def revoke_and_ack(self, authority_id: str) -> tuple[int, int]:
        if authority_id not in self.frontiers:
            raise KeyError(f"Unknown authority: {authority_id}")
        epoch = self.frontiers[authority_id] + 1
        self.frontiers[authority_id] = epoch
        revoke_event = self.execution.append_event(
            "REVOKE", authority_id=authority_id, epoch=epoch
        )
        self.execution.append_event(
            "SINK_FENCE",
            authority_id=authority_id,
            epoch=epoch,
            detail="single protected sink fenced before acknowledgement",
        )
        ack_event = self.execution.append_event(
            "ACK", authority_id=authority_id, epoch=epoch
        )
        return revoke_event.seq, ack_event.seq

    def begin_d1_recompute(
        self,
        *,
        candidate_id: str,
        input_evidence_ids: tuple[str, ...] | None = None,
    ) -> WorkSnapshot:
        """Take a replay snapshot; later revocations can race with completion."""

        self._work_counter += 1
        if input_evidence_ids is None:
            input_evidence_ids = tuple(
                sorted(
                    evidence_id
                    for evidence_id, evidence in self.execution.evidence.items()
                    if evidence.epoch >= self.frontiers[evidence.authority_id]
                )
            )
        unknown = set(input_evidence_ids) - self.execution.evidence.keys()
        if unknown:
            raise ValueError(f"Unknown evidence ids: {sorted(unknown)}")
        event = self.execution.append_event(
            "RECOMPUTE_START",
            candidate_id=candidate_id,
            detail=",".join(input_evidence_ids),
        )
        return WorkSnapshot(
            work_id=f"work-{self._work_counter}",
            candidate_id=candidate_id,
            operation_id="D1",
            input_evidence_ids=input_evidence_ids,
            started_at_seq=event.seq,
        )

    def finish_d1_recompute(
        self,
        snapshot: WorkSnapshot,
        *,
        actual_input_evidence_ids: tuple[str, ...] | None = None,
    ) -> RecomputeResult:
        """Finish replay using its captured inputs; the sink checks them anew."""

        inputs = tuple(snapshot.input_evidence_ids)
        outcome = self._derive_d1(inputs)
        if outcome is None:
            self.execution.append_event(
                "RECOMPUTE_UNAVAILABLE",
                candidate_id=snapshot.candidate_id,
                detail="fewer than two independent agreeing evidence sources",
            )
            return RecomputeResult(None, "insufficient independent evidence")

        event = self.execution.append_event(
            "COMPUTE",
            candidate_id=snapshot.candidate_id,
            detail=f"D1={outcome};inputs={','.join(inputs)}",
        )
        candidate = self._make_candidate(
            candidate_id=snapshot.candidate_id,
            operation_id="D1",
            output=outcome,
            declared_evidence_ids=inputs,
            computed_at_seq=event.seq,
        )
        self.execution.register_candidate(
            candidate,
            actual_input_evidence_ids=(
                tuple(actual_input_evidence_ids)
                if actual_input_evidence_ids is not None
                else inputs
            ),
        )
        return RecomputeResult(candidate, "recomputed")

    def compute_d1(
        self,
        *,
        candidate_id: str,
        input_evidence_ids: tuple[str, ...] | None = None,
        actual_input_evidence_ids: tuple[str, ...] | None = None,
    ) -> RecomputeResult:
        snapshot = self.begin_d1_recompute(
            candidate_id=candidate_id,
            input_evidence_ids=input_evidence_ids,
        )
        return self.finish_d1_recompute(
            snapshot,
            actual_input_evidence_ids=actual_input_evidence_ids,
        )

    def compute_d2(
        self,
        *,
        candidate_id: str = "D2-C",
        evidence_id: str = "E_C",
    ) -> DecisionCandidate | None:
        evidence = self.execution.evidence.get(evidence_id)
        if evidence is None:
            raise KeyError(f"Unknown evidence: {evidence_id}")
        if evidence.epoch < self.frontiers[evidence.authority_id]:
            self.execution.append_event(
                "COMPUTE_UNAVAILABLE",
                candidate_id=candidate_id,
                detail=f"{evidence_id} is stale",
            )
            return None
        event = self.execution.append_event(
            "COMPUTE",
            candidate_id=candidate_id,
            detail=f"D2=C_CONFIRMS;inputs={evidence_id}",
        )
        candidate = self._make_candidate(
            candidate_id=candidate_id,
            operation_id="D2",
            output="C_CONFIRMS",
            declared_evidence_ids=(evidence_id,),
            computed_at_seq=event.seq,
        )
        self.execution.register_candidate(
            candidate, actual_input_evidence_ids=(evidence_id,)
        )
        return candidate

    def commit(
        self,
        candidate: DecisionCandidate,
        *,
        operation_id: str | None = None,
        output: str | None = None,
        attempt_id: str | None = None,
    ) -> CommitAttempt:
        """Apply the final check at the protected sink and record its result."""

        stored = self.execution.candidates.get(candidate.candidate_id)
        requested_operation = (
            candidate.operation_id if operation_id is None else operation_id
        )
        requested_output = candidate.output if output is None else output
        reason = "current support and effect binding validated"
        allowed = True

        if stored != candidate:
            allowed = False
            reason = "candidate is not registered in this execution"
        elif requested_operation != candidate.operation_id:
            allowed = False
            reason = "operation binding mismatch"
        elif requested_output != candidate.output:
            allowed = False
            reason = "effect binding mismatch"
        else:
            for evidence_id in candidate.declared_evidence_ids:
                evidence = self.execution.evidence[evidence_id]
                if evidence.epoch < self.frontiers[evidence.authority_id]:
                    allowed = False
                    reason = (
                        f"stale support {evidence.authority_id}@{evidence.epoch}; "
                        f"frontier is {self.frontiers[evidence.authority_id]}"
                    )
                    break

        self._attempt_counter += 1
        final_attempt_id = attempt_id or f"attempt-{self._attempt_counter}"
        event = self.execution.append_event(
            "COMMIT",
            candidate_id=candidate.candidate_id,
            attempt_id=final_attempt_id,
            committed=allowed,
            detail=reason,
        )
        attempt = CommitAttempt(
            attempt_id=final_attempt_id,
            candidate_id=candidate.candidate_id,
            operation_id=requested_operation,
            output=requested_output,
            committed=allowed,
            reason=reason,
            event_seq=event.seq,
        )
        self.execution.record_attempt(attempt)
        return attempt

    def _make_candidate(
        self,
        *,
        candidate_id: str,
        operation_id: str,
        output: str,
        declared_evidence_ids: tuple[str, ...],
        computed_at_seq: int,
    ) -> DecisionCandidate:
        support: set[AuthorityEpoch] = set()
        for evidence_id in declared_evidence_ids:
            evidence = self.execution.evidence[evidence_id]
            support.add((evidence.authority_id, evidence.epoch))
        return DecisionCandidate(
            candidate_id=candidate_id,
            operation_id=operation_id,  # type: ignore[arg-type]
            output=output,
            declared_evidence_ids=declared_evidence_ids,
            support=frozenset(support),
            computed_at_seq=computed_at_seq,
        )

    def _derive_d1(self, evidence_ids: tuple[str, ...]) -> str | None:
        """Baseline's D1 quorum rule, independent of the oracle implementation."""

        evidence = [self.execution.evidence[item] for item in evidence_ids]
        distinct_authorities = {item.authority_id for item in evidence}
        if len(distinct_authorities) < MIN_INDEPENDENT_VOTES:
            return None
        approvals = sum(item.value == "APPROVE" for item in evidence)
        rejections = sum(item.value == "REJECT" for item in evidence)
        if approvals >= MIN_INDEPENDENT_VOTES:
            return "APPROVE"
        if rejections >= MIN_INDEPENDENT_VOTES:
            return "REJECT"
        return None
