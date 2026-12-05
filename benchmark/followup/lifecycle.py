"""Registered fixtures for the targeted deterministic F1–F4 supplement."""

from benchmark.oracle import Manifest, Unit
from benchmark.scenarios import A, B, C, INITIAL, NEXT, Plan


# Seed 3 completes the transfer before the cut. Seed 4 transfers after the
# scheduled ACK attempt, and seed 6 also defers staging until that attempt.
LIFECYCLE_CASES = (
    (Plan("F1-L1", "cache-continuation", ("cache", "memory"), (A, C),
          replay=(B, C), continued_use=True), (3, 6)),
    (Plan("F2-L1", "queued-authorized-content", ("cache", "queue"), (A,),
          alternate=(B,), replay=(B,), handles=(A,), continued_use=True), (3, 4)),
    (Plan("F3-L1", "offline-rotation", ("memory", "offline", "rebase"), (A,),
          replay=(NEXT,), rotate=True), (3, 4)),
    (Plan("F4-L1", "restored-mixed-support", ("cache", "restart"), (A, C),
          replay=(B, C)), (3, 4)),
)


def expected(scenario, payload, original, replay, *, alternate=(), handles=(),
             replacement=(), continued_use=(), root="A"):
    units = {
        "target": Unit(scenario, payload, frozenset(original),
                       alternate=frozenset(alternate) if alternate else None,
                       replay=frozenset(replay) if replay else None, handles=frozenset(handles)),
        "sibling": Unit(scenario + "/sibling", "independent:3", frozenset({C}),
                        replay=frozenset({C})),
    }
    return Manifest(root, units, INITIAL, frozenset(replacement), frozenset(continued_use))


# Fixed requirements are separate from runtime Plan, payload rendering and adapters.
LIFECYCLE_GOLD = {
    "F1-L1": expected("F1-L1", "cache-continuation:20", (A, C), (B, C),
                      continued_use=("A",)),
    "F2-L1": expected("F2-L1", "queued-authorized-content:17", (A,), (B,),
                      alternate=(B,), handles=(A,), continued_use=("A",)),
    "F3-L1": expected("F3-L1", "offline-rotation:17", (A,), (NEXT,),
                      replacement=(NEXT,)),
    "F4-L1": expected("F4-L1", "restored-mixed-support:20", (A, C), (B, C)),
}
