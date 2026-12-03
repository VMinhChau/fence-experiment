# FENCE repository instructions

FENCE is a research prototype for Post-Acknowledgment Revocation Safety (PARS) in long-running agents. Treat research novelty as an open question.

## Start here

- Read the [research context](docs/research_context.md) before changing experiment design or research claims. It maps the current harness to the frozen specification and records which evidence came from this checkout.
- Use the [November 15 literature comparison](docs/literature_comparison.md) for prior-work attribution and the [frozen CEDAR-01 v1 specification](docs/CEDAR-01_specification.md) for the target business rule, event order, and ten-case matrix. Record deviations from v1 in the current research context.
- Inspect the affected modules and use their current entry points. `main.py` runs the existing agent experiments. `experiments/cedar01/` runs the deterministic B5 experiment independently.

## Implementation and research integrity

- Keep CEDAR-01 and its experimental baselines under `experiments/cedar01/`. Preserve the behavior of the existing FENCE and agent experiments when changing CEDAR-01.
- Keep the oracle independent of B5's validation functions. Use separately captured actual reads, authoritative events, and a separately implemented business rule. Use the same inputs, policy, event order, available metadata, and sink coverage across compared baselines.
- Treat missing or ambiguous provenance as unknown. Reject the affected commit unless verified recovery establishes valid provenance under the frozen specification.
- State the revocation contract and linearization point. Distinguish the root cut, a local sink barrier and ACK, and a distributed P2 quiescence certificate. Evaluate immediate source revocation and bounded derived reservations under their respective policies.
- Preserve commit-time authorization checks. For atomicity claims, order validation and the protected write together with the revoke barrier. Exact authorization rebind preserves the operation and effect envelope. Recompute a decision when the evidence set used to produce it changes.
- Establish deterministic coverage before adding LLM integration. Use the experiment's [run commands](experiments/cedar01/README.md) when evaluating CEDAR-01 changes.
- Report expected outcomes and observed results with their source, scope, and counts. Record event order, commit reasons, oracle findings, and preservation of eligible work. Distinguish scenario runs, checks, and unit tests, and label stress cases that violate baseline assumptions.
- Use P1 v2 CommitGate and its own evidence when comparing current prior work. Attribute commit-time validation, fencing before ACK, AND/OR support, and preservation of independently supported work as applicable. Describe B5 as a locally constructed abstraction and ground any novelty claim in direct evidence.
