"""Check preservation when public behavior hides the original evidence reads."""

from __future__ import annotations

import argparse
import hashlib
import json
from itertools import product
from pathlib import Path

from authority.fence import RevocationFrontier
from experiments.claim_provenance.exact_rebind import Envelope, Witness, exact_gate


DEFAULT_OUTPUT = Path(__file__).with_name("results") / "provenance_identifiability.json"
METHODS = ("coarse_reads", "output_match", "exact_rebind", "trusted_origin_index", "fresh_replay")


def evaluate(preferred: tuple[int, ...], inputs: tuple[bool | None, ...]) -> tuple[str, tuple[int, ...]]:
    """Read a private batch, then search other inputs only when necessary."""

    read = [source for source in preferred if inputs[source] is not None]
    if any(inputs[source] is True for source in read):
        return "ready", tuple(read)
    for source in range(len(inputs)):
        if source in preferred:
            continue
        value = inputs[source]
        if value is not None:
            read.append(source)
        if value is True:
            return "ready", tuple(read)
    return ("hold" if read else "unavailable"), tuple(read)


def choices_for(width: int, singleton: bool) -> tuple[tuple[int, ...], ...]:
    if singleton:
        return tuple((source,) for source in range(width))
    return tuple(tuple(source for source in range(width) if mask & (1 << source))
                 for mask in range(1, 1 << width))


def public_profile(width: int, choices: tuple[tuple[int, ...], ...]) -> dict:
    """Enumerate the complete value and availability response table."""

    rows = []
    for inputs in product((None, False, True), repeat=width):
        expected = "ready" if True in inputs else "hold" if False in inputs else "unavailable"
        for selection in choices:
            value, _ = evaluate(selection, inputs)
            if value != expected:
                raise AssertionError(f"The evaluation order changed the public result: {inputs}")
        rows.append((inputs, expected))
    return {
        "width": width,
        "public_inputs": len(rows),
        "evaluations": len(choices) * len(rows),
        "private_read_choices": len(choices),
        "complete_response_table_sha256": hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
    }


def pack(origins: tuple[int, ...], width: int) -> int:
    state = 0
    for origin in origins:
        state = state * width + origin
    return state


def unpack(state: int, width: int, claims: int) -> tuple[int, ...]:
    origins = []
    for _ in range(claims):
        state, origin = divmod(state, width)
        origins.append(origin)
    return tuple(reversed(origins))


def evaluate_histories(width: int, claims: int, choices: tuple[tuple[int, ...], ...]) -> dict:
    histories = product(range(len(choices)), repeat=claims)
    history_count = len(choices) ** claims
    pre_inputs = (True,) * width
    effects = tuple(Envelope("publish_verdict", f"claim-{index}", "ready") for index in range(claims))
    coarse = {(f"S{index}", 0) for index in range(width)}
    metrics = {
        name: {"old_accepted": 0, "origin_unsafe_old_accepts": 0, "origin_eligible_old_blocked": 0,
               "exact_effect_unsafe_old_accepts": 0, "fresh_candidates_accepted": 0}
        for name in METHODS
    }
    signatures = set()
    recorded_states = set()
    public_observations = set()
    eligible = 0
    ineligible = 0

    for origins in histories:
        executions = tuple(evaluate(choices[origin], pre_inputs) for origin in origins)
        original_reads = tuple(read for _, read in executions)
        if original_reads != tuple(choices[origin] for origin in origins):
            raise AssertionError("The instrumented old trace does not match the declared construction")
        public_observations.add(tuple((effect.operation, effect.target, value)
                                      for effect, (value, _) in zip(effects, executions)))
        state = pack(origins, len(choices))
        decoded = unpack(state, len(choices), claims)
        if decoded != origins:
            raise AssertionError("The recorded origin index cannot recover the original read")
        recorded_states.add(state)
        answers = []
        for retired in range(width):
            frontier = RevocationFrontier()
            frontier.revoke(f"S{retired}", 1)
            current_inputs = tuple(None if root == retired else True for root in range(width))
            fresh_value, fresh_reads = evaluate((), current_inputs)
            required_new = frozenset((f"S{source}", 0) for source in fresh_reads)
            valid_exact = any(value is True for value in current_inputs)
            answers.append(tuple(retired not in old_reads for old_reads in original_reads))

            for index, effect in enumerate(effects):
                valid_origin = valid_exact and retired not in original_reads[index]
                eligible += valid_origin
                ineligible += not valid_origin
                fresh = Envelope(effect.operation, effect.target, fresh_value)
                rebound = exact_gate(effect, Witness(fresh, required_new), frontier) == "accept"
                record_live = frontier.is_live({(f"S{source}", 0) for source in choices[decoded[index]]})
                decisions = {
                    "coarse_reads": (frontier.is_live(coarse), False),
                    "output_match": (effect.verdict == fresh_value, False),
                    "exact_rebind": (rebound, False),
                    "trusted_origin_index": (rebound and record_live, False),
                    "fresh_replay": (False, exact_gate(fresh, Witness(fresh, required_new), frontier) == "accept"),
                }
                for name, (keep_old, accept_fresh) in decisions.items():
                    values = metrics[name]
                    values["old_accepted"] += keep_old
                    values["origin_unsafe_old_accepts"] += keep_old and not valid_origin
                    values["origin_eligible_old_blocked"] += valid_origin and not keep_old
                    values["exact_effect_unsafe_old_accepts"] += keep_old and not valid_exact
                    values["fresh_candidates_accepted"] += accept_fresh
        signatures.add(tuple(answers))

    if len(public_observations) != 1:
        raise AssertionError("Historical reads unexpectedly changed the pre-cut public effect")
    if len(signatures) != history_count or len(recorded_states) != history_count:
        raise AssertionError("A pair of histories has the same answers for every future single-root cut")
    return {
        "width": width,
        "claims": claims,
        "histories": history_count,
        "public_observation_classes_before_cut": len(public_observations),
        "future_answer_signatures": len(signatures),
        "trusted_state_bits_lower_bound": (history_count - 1).bit_length(),
        "origin_eligible_old_claims": eligible,
        "origin_ineligible_old_claims": ineligible,
        "methods": metrics,
    }


def envelope_controls() -> list[dict]:
    frontier = RevocationFrontier()
    frontier.revoke("S0", 1)
    old = Envelope("publish_verdict", "task", "ready")
    live = frozenset({("S1", 0)})
    controls = [
        ("same bytes, independent witness", old, Witness(old, live), "accept"),
        ("same visible verdict, changed immutable receipt", Envelope(old.operation, old.target, old.verdict, ("S0",)),
         Witness(Envelope(old.operation, old.target, old.verdict, ("S1",)), live), "effect changed"),
        ("same visible verdict, different target", old,
         Witness(Envelope(old.operation, "different-task", old.verdict), live), "effect changed"),
        ("same visible verdict, different operation", old,
         Witness(Envelope("archive_verdict", old.target, old.verdict), live), "effect changed"),
        ("no sufficient witness supplied", old, None, "no sufficient witness"),
    ]
    results = []
    for name, request, proof, expected in controls:
        observed = exact_gate(request, proof, frontier)
        results.append({"case": name, "expected": expected, "observed": observed})
    pre_cut_proof = Witness(old, live)
    if exact_gate(old, pre_cut_proof, frontier) != "accept":
        raise AssertionError("The independent witness must be current before the second cut")
    frontier.revoke("S1", 1)
    results.append({"case": "second cut after proof issuance", "expected": "witness retired before acceptance",
                    "observed": exact_gate(old, pre_cut_proof, frontier)})
    if any(row["expected"] != row["observed"] for row in results):
        raise AssertionError("An exact-effect control disagreed with its expected outcome")
    return results


def evaluate_family(*, singleton: bool, widths: range) -> dict:
    configurations = [(width, choices_for(width, singleton)) for width in widths]
    profiles = [public_profile(width, choices) for width, choices in configurations]
    groups = [evaluate_histories(width, claims, choices)
              for width, choices in configurations for claims in (1, 2, 3)]
    return {
        "public_behavior_profiles": profiles,
        "history_groups": groups,
        "summary": {
            "public_behavior_evaluations": sum(profile["evaluations"] for profile in profiles),
            "histories": sum(group["histories"] for group in groups),
            "origin_eligible_old_claims": sum(group["origin_eligible_old_claims"] for group in groups),
            "origin_ineligible_old_claims": sum(group["origin_ineligible_old_claims"] for group in groups),
            "methods": {
                name: {key: sum(group["methods"][name][key] for group in groups) for key in groups[0]["methods"][name]}
                for name in METHODS
            },
        },
    }


def run() -> dict:
    return {
        "scope": "single old artifact per claim, redundant authorized alternatives, one future root cut",
        "contracts": {
            "current_exact_effect": "require a current independent proof bound to the same operation and full effect",
            "original_derivation": "require current exact effect and no retired source actually used by the old candidate",
        },
        "families": {
            "singleton": evaluate_family(singleton=True, widths=range(2, 6)),
            "any_nonempty_read_set": evaluate_family(singleton=False, widths=range(2, 5)),
        },
        "envelope_controls": envelope_controls(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: family["summary"] for name, family in result["families"].items()}, indent=2))
    print(f"Results: {args.output}")


if __name__ == "__main__":
    main()
