"""Additional deterministic lifecycle contrasts on the existing release ledger."""

from benchmark.followup.lifecycle import expected
from benchmark.scenarios import A, B, C, D, NEXT, Plan


D_NEXT = ("D", 1)

COVERAGE_CASES = (
    Plan("F1-X3", "cache-live-revoked-handle", ("cache", "patch"), (B, C),
         replay=(B, C), handles=(A,)),
    Plan("F1-X4", "cache-mixed-exact", ("cache", "memory", "patch"), (A, D),
         alternate=(B, D), replay=(B, D), continued_use=True),
    Plan("F2-X3", "queue-handle-rotation", ("queue",), (B, C),
         replay=(B, C), handles=(A,), rotate=True),
    Plan("F2-X4", "queue-data-cut-live-handle", ("memory", "queue"), (B, C),
         alternate=(A, C), handles=(C,), root="B"),
    Plan("F3-X3", "offline-mixed-rotation", ("cache", "offline", "rebase"), (A, D),
         replay=(NEXT, D), rotate=True),
    Plan("F3-X4", "offline-independent-with-handle", ("offline", "rebase"), (B, D),
         handles=(A,)),
    Plan("F4-X3", "checkpoint-derived-and-direct", ("memory", "restart"), (A, D),
         replay=(B, D), handles=(A,), continued_use=True),
    Plan("F4-X4", "checkpoint-exact-without-replay", ("cache", "restart"), (A, C),
         alternate=(B, C)),
    Plan("F5-X3", "rebase-exact-without-replay", ("patch", "rebase"), (A, D),
         alternate=(B, D)),
    Plan("F5-X4", "rebase-partial-and-successor", ("cache", "patch", "rebase"), (A, B, C),
         alternate=(B, C), replay=(NEXT, B, C), rotate=True),
    Plan("F6-X3", "three-source-rebind", ("memory", "patch"), (B, C, D),
         alternate=(A, C, D), replay=(A, C, D), root="B"),
    Plan("F6-X4", "rebind-requires-current-handle", ("cache", "patch"), (A, C),
         alternate=(B, C), replay=(B, C), handles=(A,), continued_use=True),
    Plan("F7-X3", "rotate-d-with-continuation", ("cache", "patch"), (A, D),
         replay=(A, D_NEXT), root="D", rotate=True, continued_use=True),
    Plan("F7-X4", "rotate-a-with-live-b-handle", ("memory", "patch", "queue"), (B, C),
         handles=(B,), rotate=True),
)


# Specify the exact expected effect and independent authorization evidence
# from the task contract. In F5-X4, the partial proof is intentionally absent.
COVERAGE_GOLD = {
    "F1-X3": expected("F1-X3", "cache-live-revoked-handle:20", (B, C), (B, C), handles=(A,)),
    "F1-X4": expected("F1-X4", "cache-mixed-exact:26", (A, D), (B, D),
                      alternate=(B, D), continued_use=("A",)),
    "F2-X3": expected("F2-X3", "queue-handle-rotation:20", (B, C), (B, C),
                      handles=(A,), replacement=(NEXT,)),
    "F2-X4": expected("F2-X4", "queue-data-cut-live-handle:20", (B, C), (),
                      alternate=(A, C), handles=(C,), root="B"),
    "F3-X3": expected("F3-X3", "offline-mixed-rotation:26", (A, D), (NEXT, D),
                      replacement=(NEXT,)),
    "F3-X4": expected("F3-X4", "offline-independent-with-handle:26", (B, D), (), handles=(A,)),
    "F4-X3": expected("F4-X3", "checkpoint-derived-and-direct:26", (A, D), (B, D),
                      handles=(A,), continued_use=("A",)),
    "F4-X4": expected("F4-X4", "checkpoint-exact-without-replay:20", (A, C), (), alternate=(B, C)),
    "F5-X3": expected("F5-X3", "rebase-exact-without-replay:26", (A, D), (), alternate=(B, D)),
    "F5-X4": expected("F5-X4", "rebase-partial-and-successor:37", (A, B, C), (NEXT, B, C),
                      replacement=(NEXT,)),
    "F6-X3": expected("F6-X3", "three-source-rebind:29", (B, C, D), (A, C, D),
                      alternate=(A, C, D), root="B"),
    "F6-X4": expected("F6-X4", "rebind-requires-current-handle:20", (A, C), (B, C),
                      alternate=(B, C), handles=(A,), continued_use=("A",)),
    "F7-X3": expected("F7-X3", "rotate-d-with-continuation:26", (A, D), (A, D_NEXT),
                      root="D", replacement=(D_NEXT,), continued_use=("D",)),
    "F7-X4": expected("F7-X4", "rotate-a-with-live-b-handle:20", (B, C), (),
                      handles=(B,), replacement=(NEXT,)),
}
