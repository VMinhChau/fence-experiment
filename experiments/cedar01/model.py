"""Baseline-neutral CEDAR-01 data model and append-only execution trace."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

AuthorityEpoch = tuple[str, int]
DecisionKind = Literal["D1", "D2"]


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    authority_id: str
    epoch: int
    value: str


@dataclass(frozen=True)
class Event:
    seq: int
    kind: str
    authority_id: str | None = None
    epoch: int | None = None
    candidate_id: str | None = None
    attempt_id: str | None = None
    committed: bool | None = None
    detail: str = ""


@dataclass(frozen=True)
class DecisionCandidate:
    candidate_id: str
    operation_id: DecisionKind
    output: str
    declared_evidence_ids: tuple[str, ...]
    support: frozenset[AuthorityEpoch]
    computed_at_seq: int


@dataclass(frozen=True)
class CommitAttempt:
    attempt_id: str
    candidate_id: str
    operation_id: str
    output: str
    committed: bool
    reason: str
    event_seq: int


@dataclass(frozen=True)
class WorkSnapshot:
    work_id: str
    candidate_id: str
    operation_id: DecisionKind
    input_evidence_ids: tuple[str, ...]
    started_at_seq: int


def cedar_evidence() -> dict[str, Evidence]:
    """Return the fixed CEDAR-01 fixture: three independent approvals."""

    return {
        "E_A": Evidence("E_A", "A", 0, "APPROVE"),
        "E_B": Evidence("E_B", "B", 0, "APPROVE"),
        "E_C": Evidence("E_C", "C", 0, "APPROVE"),
    }


@dataclass
class Execution:
    """Facts shared by the baseline and evaluator, with separate provenance views.

    `actual_inputs` records what the execution consumed. The baseline only sees
    each candidate's `declared_evidence_ids`; the oracle uses `actual_inputs` and
    reconstructs authorization state from `events`.
    """

    evidence: dict[str, Evidence] = field(default_factory=cedar_evidence)
    events: list[Event] = field(default_factory=list)
    candidates: dict[str, DecisionCandidate] = field(default_factory=dict)
    attempts: dict[str, CommitAttempt] = field(default_factory=dict)
    actual_inputs: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def append_event(self, kind: str, **fields: object) -> Event:
        event = Event(seq=len(self.events) + 1, kind=kind, **fields)
        self.events.append(event)
        return event

    def register_candidate(
        self,
        candidate: DecisionCandidate,
        *,
        actual_input_evidence_ids: tuple[str, ...],
    ) -> None:
        if candidate.candidate_id in self.candidates:
            raise ValueError(f"Duplicate candidate id: {candidate.candidate_id}")
        unknown = set(actual_input_evidence_ids) - self.evidence.keys()
        if unknown:
            raise ValueError(f"Unknown actual evidence ids: {sorted(unknown)}")
        self.candidates[candidate.candidate_id] = candidate
        self.actual_inputs[candidate.candidate_id] = actual_input_evidence_ids

    def record_attempt(self, attempt: CommitAttempt) -> None:
        if attempt.attempt_id in self.attempts:
            raise ValueError(f"Duplicate attempt id: {attempt.attempt_id}")
        self.attempts[attempt.attempt_id] = attempt


def initial_frontiers() -> dict[str, int]:
    return {"A": 0, "B": 0, "C": 0}
