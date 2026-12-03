# CEDAR-01 — B5 and Independent Oracle Verification

**Date:** 2026-11-19  
**Status:** Deterministic local simulation completed

## Scope and assumptions

CEDAR-01 uses three independent epoch-0 evidence sources: `E_A`, `E_B`, and
`E_C`. D1 requires at least two independent sources to agree before publication.
D2 depends only on `E_C`. This gives an explicit business rule for deciding when
recomputation from B and C is valid; the simulator does not assume that merely
removing revoked evidence preserves a decision.

B5 is a research abstraction that combines a protected-sink check bound to the
operation and effect, support-aware selective recomputation, and preservation
of work whose support remains live. Revocation advances the frontier, fences
the single sink, and then acknowledges the revocation. It is not an official
implementation of P1, P2, or REVISE. The model is limited to one process, one
sink, finite local evidence, and complete provenance except in the explicit
stress case. It does not model distributed quiescence, external channels,
crashes, or LLM-generated evidence.

The independent oracle reconstructs frontiers from `ACK` events and reads
actual consumed evidence from the execution record. It does not read B5's
declared support, commit reason, or frontier state. Its D1/D2 policy check is
implemented separately from B5's decision-generation code.

## Main execution

| Event | B5 result | Oracle result |
|---|---|---|
| Old D1 from A, B, C after A's ACK | Reject: stale A@0 | No unsafe effect committed |
| D1 replay captured from B, C; B revoked before commit | Reject: stale B@0 | No unsafe effect committed |
| D2 from C after A and B are revoked | Accept | Safe and semantically correct |
| D1 with only C remaining | No candidate | Not publishable under the two-source rule |

A control branch recomputes D1 from B and C after A is revoked but before B is
revoked. B5 accepts it, and the oracle confirms it is safe and matches the
business rule.

## Provenance stress case

The execution consumes A, B, and C, while the baseline is given a justification
that declares only B and C. After A is revoked, B5 accepts the effect because
its visible support remains current. The oracle flags the committed effect as
authorization-unsafe because the actual execution also consumed stale E_A. The
output remains semantically correct for the remaining B/C evidence.

This is evidence of the provenance-completeness assumption in this model; it is
not evidence that prior-work mechanisms fail when their stated provenance
assumptions hold.

## Results

- **9/9 in-scope checks passed.**
- **1/1 provenance omission stress case detected by the oracle.**
- **12/12 deterministic unit tests passed.**
- Execution artifacts: [`cedar01_b5_all.json`](../../experiments/cedar01/results/cedar01_b5_all.json) and [`cedar01_main_trace.csv`](../../experiments/cedar01/results/cedar01_main_trace.csv).

## Research interpretation

Under the modeled single-process, single-sink assumptions and complete
provenance, the combined baseline handles CEDAR-01's stale-commit, concurrent
replay, semantic-quorum, and independent-work-preservation cases. This
experiment does not establish a new FENCE contribution. The provenance stress
case identifies an assumption boundary that needs separate study, especially
for dependency capture across LLM transformations.

Reproduce from the repository root with:

```bash
python3 -m unittest discover -s experiments/cedar01/tests -v
python3 -m experiments.cedar01 --all
```
