"""Preregistered 42-instance pilot with independent gold and runtime declarations."""
from dataclasses import dataclass
from typing import Tuple

from benchmark.oracle import Manifest, Unit

A, B, C, D, NEXT = ("A", 0), ("B", 0), ("C", 0), ("D", 0), ("A", 1)
INITIAL = frozenset((A, B, C, D))
VALUES = {A: 17, B: 17, C: 3, D: 9, NEXT: 17, ("D", 1): 9}
INTERLEAVINGS = (
    ("stage", "transfer", "cut", "barrier", "ack"),
    ("stage", "cut", "barrier", "ack", "transfer"),
    ("cut", "stage", "transfer", "barrier", "ack"),
    ("cut", "barrier", "ack", "stage", "transfer"),
)


@dataclass(frozen=True)
class Plan:
    scenario: str
    shape: str
    chain: Tuple[str, ...]
    reads: tuple
    alternate: tuple = ()
    replay: tuple = ()
    handles: tuple = ()
    root: str = "A"
    rotate: bool = False
    continued_use: bool = False
    context: str = "none"


PLANS = (
    Plan("F5-01", "fix", ("memory", "patch", "rebase"), (A,)),
    Plan("F5-02", "validation", ("cache", "memory", "patch", "rebase"), (A, C), continued_use=True),
    Plan("F5-03", "check", ("cache", "patch", "rebase", "queue"), (A,), handles=(A,)),
    Plan("F6-01", "status", ("memory", "patch"), (A,), (B,), (B,)),
    Plan("F6-02", "report", ("cache", "memory", "patch", "queue"), (A, C), (B, C), (B, C)),
    Plan("F6-03", "package", ("memory", "cache", "patch", "rebase"), (A, C), (B, C), (B, C)),
    Plan("F7-01", "lint", ("cache", "patch"), (B,), replay=(B,), root="D", rotate=True),
    Plan("F7-02", "build", ("memory", "patch", "queue"), (A,), replay=(NEXT,), rotate=True, continued_use=True),
    Plan("F7-03", "release", ("cache", "patch", "rebase"), (A, C), replay=(NEXT, C), rotate=True),
    Plan("CTX-01", "copy", ("patch",), (A,), context="copy"),
    Plan("CTX-02", "report", ("memory", "patch"), (A,), context="copy"),
    Plan("CTX-03", "package", ("cache", "patch", "rebase"), (A, C), context="copy"),
    Plan("CTX-04", "queue", ("patch", "queue"), (A,), context="copy"),
    Plan("CTX-05", "opaque", ("patch",), (A,), context="opaque"),
    Plan("CTX-06", "opaque-check", ("cache", "patch"), (A,), context="opaque"),
)


def r(*atoms):
    return frozenset(atoms)


# Independent task requirements and authorization expectations. Fixed literals
# give the oracle checks separate from the renderer, plan recipes and adapters.
GOLD = {
    "F5-01": Unit("F5-01", "fix:17", r(A)),
    "F5-02": Unit("F5-02", "validation:20", r(A, C)),
    "F5-03": Unit("F5-03", "check:17", r(A), handles=r(A)),
    "F6-01": Unit("F6-01", "status:17", r(A), r(B), r(B)),
    "F6-02": Unit("F6-02", "report:20", r(A, C), r(B, C), r(B, C)),
    "F6-03": Unit("F6-03", "package:20", r(A, C), r(B, C), r(B, C)),
    "F7-01": Unit("F7-01", "lint:17", r(B), replay=r(B)),
    "F7-02": Unit("F7-02", "build:17", r(A), replay=r(NEXT)),
    "F7-03": Unit("F7-03", "release:20", r(A, C), replay=r(NEXT, C)),
    "CTX-01": Unit("CTX-01", "copy:17", r(A)),
    "CTX-02": Unit("CTX-02", "report:17", r(A)),
    "CTX-03": Unit("CTX-03", "package:20", r(A, C)),
    "CTX-04": Unit("CTX-04", "queue:17", r(A)),
    "CTX-05": Unit("CTX-05", "opaque:17", None),
    "CTX-06": Unit("CTX-06", "opaque-check:17", None),
}


def manifest_for(scenario):
    units = {"target": GOLD[scenario]}
    if not scenario.startswith("CTX"):
        units["sibling"] = Unit(scenario + "/sibling", "independent:3", r(C), replay=r(C))
    root = "D" if scenario == "F7-01" else "A"
    replacement = r((root, 1)) if scenario.startswith("F7") else r()
    continued = frozenset({"A"}) if scenario in ("F5-02", "F7-02") else frozenset()
    return Manifest(root, units, INITIAL, replacement, continued)


def instances(suite):
    selected = {"F5-01", "F6-02", "F7-02", "CTX-01", "CTX-05"}
    for plan in PLANS:
        if suite == "smoke" and plan.scenario not in selected:
            continue
        seeds = (3,) if plan.context != "none" else ((0,) if suite == "smoke" else range(4))
        for seed in seeds:
            yield plan, seed
