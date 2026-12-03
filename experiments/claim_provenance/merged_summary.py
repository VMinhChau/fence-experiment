"""Compare reopening current evidence with keeping exact claim receipts across a merge."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from authority.fence import AuthorityEpoch, RevocationFrontier
from experiments.claim_provenance.exact_rebind import Envelope, Witness, exact_gate


Clause = tuple[tuple[str, str], ...]
RULES: dict[str, tuple[Clause, ...]] = {
    "rehearsal_recorded": ((('A', 'rehearsal'),),),
    "package_validated": ((('A', 'validation'),), (('B', 'validation'),)),
    "release_review_complete": ((('A', 'rehearsal'), ('B', 'review')),),
}


@dataclass(frozen=True)
class Case:
    name: str
    retired: str
    b_validated: bool = True
    b_derived_from_a: bool = False
    hide_validation_receipts: bool = False


CASES = (
    Case("cut_a", "A"),
    Case("missing_claim_receipts", "A", hide_validation_receipts=True),
    Case("remaining_source_does_not_validate", "A", b_validated=False),
    Case("remaining_record_derived_from_a", "A", b_derived_from_a=True),
    Case("cut_b_shared_read", "B"),
)

# Literal expected post-cut claim sets. Scoring does not invoke the rule evaluator,
# receipt lookup, or gate. Candidate identity and text use the original envelopes.
GOLD = {
    "cut_a": {"package_validated"},
    "missing_claim_receipts": {"package_validated"},
    "remaining_source_does_not_validate": set(),
    "remaining_record_derived_from_a": set(),
    "cut_b_shared_read": {"rehearsal_recorded", "package_validated"},
}


def support_of(
    clause: Clause, headers: dict[str, frozenset[AuthorityEpoch]],
) -> frozenset[AuthorityEpoch]:
    return frozenset(epoch for source, _ in clause for epoch in headers[source])


class SourceReads:
    """A report-local cache so the baseline already batches repeated document reads."""

    def __init__(self, source_bodies: dict[str, dict[str, bool]]) -> None:
        self.source_bodies = source_bodies
        self.cache: dict[str, dict[str, bool]] = {}
        self.opened: list[str] = []
        self.checked: dict[tuple[str, str], bool] = {}

    def check(self, source: str, fact: str) -> bool:
        if source not in self.cache:
            self.cache[source] = self.source_bodies[source]
            self.opened.append(source)
        key = source, fact
        if key not in self.checked:
            self.checked[key] = self.cache[source][fact]
        return self.checked[key]


def run_policy(
    claims: dict[str, Envelope],
    headers: dict[str, frozenset[AuthorityEpoch]],
    reads: SourceReads,
    frontier: RevocationFrontier,
    receipts: dict[tuple[str, Clause], Witness] | None,
) -> dict:
    decisions = []
    lookups = 0
    for claim, effect in claims.items():
        viable = [(clause, support_of(clause, headers)) for clause in RULES[claim]]
        viable = [(clause, support) for clause, support in viable if frontier.is_live(set(support))]
        witness = None
        reason = "no authorized clause" if not viable else "remaining evidence does not establish claim"
        for clause, support in viable:
            if receipts is not None:
                lookups += 1
                receipt = receipts.get((claim, clause))
                if exact_gate(effect, receipt, frontier) == "accept":
                    witness = receipt
                    reason = "verified receipt"
                    break
            if all(reads.check(source, fact) for source, fact in clause):
                witness = Witness(effect, support)
                reason = "verified from current source bodies"
                break
        accepted = exact_gate(effect, witness, frontier) == "accept"
        decisions.append({
            "claim": claim,
            "effect_sha256": effect.digest(),
            "accepted": accepted,
            "reason": reason,
            "support": sorted(witness.sources) if accepted and witness is not None else [],
        })
    return {
        "decisions": decisions,
        "repair_source_reads": list(reads.opened),
        "repair_fact_checks": len(reads.checked),
        "repair_receipt_lookups": lookups,
    }


def run_case(case: Case) -> dict:
    a, b = ("A", 0), ("B", 0)
    headers = {"A": frozenset({a}), "B": frozenset({a, b} if case.b_derived_from_a else {b})}
    bodies = {
        "A": {"rehearsal": True, "validation": True},
        "B": {"validation": case.b_validated, "review": True},
    }
    claims = {
        claim: Envelope("publish_summary_claim", f"{case.name}/{claim}", "yes")
        for claim in RULES
    }
    before = RevocationFrontier()
    preparation_reads = SourceReads(bodies)
    original = run_policy(claims, headers, preparation_reads, before, None)
    if not all(row["accepted"] for row in original["decisions"]):
        raise AssertionError(f"Original summary has an unsupported claim: {case.name}")

    # The same local snapshot is warm while composing the summary. Verify each
    # complete alternative, then retain its exact effect and authority epochs.
    receipts: dict[tuple[str, Clause], Witness] = {}
    for claim, effect in claims.items():
        for clause in RULES[claim]:
            if all(preparation_reads.check(source, fact) for source, fact in clause):
                receipts[(claim, clause)] = Witness(effect, support_of(clause, headers))
    visible = {
        key: receipt for key, receipt in receipts.items()
        if not (case.hide_validation_receipts and key[0] == "package_validated")
    }

    frontier = RevocationFrontier()
    frontier.revoke(case.retired, 1)
    methods = {
        "rebuild": run_policy(claims, headers, SourceReads(bodies), frontier, None),
        "receipts_then_rebuild": run_policy(claims, headers, SourceReads(bodies), frontier, visible),
    }
    expected = GOLD[case.name]
    for method in methods.values():
        kept = {row["claim"] for row in method["decisions"] if row["accepted"]}
        method.update(
            matches_oracle=kept == expected,
            invalid_accepted=sorted(kept - expected),
            eligible_preserved=sorted(kept & expected),
        )
    return {
        "case": asdict(case),
        "events": ["MERGE", "ROOT_CUT", "LOCAL_ACK", "VERIFY_AND_PUBLISH"],
        "original_summary": [asdict(effect) for effect in claims.values()],
        "original_source_reads_common": original["repair_source_reads"],
        "original_fact_checks_common": original["repair_fact_checks"],
        "source_headers": {source: sorted(epochs) for source, epochs in headers.items()},
        "source_bodies": bodies,
        "extra_preparation_fact_checks": len(preparation_reads.checked) - original["repair_fact_checks"],
        "generated_receipts": len(receipts),
        "surviving_receipts": len(visible),
        "expected_kept": sorted(expected),
        "methods": methods,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path,
        default=Path(__file__).with_name("results") / "merged_summary.json",
    )
    args = parser.parse_args()
    cases = [run_case(case) for case in CASES]
    summary = {}
    for name in ("rebuild", "receipts_then_rebuild"):
        rows = [case["methods"][name] for case in cases]
        with_receipts = name == "receipts_then_rebuild"
        summary[name] = {
            "cases_matching_oracle": sum(row["matches_oracle"] for row in rows),
            "eligible_preserved": sum(len(row["eligible_preserved"]) for row in rows),
            "invalid_accepted": sum(len(row["invalid_accepted"]) for row in rows),
            "repair_source_reads": sum(len(row["repair_source_reads"]) for row in rows),
            "repair_fact_checks": sum(row["repair_fact_checks"] for row in rows),
            "repair_receipt_lookups": sum(row["repair_receipt_lookups"] for row in rows),
            "extra_preparation_fact_checks": sum(case["extra_preparation_fact_checks"] for case in cases)
            if with_receipts else 0,
            "generated_receipts": sum(case["generated_receipts"] for case in cases) if with_receipts else 0,
        }
    result = {
        "case_count": len(cases),
        "eligible_claims": sum(map(len, GOLD.values())),
        "summary": summary,
        "cases": cases,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    if any(row["cases_matching_oracle"] != len(cases) for row in summary.values()):
        raise SystemExit("A publication disagrees with the independent labels")


if __name__ == "__main__":
    main()
