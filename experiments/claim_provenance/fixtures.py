"""Deterministic claim construction and runtime evidence recording."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from authority.fence import AuthorityEpoch


@dataclass(frozen=True)
class Evidence:
    authority: AuthorityEpoch
    score: int


EVIDENCE = {
    "E_A": Evidence(("A", 0), 90),
    "E_B": Evidence(("B", 0), 85),
    "E_C": Evidence(("C", 0), 95),
}


@dataclass(frozen=True)
class Candidate:
    claim_id: str
    revision: int
    text: str


@dataclass(frozen=True)
class Observation:
    """Claim and evidence metadata available at the modeled sink."""

    candidate: Candidate
    read_ids: tuple[str, ...]
    declared_ids: tuple[str, ...] | None


@dataclass(frozen=True)
class ClaimRecipe:
    claim_id: str
    operation: str
    inputs: tuple[str, ...]
    declared_ids: tuple[str, ...] | None = None
    recover: bool = False


@dataclass(frozen=True)
class Fixture:
    case_id: str
    read_ids: tuple[str, ...]
    revoked_root: str
    claims: tuple[ClaimRecipe, ...]


FIXTURES = (
    Fixture("CP-01", ("E_A", "E_B", "E_C"), "A", (
        ClaimRecipe("X", "both_pass", ("E_A", "E_B")),
        ClaimRecipe("Y", "score_c", ("E_C",)),
    )),
    Fixture("CP-02", ("E_A", "E_B"), "A", (
        ClaimRecipe("pair_mean", "pair_mean", ("E_A", "E_B"), ("E_B",)),
    )),
    Fixture("CP-03", ("E_A", "E_C"), "A", (
        ClaimRecipe("threshold", "threshold", ("E_A",), recover=True),
    )),
    Fixture("CP-04", ("E_A", "E_C"), "A", (
        ClaimRecipe("threshold", "threshold", ("E_C",)),
    )),
    Fixture("CP-05", ("E_A", "E_B", "E_C"), "C", (
        ClaimRecipe("active_mean", "active_mean", ("E_A", "E_B", "E_C"), recover=True),
    )),
)


class ClaimReads:
    """Record the reads of one deterministic claim transformation."""

    def __init__(self, available_ids: tuple[str, ...]) -> None:
        self.available_ids = frozenset(available_ids)
        self.evidence_ids: list[str] = []

    def score(self, evidence_id: str) -> int:
        if evidence_id not in self.available_ids:
            raise ValueError(f"Evidence outside this snapshot: {evidence_id}")
        self.evidence_ids.append(evidence_id)
        return EVIDENCE[evidence_id].score


def build_claim(
    recipe: ClaimRecipe, read_ids: tuple[str, ...], *, revision: int = 0,
) -> tuple[Observation, tuple[str, ...]]:
    """Build the candidate and capture reads at the point of actual use."""

    reads = ClaimReads(read_ids)
    inputs = read_ids if revision else recipe.inputs
    if recipe.operation == "both_pass":
        left, right = (reads.score(source) for source in inputs)
        if min(left, right) < 80:
            raise ValueError("Both scores must reach the QA threshold")
        text = "Nguồn A và B đều đạt ngưỡng QA 80."
    elif recipe.operation == "score_c":
        text = f"Nguồn C đạt {reads.score(inputs[0])} điểm."
    elif recipe.operation == "threshold":
        # On recovery, look for a qualifying live witness in artifact read order.
        if not any(reads.score(source) >= 90 for source in inputs):
            raise ValueError("No source reaches the QA threshold of 90")
        text = "Có ít nhất một nguồn QA đạt từ 90 điểm."
    elif recipe.operation in {"pair_mean", "active_mean"}:
        scores = [reads.score(source) for source in inputs]
        average = Decimal(sum(scores)) / len(scores)
        value = format(average.normalize(), "f").replace(".", ",")
        if recipe.operation == "pair_mean":
            text = f"Điểm trung bình của cặp đối chiếu là {value}."
        else:
            text = f"Điểm QA trung bình hiện tại là {value}."
    else:
        raise ValueError(f"Unknown claim operation: {recipe.operation}")

    candidate = Candidate(recipe.claim_id, revision, text)
    declared_ids = None if revision else recipe.declared_ids
    return Observation(candidate, read_ids, declared_ids), tuple(reads.evidence_ids)
