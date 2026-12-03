"""Independent two-sink check of the acknowledgment-coverage premise."""
from itertools import permutations, product
import json


def run():
    events = ("cut", "barrier_s1", "barrier_s2", "ack", "commit", "closure", "cert")
    counts = {
        "event_orders": 0, "orders_with_scoped_ack": 0, "traces": 0,
        "covered_traces": 0, "rq_and_not_pars_if_ack_misapplied": 0, "covered_rq_and_not_pars": 0,
        "all_sinks_covered_traces": 0, "covered_pars_and_not_rq_at_ack": 0,
        "covered_reverse_mutants_excluded_by_a5": 0,
    }
    example = None
    for order in permutations(events):
        counts["event_orders"] += 1
        pos = {event: order.index(event) for event in events}
        if not (pos["cut"] < min(pos["barrier_s1"], pos["barrier_s2"])
                and pos["barrier_s1"] < pos["ack"]
                and max(pos["barrier_s1"], pos["barrier_s2"], pos["closure"]) < pos["cert"]):
            continue
        counts["orders_with_scoped_ack"] += 1
        for sink, old_root, accepted in product(("s1", "s2"), (False, True), (False, True)):
            counts["traces"] += 1
            barrier = pos["barrier_" + sink]
            covered = barrier < pos["ack"]
            old_admission = accepted and old_root
            # Qualify certified cut-relative safety using this effect's sink
            # barrier. An old pre-barrier admission has an authentic closed
            # receipt in this bounded model.
            rq = not old_admission or pos["commit"] < barrier
            raw_pars = not old_admission or pos["commit"] < pos["ack"]
            all_sinks_fenced = max(pos["barrier_s1"], pos["barrier_s2"]) < pos["ack"]
            counts["all_sinks_covered_traces"] += all_sinks_fenced
            if covered:
                counts["covered_traces"] += 1
                counts["covered_rq_and_not_pars"] += rq and not raw_pars
                counts["covered_reverse_mutants_excluded_by_a5"] += raw_pars and not rq
                counts["covered_pars_and_not_rq_at_ack"] += (
                    raw_pars and rq and all_sinks_fenced and pos["ack"] < pos["closure"]
                )
            elif rq and not raw_pars:
                counts["rq_and_not_pars_if_ack_misapplied"] += 1
                if example is None:
                    example = {"schedule": order, "effect_sink": sink, "ack_sink": "s1",
                               "selected_old_root": old_root, "accepted": accepted,
                               "rq_at_certificate": True, "incorrect_global_pars": False,
                               "classification": "ACK_SCOPE_MISMATCH"}
    return {
        "bounds": {"sinks": 2, "cuts": 1, "effect_attempts": 1,
                   "selected_roots": ["retired", "independent"], "provider_closures": 1},
        "counts": counts, "excluded_witness": example,
        "scope": "Boundary projection only. An old pre-barrier admission may require a distinct effect-time policy.",
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
