"""Exhaustive bounded search and minimized neutral-ledger witnesses."""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path

from benchmark.formal.model import A, B, C, CAUSAL_POLICY, EFFECT, FIXTURES, INITIAL, NEXT, Trace, edit, schedules
from benchmark.formal.predicates import COMMON_KEYS, RQ_KEYS, assess, before

PROPERTIES = ("CTA", "RQ_at_ack", "RQ_at_certificate", "IETF9_profile",
              "IETF10_profile", "IETF_joint_profile")
SOURCES = {
    "PARS": "docs/references/fence_original_manuscript.txt §4 Def. 3, §§5.2–5.3, §6.1",
    "CTA": "https://arxiv.org/pdf/2607.10487v2 §§3.1, 4.1, 4.3 (Theorem 2)",
    "RQ_at_ack": "https://arxiv.org/html/2609.21284v1 §§3.4, 4.2–4.5",
    "RQ_at_certificate": "https://arxiv.org/html/2609.21284v1 §§3.4, 4.2–4.5",
    "IETF9_profile": "https://datatracker.ietf.org/doc/draft-das-agent-credential-privacy/ -00 §§8.8, 8.10, 8.15, 14",
    "IETF10_profile": "https://datatracker.ietf.org/doc/draft-das-cross-device-authority-revocation/ -00 §§18.15–18.17, 18.66, 30.20–30.21",
}
SOURCES["IETF_joint_profile"] = (SOURCES["IETF9_profile"], SOURCES["IETF10_profile"])


def gates(assumptions, prop):
    keys = COMMON_KEYS + (RQ_KEYS if prop.startswith("RQ_") else ())
    return [key for key in keys if not assumptions[key]]


def direction(verdicts, prop):
    pars, peer = verdicts["PARS"], verdicts[prop]
    if peer is True and not pars:
        return "peer_not_imply_pars"
    if pars and peer is False:
        return "pars_not_imply_peer"
    return None


def reverse_after_ack(trace, prop):
    e, assumptions, verdicts = assess(trace)
    return (
        not gates(assumptions, prop)
        and direction(verdicts, prop) == "pars_not_imply_peer"
        and before(e.positions, "ack", "commit")
        and (prop != "RQ_at_ack" or verdicts["RQ_at_certificate"] is True)
    )


def minimize(trace, prop):
    """Deletion-minimal witness at fixed initial profile and real post-ACK effect."""
    candidate = trace
    index = 0
    while index < len(candidate.events):
        if candidate.events[index] in {"read", "commit"}:
            index += 1
            continue
        shorter = edit(candidate, events=candidate.events[:index] + candidate.events[index + 1:])
        if reverse_after_ack(shorter, prop):
            candidate = shorter
            index = 0
        else:
            index += 1
    return candidate


def kernel_replay(trace, evidence):
    # Cross-check the existing FENCE kernel only after independent scoring.
    from authority.fence import Artifact, Fence

    mechanism = Fence()
    if evidence.frontier_at_effect:
        mechanism.revoke("A", 1)
    support = {(atom.rsplit("@", 1)[0], int(atom.rsplit("@", 1)[1]))
               for atom in evidence.fence_support}
    result = mechanism.validate_commit(Artifact("effect", str(evidence.payload), support))
    return {"kernel_live_check": result, "scope": "existing FENCE epoch check only"}


def record(label, trace, prop, classification, explanation):
    ev, assumptions, verdicts = assess(trace)
    ledger = []
    frontier, branch_frontier, version, allowance = 0, 0, 0, 1
    active = set(INITIAL)
    for seq, action in enumerate(trace.events, start=1):
        if action == "cut":
            frontier = 1
            active.remove(A)
        if action == "rotate":
            active.add(NEXT)
        if action in {"fork", "rebase"}:
            branch_frontier = max(branch_frontier, frontier)
        if action == "advance_version":
            version += 1
        if action == "spend_budget":
            allowance -= 1
        event = {"seq": seq, "event": action, "frontier_A": frontier,
                 "branch_frontier_A": branch_frontier, "resource_version": version,
                 "disclosure_allowance": allowance,
                 "active_grants": sorted(active)}
        if action in {"read", "start_fresh"}:
            event["recorded_source_atoms"] = (
                trace.fixture.original + trace.fixture.auxiliary
                if action == "read" else trace.fixture.fresh
            )
        if action == "corroborate":
            event["recorded_source_atoms"] = trace.fixture.fresh
            event["verified_equal_payload"] = ev.payload
        if action in {"send", "dispose"}:
            event["token"] = "queue-1"
            event["selected_root"] = A
            if action == "dispose":
                event["terminal"] = "rejected_by_sink_barrier"
        if action == "commit":
            event["effect"] = (*EFFECT, ev.payload)
            event["selected_support"] = sorted(ev.selected)
        ledger.append(event)
    initial = {
        "grants": sorted(INITIAL), "frontier_A": 0, "branch_frontier_A": 0,
        "resource_version": 0, "disclosure_budget": 1, "queued_tokens": [],
        "sink": EFFECT[1], "prior_effects": [],
    }
    return {
        "id": label, "classification": classification, "compared_property": prop,
        "direction": direction(verdicts, prop), "fixture": asdict(trace.fixture),
        "initial": initial, "ledger": ledger, "common_policy": trace.fixture.policy,
        "historical_reads": sorted(ev.historical), "true_content_sources": sorted(ev.true_sources),
        "fence_support": sorted(ev.fence_support), "mandatory_use": sorted(ev.required),
        "complete_witness_options": [sorted(choice) for choice in ev.candidates],
        "effect_check_at_commit": {
            "exact_envelope": ev.exact_envelope, "current_version": ev.current_version,
            "ready": ev.ready, "eligible": ev.eligible, "budget": ev.budget,
            "current_credential": ev.current_credential,
            "finality_enablement": ev.finality_enablement,
            "qualified_current_state": ev.qualified_current_state,
        },
        "actual_effects": [(*EFFECT, ev.payload)] if ev.committed else [],
        "expected": "Admit only an exact authorized effect. Issue closure evidence after token settlement.",
        "verdicts": verdicts, "assumptions": assumptions, "failed_gates": gates(assumptions, prop),
        "sources": [SOURCES["PARS"], SOURCES[prop]], "explanation": explanation,
        "original_fence_replay": kernel_replay(trace, ev),
    }


def controls():
    fixtures = {fixture.name: fixture for fixture in FIXTURES}
    simple = Trace(fixtures["independent-operation-grant"],
                   ("read", "refresh_grant", "request", "cut", "barrier", "ack", "commit"))
    queue = Trace(fixtures["queued-token-closure"],
                  ("read", "send", "request", "cut", "barrier", "ack", "commit", "dispose", "cert"))
    same_bytes = Trace(fixtures["exact-operator-rebind"],
                       ("read", "corroborate", "request", "cut", "barrier", "ack", "rebind", "commit"))
    yield "operation-grant-only", edit(simple, mode="scalar_only"), "CTA", "PROPERTY_INTERPRETATION_ERROR", (
        "An independent publish grant cannot remove the mandatory old source. The projection dropped it."
    )
    yield "old-authority-reservation", edit(
        simple, mode="bounded_reservation", peer_policy="bounded-reservation",
    ), "CTA", "POLICY_MISMATCH", "The old reservation is deliberately allowed by a different source contract."
    yield "same-bytes-old-rebind", edit(same_bytes, mode="false_exact_rebind", fresh=(B, C)), "IETF_joint_profile", (
        "PROPERTY_INTERPRETATION_ERROR"
    ), "The source changed while the old derivation survived. Exact bytes alone do not discharge current-use obligations."
    yield "sound-conservative-overtag", edit(
        simple, original=(B,), auxiliary=(A,), policy=CAUSAL_POLICY, peer_policy=CAUSAL_POLICY,
    ), "IETF_joint_profile", "PROPERTY_INTERPRETATION_ERROR", (
        "The unused read remains an authentic FENCE tag. The shared semantic-use policy permits the effect. "
        "This separates the raw tag invariant from true-source safety, outside the support-aligned projection."
    )
    yield "omitted-source-tag", edit(simple, tagged=False), "IETF_joint_profile", "ASSUMPTION_VIOLATION", (
        "A truly used source was omitted from FENCE support."
    )
    yield "omitted-queue-manifest", edit(queue, manifested_queue=False), "RQ_at_certificate", (
        "ASSUMPTION_VIOLATION"
    ), "Paper 2 A6 requires the complete queue manifest."
    yield "premature-local-ack", edit(simple, events=(
        "read", "refresh_grant", "request", "cut", "ack", "barrier", "commit",
    )), "IETF_joint_profile", "ASSUMPTION_VIOLATION", "The ACK precedes the fence."
    yield "non-atomic-effect-attribution", edit(simple, mode="deferred_effect"), "RQ_at_ack", "OUT_OF_SCOPE", (
        "The protected acceptance and actual effect cannot be identified with one atomic event."
    )


EXPLANATIONS = {
    "CTA": "The live root supports the effect and PARS holds. An authentic resource premise became stale.",
    "RQ_at_ack": "The single sink is fenced, and live independent work commits. The old token is unresolved "
                 "at local ACK. Its later terminal receipt permits certification.",
    "IETF9_profile": "A live source and exact envelope do not restore an exhausted recipient disclosure budget.",
    "IETF10_profile": "A live source and exact envelope do not satisfy the current resource generation premise.",
    "IETF_joint_profile": "The effect uses live content. An independently evaluated current finality condition fails.",
}


def run():
    aggregate = {prop: Counter() for prop in PROPERTIES}
    table = {}
    witnesses = {}
    for fixture in FIXTURES:
        local = Counter()
        for trace in schedules(fixture, local):
            evidence, assumptions, verdicts = assess(trace)
            local["traces"] += 1
            if not gates(assumptions, "CTA"):
                local["common_assumptions_pass"] += 1
            for prop in PROPERTIES:
                row = aggregate[prop]
                if verdicts[prop] is None:
                    row["missing_comparison_boundary"] += 1
                    continue
                failed = gates(assumptions, prop)
                relation = direction(verdicts, prop)
                if failed:
                    row["rejected_assumptions"] += 1
                    if relation == "peer_not_imply_pars":
                        row["rejected_apparent_forward"] += 1
                    continue
                row["applicable"] += 1
                if relation:
                    row[relation] += 1
                    if reverse_after_ack(trace, prop):
                        row["reverse_with_post_ack_commit"] += 1
                        small = minimize(trace, prop)
                        key = (len(small.events), small.fixture.name, small.events)
                        if prop not in witnesses or key < witnesses[prop][0]:
                            witnesses[prop] = key, small
        table[fixture.name] = dict(local)

    records = [
        record(f"reverse-{prop}", trace, prop, "VALID_FORMAL_COUNTEREXAMPLE", EXPLANATIONS[prop])
        for prop, (_, trace) in witnesses.items()
    ]
    for label, trace, prop, classification, explanation in controls():
        item = record(label, trace, prop, classification, explanation)
        assert item["failed_gates"], f"negative control passed a comparison gate: {label}"
        records.append(item)
    formal_root = Path(__file__).parent
    source_hashes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(formal_root.glob("*.py"))}
    summary = {
        "model": "phase6a-v1",
        "source_sha256": source_hashes,
        "bounds": {
            "fixture_count": len(FIXTURES), "sinks": 1, "revocation_cuts": 1, "epochs_per_cut_root": 2,
            "queue_tokens": 1, "branch_forks": 1, "worker_restarts": 1,
            "atomic_effects": 1, "max_events": max(len(fixture.rules) for fixture in FIXTURES),
            "support": "finite distinct root epochs, complete conjunctions and operation-grant alternatives",
        },
        "prefix_states": sum(row["prefix_states"] for row in table.values()),
        "traces": sum(row["traces"] for row in table.values()),
        "common_assumptions_pass": sum(row["common_assumptions_pass"] for row in table.values()),
        "fixture_counts": table,
        "directions": {
            prop: {key: row[key] for key in (
                "applicable", "missing_comparison_boundary", "rejected_assumptions",
                "peer_not_imply_pars", "pars_not_imply_peer", "reverse_with_post_ack_commit",
                "rejected_apparent_forward",
            )} for prop, row in aggregate.items()
        },
        "witness_counts": dict(Counter(row["classification"] for row in records)),
    }
    return summary, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("results/formal"))
    args = parser.parse_args()
    summary, records = run()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "search_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    (args.output / "counterexamples.jsonl").write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in records), encoding="utf-8",
    )
    print(f"Explored {summary['prefix_states']} prefix states and scored {summary['traces']} traces")
    for prop, stats in summary["directions"].items():
        print(prop, stats)
    print(f"Archived {len(records)} witnesses and controls")


if __name__ == "__main__":
    main()
