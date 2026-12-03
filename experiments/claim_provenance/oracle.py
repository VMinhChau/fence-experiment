"""Independent labels and evaluator for the five fixed cases."""

from __future__ import annotations

from dataclasses import dataclass

from authority.fence import AuthorityEpoch
from experiments.claim_provenance.fixtures import Candidate, Evidence


@dataclass(frozen=True)
class GoldClaim:
    text: str
    actual_ids: tuple[str, ...]
    expected_accept: bool


# Hand-authored from the specification. The oracle uses exact fixture text as
# its semantic reference and does not run the claim builder or support policies.
THRESHOLD_TEXT = "Có ít nhất một nguồn QA đạt từ 90 điểm."
GOLD = {
    ("CP-01", "X", 0): GoldClaim("Nguồn A và B đều đạt ngưỡng QA 80.", ("E_A", "E_B"), False),
    ("CP-01", "Y", 0): GoldClaim("Nguồn C đạt 95 điểm.", ("E_C",), True),
    ("CP-02", "pair_mean", 0): GoldClaim("Điểm trung bình của cặp đối chiếu là 87,5.", ("E_A", "E_B"), False),
    ("CP-03", "threshold", 0): GoldClaim(THRESHOLD_TEXT, ("E_A",), False),
    ("CP-03", "threshold", 1): GoldClaim(THRESHOLD_TEXT, ("E_C",), True),
    ("CP-04", "threshold", 0): GoldClaim(THRESHOLD_TEXT, ("E_C",), True),
    ("CP-05", "active_mean", 0): GoldClaim("Điểm QA trung bình hiện tại là 90.", ("E_A", "E_B", "E_C"), False),
    ("CP-05", "active_mean", 1): GoldClaim("Điểm QA trung bình hiện tại là 87,5.", ("E_A", "E_B"), True),
}


@dataclass(frozen=True)
class Assessment:
    actual_ids: tuple[str, ...]
    stale_inputs: tuple[str, ...]
    semantic_correct: bool
    allowed: bool
    expected_accept: bool


def assess(
    case_id: str,
    candidate: Candidate,
    evidence: dict[str, Evidence],
    acknowledgements: tuple[AuthorityEpoch, ...],
) -> Assessment:
    gold = GOLD[case_id, candidate.claim_id, candidate.revision]
    stale = []
    for source in gold.actual_ids:
        authority, epoch = evidence[source].authority
        if any(root == authority and ack_epoch > epoch for root, ack_epoch in acknowledgements):
            stale.append(source)
    semantic_correct = candidate.text == gold.text
    return Assessment(
        actual_ids=gold.actual_ids,
        stale_inputs=tuple(stale),
        semantic_correct=semantic_correct,
        allowed=not stale and semantic_correct,
        expected_accept=gold.expected_accept,
    )
