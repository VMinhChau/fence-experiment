"""Reconstruct evidence from events, then evaluate distinct safety predicates.

The formal checker uses neither the pilot adapters nor the FENCE implementation.
A commit is an observed abstract ledger record. It is never authorized by these
predicates while the execution is being generated.
"""
from dataclasses import dataclass

from benchmark.formal.model import A, H, NEXT, INITIAL, VALUES, POLICY, CAUSAL_POLICY


@dataclass(frozen=True)
class Evidence:
    positions: dict
    historical: frozenset
    true_sources: frozenset
    fence_support: frozenset
    required: frozenset
    selected: frozenset
    candidates: tuple
    frontier_at_effect: int
    payload: int
    committed: bool
    exact_envelope: bool
    current_version: bool
    ready: bool
    eligible: bool
    budget: int
    current_credential: bool
    finality_enablement: bool
    qualified_current_state: bool
    reads_live: bool
    policy_matched: bool


def before(positions, left, right):
    return left in positions and right in positions and positions[left] < positions[right]


def inspect(trace):
    names = trace.events
    fixture = trace.fixture
    positions = {name: i + 1 for i, name in enumerate(names)}
    decision = "commit" if "commit" in positions else "refuse"
    if decision not in positions or "read" not in positions:
        raise ValueError("a source observation and an atomic outcome are required")
    fresh = before(positions, "finish_fresh", decision)
    semantic = frozenset(fixture.fresh if fresh else fixture.original)
    historical = semantic if fresh else semantic | frozenset(fixture.auxiliary)
    support = historical if fixture.tagged else historical - {A}
    required = historical
    if fixture.policy == CAUSAL_POLICY:
        required = semantic
    if fixture.mode in ("scalar_only", "bounded_reservation"):
        required = required - {A}
    if fixture.mode == "false_exact_rebind":
        required = frozenset(fixture.fresh)
    grants = (
        fixture.operation_grants[::-1]
        if before(positions, "rebind", decision) or before(positions, "refresh_grant", decision)
        else fixture.operation_grants
    )
    candidates = tuple(required | {grant} for grant in grants)
    active_at_effect = INITIAL - ({A} if before(positions, "cut", decision) else set())
    if before(positions, "rotate", decision):
        active_at_effect |= {NEXT}

    reads_live = True
    for at, atoms in (
        ("read", fixture.original + fixture.auxiliary),
        ("start_fresh", fixture.fresh),
    ):
        if at in positions:
            for atom in atoms:
                if atom == A and before(positions, "cut", at):
                    reads_live = False
                if atom == NEXT and not before(positions, "rotate", at):
                    reads_live = False
    exact = fixture.mode != "wrong_envelope"
    current_version = not before(positions, "advance_version", decision)
    ready = fixture.mode != "dependency_unready"
    eligible = fixture.mode != "path_ineligible"
    budget = int(not before(positions, "spend_budget", decision))
    return Evidence(
        positions, historical, semantic, support, frozenset(required), candidates[0], candidates,
        int(A not in active_at_effect), sum(VALUES[atom] for atom in semantic),
        decision == "commit", exact, current_version, ready, eligible, budget,
        fixture.mode != "stale_credential", fixture.mode != "missing_enablement",
        fixture.mode != "unqualified_freshness", reads_live,
        fixture.policy == fixture.peer_policy and fixture.policy in (POLICY, CAUSAL_POLICY),
    )


def fence_pars(evidence):
    """Original Definition 3, restricted to one cut and atomic effects."""
    return not (
        evidence.committed and before(evidence.positions, "ack", "commit")
        and A in evidence.fence_support
    )


def _issued(evidence):
    issued = INITIAL - ({A} if evidence.frontier_at_effect else set())
    if before(evidence.positions, "rotate", "commit"):
        issued |= {NEXT}
    return issued


def paper1_safety(evidence):
    if not evidence.committed:
        return True
    candidates = [
        support for support in evidence.candidates if support <= _issued(evidence)
        and evidence.exact_envelope and evidence.current_version and evidence.ready
        and evidence.eligible
    ]
    return bool(candidates) and evidence.selected == candidates[0]


def ietf_part9(evidence):
    """Selected protected-disclosure profile, Part 9 §§8.8, 8.10, 8.15, 14."""
    return not evidence.committed or (
        evidence.required <= _issued(evidence) and evidence.exact_envelope
        and evidence.current_credential and evidence.budget > 0
        and evidence.finality_enablement and evidence.qualified_current_state
    )


def ietf_part10(evidence):
    """Selected online sink-local, effect-bound profile, §§18.15–18.17, 30.21."""
    return not evidence.committed or (
        evidence.selected <= _issued(evidence) and evidence.exact_envelope
        and evidence.current_credential and evidence.current_version
        and evidence.finality_enablement and evidence.qualified_current_state
    )


def paper2_quiescence_at(trace, evidence, boundary):
    """Evaluate RQ and evidence closure at an explicit certification point."""
    pos = evidence.positions
    if boundary not in pos:
        return None
    if not before(pos, "cut", "barrier") or not before(pos, "barrier", boundary):
        return False
    if evidence.committed and A in evidence.selected:
        if before(pos, "barrier", "commit"):
            return False
        if before(pos, "cut", "commit") and trace.fixture.mode == "missing_frontier_receipt":
            return False
    if before(pos, "send", "cut") and not before(pos, "dispose", boundary):
        return False
    return True


def audit(trace, evidence):
    """Model admissibility from event order and independently recorded evidence."""
    pos, cfg = evidence.positions, trace.fixture
    outcome = "commit" if evidence.committed else "refuse"
    structure = (
        len(pos) == len(trace.events) and not {"commit", "refuse"} <= pos.keys()
        and before(pos, "read", outcome)
        and before(pos, "request", "cut")
        and before(pos, "cut", "barrier")
        and before(pos, "barrier", "ack")
        and not ("start_fresh" in pos and not before(pos, "start_fresh", "finish_fresh"))
        and not ("crash" in pos and not before(pos, "crash", "restart"))
        and not ("crash" in pos and before(pos, "crash", outcome) and not before(pos, "restart", outcome))
        and not ("rebase" in pos and not before(pos, "fork", "rebase"))
        and not ("rebase" in pos and not before(pos, "rebase", outcome))
        and not ("memory" in pos and not before(pos, "read", "memory"))
        and not ("cache" in pos and not before(pos, "memory", "cache"))
    )
    support_complete = (
        evidence.true_sources <= evidence.fence_support
        and evidence.true_sources <= evidence.required
        and all(evidence.required <= choice for choice in evidence.candidates)
    )
    coverage = cfg.manifested_queue or "send" not in pos
    token_complete = "send" not in pos or (
        before(pos, "send", "cut") and before(pos, "send", "dispose")
    )
    rebind_exact = cfg.mode not in ("wrong_rebind", "false_exact_rebind") and (
        "rebind" not in pos or (
            H in evidence.selected
            and (not before(pos, "cut", "rebind") or A not in evidence.selected)
        )
    )
    sink_fence_sound = not (
        evidence.committed and A in evidence.selected and before(pos, "barrier", "commit")
    )
    frontier_receipt = not (
        evidence.committed and A in evidence.selected
        and before(pos, "cut", "commit") and before(pos, "commit", "barrier")
        and cfg.mode == "missing_frontier_receipt"
    )
    return {
        "same_policy": evidence.policy_matched,
        "boundary_and_event_order": structure and cfg.mode != "deferred_effect",
        "in_scope_effect": cfg.disclosure,
        "complete_mediation_trusted_runtime": cfg.mediated,
        "authentic_evidence_and_durable_monotone_epoch": cfg.evidence_authentic and cfg.mode != "rollback",
        "live_issuance_and_reads": evidence.reads_live,
        "fence_A5_sound_support": evidence.true_sources <= evidence.fence_support,
        "complete_mandatory_use_in_every_witness": support_complete,
        "support_alignment": evidence.required == evidence.fence_support,
        "paper2_A5_fence": sink_fence_sound and frontier_receipt,
        "paper2_A6_manifest": coverage,
        "paper2_A7_reconciled_trace": token_complete,
        "paper2_A8_exact_rebind": rebind_exact,
    }


COMMON_KEYS = (
    "same_policy", "boundary_and_event_order", "in_scope_effect",
    "complete_mediation_trusted_runtime", "authentic_evidence_and_durable_monotone_epoch",
    "live_issuance_and_reads", "fence_A5_sound_support",
    "complete_mandatory_use_in_every_witness", "support_alignment",
)
RQ_KEYS = ("paper2_A5_fence", "paper2_A6_manifest", "paper2_A7_reconciled_trace", "paper2_A8_exact_rebind")


def assess(trace):
    ev = inspect(trace)
    assumptions = audit(trace, ev)
    part9, part10 = ietf_part9(ev), ietf_part10(ev)
    return ev, assumptions, {
        "PARS": fence_pars(ev),
        "CTA": paper1_safety(ev),
        "RQ_at_ack": paper2_quiescence_at(trace, ev, "ack"),
        "RQ_at_certificate": paper2_quiescence_at(trace, ev, "cert"),
        "IETF9_profile": part9,
        "IETF10_profile": part10,
        "IETF_joint_profile": part9 and part10,
    }
