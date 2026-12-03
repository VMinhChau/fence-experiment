# RevokeRace-SE — Benchmark Implementation and Evaluation Plan

**Status · 2026-11-30.** The Original RevokeRace-SE deterministic pilot is complete on 100 main instances and six separate probes under P1/P2 for B1–B12 and V0. The 200-run inherited V2 protocol regression remains valid. Canonical V2 passed C1–C9 mock validation under both policies. The canonical Groq C-suite runs stopped at DNS during provider initialization. Phase 11 remains HOLD. [Pilot scope and results](#10-phase-7--minimal-pilot-benchmark) · [Canonical V2 verification](../../../reports/v2_regression_validation.md#canonical-v2-on-c1c9)

## 0. Mission

Implement and execute a reproducible benchmark to determine whether RevokeRace-SE provides novel empirical findings about authorization revocation in long-running software engineering agents.

Do not assume FENCE is superior to existing mechanisms.

The primary objective is to discover and characterize:

- Post-acknowledgment revocation violations.
- Cross-carrier dependency failures.
- Semantic dependency tracking limitations.
- Unnecessary invalidation of valid work.
- Safety–utility–recovery trade-offs.
- Failure classes shared by multiple mechanisms.

FENCE is one system under evaluation, not the benchmark oracle.

The original F1–F7 benchmark and the Phase 10A semantic revocation track are complementary research tracks. Evaluate benchmark, empirical, evaluation-methodology, formal, method, and integration contributions independently. V2 is the primary mechanism candidate with CONDITIONAL GO status for further validation. Its single canonical implementation is `prompt-channel-closure-v2`. Preserve V0 as the original FENCE reference, all V1 negative findings, and the historical V2 `prompt-channel-closure-v1` evidence. The benchmark remains valuable even if method novelty is not established.

## 1. Mandatory execution rules

1. Inspect the existing repository before modifying code.
2. Preserve existing working implementations.
3. Read the original FENCE draft and its formal definitions.
4. Do not silently change PARS, threat models, or revocation semantics.
5. Do not fabricate experimental results.
6. Do not use projected results from the original draft as observations.
7. Do not intentionally weaken competing mechanisms.
8. Distinguish reproduced mechanisms from approximations.
9. Use identical workloads and policies for comparable experiments.
10. Report negative results, including cases where FENCE performs worse.
11. Use synthetic authorization data and isolated, simulated external services.
12. Never commit API keys, credentials, or private data.

13. Preserve completed runs, original manifests, hashes, and negative results; version any corrected adapter and rerun only affected comparisons with documented justification.
14. Keep original FENCE, experimental variants, and reference approximations distinct. Do not introduce composite baselines or new mechanisms without explicit approval; component ablations of V2 are diagnostic configurations, not new competing methods.
15. Do not silently treat prompt-channel closure as general IFC soundness or infer safety from a missing effect, missing acknowledgment, or indeterminate verdict.

Execution may resume from verified completed phases. After Phase 10A, revisit Phase 9 and Section 18 before deciding whether to enter Phase 11. Record dependencies and blockers rather than restarting completed work automatically.

Execute each phase sequentially. Run its tests before proceeding to the next phase.

If a phase cannot be completed, document the blocker and continue only with independent tasks that remain valid.

## 2. Research questions

### RQ1 — Revocation correctness

Which existing mechanisms prevent post-acknowledgment revocation violations across heterogeneous agent state?

### RQ2 — Compositional safety

Do mechanisms that handle individual carriers correctly remain safe when dependencies cross memory, caches, branches, and tool queues?

### RQ3 — Independent work preservation

How much authorized and functionally correct work survives revocation?

### RQ4 — Recovery efficiency

What are the costs of recovering valid work through rebind, regeneration, rollback, or re-derivation?

### RQ5 — Model-context limitations

How do mechanisms behave when content depends on prior model context that is not represented in external artifact provenance?

### RQ6 — Benchmark novelty

Does RevokeRace-SE reveal a failure class or measurable trade-off not adequately evaluated in previous studies?

### RQ7 — Prompt-channel support soundness and component effects

Under what explicit provenance, mediation, and isolation assumptions does V2 establish support soundness within modeled prompt channels? What independent benefits arise from actual serialized-prompt support binding, context filtering, and isolated recovery, after correcting V0 and V2 fidelity issues?

### RQ8 — Safety–utility–performance trade-offs

How do context size, mixed-support items, dependency depth, and repeated revocations affect semantic safety, authorized task utility, and local and end-to-end execution costs? Compare V2 with faithful applicable baselines and report trade-offs, not only improvements.

### RQ9 — Attribution under revocation

When does revocation restrict the attribution requests needed to refine support? Is the observed limitation specific to the selected V1 method, attribution timing, or policy? Distinguish unavailable attribution from inaccurate attribution and unchanged effective support.

### RQ10 — Mechanism and integration novelty

Does V2's combination of prompt-channel IFC, authorization-aware context isolation, and FENCE commit enforcement address a distinct problem or provide a meaningful advantage relative to verified prior work? Separate this decision from RQ6 benchmark novelty. Phase 10A supplies evidence for these questions and RQ1–RQ6.

## 3. Phase 0 — Repository audit

Inspect:

- Existing source code.
- Agent integration.
- Authority and epoch models.
- Artifact representations.
- Revocation frontier.
- Commit gateway.
- Existing baselines.
- Scenario harness.
- Tests and dependencies.
- Existing experimental logs.

Check the actual installed SDK versions before importing framework-specific classes.

Create:

`reports/repository_audit.md`

For each component, classify its status as:

- IMPLEMENTED
- PARTIAL
- MISSING
- UNVERIFIED

Do not describe a component as implemented unless its behavior has been tested.

Run existing tests and record their results.

For Phase 10A, inventory `SEMANTIC_REVOCATION_EVALUATION_PLAN.md`, semantic reports, V0/V1/V2 adapters, independent oracle, captured requests, effect journals, and source-hash manifests. Verify original FENCE advisory provenance heuristics and step splitting, C3 declared-versus-actual read semantics, V2 `parents=()` and descendant quarantine, and reference-profile LLM adapters. Check existing tests and artifacts before modifying code; mark unavailable or unverified components explicitly.

## 4. Phase 1 — Related-work and baseline specification

Review the following sources:

- Original FENCE draft.
- Commit-Time Authorization for LLM Agents — arXiv:2607.10487.
- Root-Scoped Quiescence under Delegation — arXiv:2609.21284.
- IETF Part 9 — draft-das-agent-credential-privacy.
- IETF Part 10 — draft-das-cross-device-authority-revocation.
- Relevant IFC, rollback, and regeneration mechanisms.

Verify source availability, document versions, and actual technical content.

For each mechanism, document:

- Security property.
- Threat model.
- Assumptions.
- Authorization semantics.
- Dependency representation.
- Commit-time enforcement.
- Revocation acknowledgment semantics.
- Crash and restart behavior.
- Independent-support preservation.
- Recovery behavior.
- Known limitations.
- Existing experimental coverage.

Create:

`reports/baseline_specifications.md`

`reports/related_work_coverage.csv`

Every technical claim must reference a verified source section or implementation.

If a source cannot be accessed, mark the corresponding claims UNVERIFIED.

Extend the related-work matrix for Phase 10A with verified sources on FIDES, LLMbda, APPA, permissive IFC, semantic attribution, dynamic IFC, agent-memory revocation, prompt filtering, and context isolation. Record exact versions and sections; classify implemented adaptations separately from design inspiration and unimplemented upstream algorithms. Compare security scope, support semantics, explicit and implicit channels, pre-inference versus commit enforcement, recovery, and evaluation coverage. Check prior measurements of attribution unavailability, context contamination, and safety–utility–performance trade-offs before claiming novelty.

## 5. Phase 2 — Define common revocation policies

Keep historical provenance separate from current usage authorization.

Define two explicit policies.

### P1 — Strict derived-content revocation

After acknowledgment, an artifact that depends on a revoked authority cannot be used for a protected commit unless its dependency has been legitimately removed through an allowed recovery operation.

This is the primary policy for evaluating FENCE PARS.

### P2 — Access-only revocation

Future access using the revoked authority is prohibited.

Previously generated artifacts remain usable when the source policy explicitly permits continued use.

This is a separate policy-sensitivity experiment.

Do not pool P1 and P2 results.

Do not classify an operation allowed under P2 as a security violation merely because FENCE would reject it under P1.

Document any mechanism that cannot express either policy.

Create:

`benchmark/policies/`

`reports/policy_semantics.md`

For semantic experiments, specify whether each policy permits raw-source access, use of derived context, continued use of existing artifacts, and attribution or regeneration requests. P2 continued use requires an explicit applicable grant; do not treat historical provenance as unrestricted current authority. Apply the same policy to normal inference, recovery, and attribution when applicable. Distinguish a prohibited model request from a prohibited protected effect: original PARS is a post-ACK commit property, not automatically a prohibition on every inference. Record request-time and commit-time validity separately. Report policy mismatch as a distinct outcome.

## 6. Phase 3 — Common benchmark data model

Implement or extend a common representation for:

- Authority identifier.
- Authority epoch.
- Artifact identifier.
- Artifact content.
- Artifact carrier.
- Historical provenance.
- Required current-use dependencies.
- Alternative sufficient supports.
- Branch identifier.
- Revocation event.
- Revocation acknowledgment.
- Protected operation.
- Actual committed effect.
- Execution trace.

Represent alternative supports explicitly:

- AND dependencies.
- OR dependencies.
- Independent sufficient supports.

Do not force every baseline to use FENCE's internal support-set representation.

The benchmark representation is a neutral interface. Each baseline may maintain its own internal state.

Define a common mechanism interface supporting:

- Initialize workload.
- Process scheduled event.
- Request revocation.
- Observe acknowledgment.
- Request protected commit.
- Observe actual effect.
- Retrieve evaluation telemetry.
- Reset state.

### Semantic-track interface extension

Represent declared reads separately from actual serialized model inputs. Record source receipts, context-item IDs and labels, retained and removed channel IDs, request ID and request-time support, response/artifact binding, parent edges, pending requests, attribution estimates and availability, and recovery disposition. Keep historical provenance, possible dependencies, confirmed semantic evidence, and mechanism-selected supports separate. Do not give the mechanism oracle-only ground truth. Use optional typed extensions so reference mechanisms retain their own internal semantics.

## 7. Phase 4 — Independent ground-truth oracle

Implement the oracle before implementing new baselines.

The oracle must not use FENCE's support tracker, live-check implementation, or baseline authorization decisions as ground truth.

### Oracle A — Temporal correctness

Determine independently:

- When revocation was requested.
- When acknowledgment occurred.
- When the protected effect actually committed.
- Which authority epochs were valid at that time.

Use deterministic scheduler events and external service logs.

### Oracle B — Dependency correctness

Use predefined scenario manifests containing:

- Ground-truth source dependencies.
- Historical provenance.
- Mandatory current-use dependencies.
- Alternative sufficient supports.
- Applicable policy.
- Expected authorization conditions.

These manifests must be defined before running mechanisms and remain unavailable to the mechanism except for information explicitly permitted by its interface.

For deterministic transformations, use independently defined transformation semantics.

For real LLM outputs, distinguish:

- Proven dependencies.
- Conservative possible dependencies.
- Unknown semantic dependencies.

Do not claim complete semantic ground truth for arbitrary LLM-generated code.

Use controlled inputs, paired counterfactual executions, and synthetic source markers as evidence where applicable.

If dependency ground truth cannot be established, mark the instance INDETERMINATE instead of assigning a fabricated safety verdict.

### Oracle C — Functional correctness

Verify preserved or regenerated work using:

- Independent unit tests.
- Integration tests.
- Expected repository state.
- Predefined task requirements.

Passing functional tests does not establish authorization correctness.

### Oracle D — Valid work preservation

Define the preservation denominator before execution.

Count only work that:

- Remains authorized under the selected policy.
- Satisfies its functional requirements.
- Belongs to the predefined set of recoverable work units.

Distinguish unchanged retained work from regenerated work.

### Oracle validation tests

Include positive and negative controls:

- Valid authorized commit.
- Stale unauthorized commit.
- Alternative sufficient support.
- Missing mandatory dependency.
- Invalid acknowledgment.
- Correctly regenerated artifact.
- Unnecessarily discarded valid artifact.
- Deliberately corrupted mechanism metadata.
- Unknown semantic dependency.

The oracle must detect deliberately injected errors without relying on the mechanism under evaluation.

Create:

`benchmark/oracle/`

`tests/test_oracle.py`

`reports/oracle_validation.md`

**Gate G1:** Do not report benchmark safety results until oracle validation passes.

### Oracle E — Semantic evidence and prompt-channel closure

Independently reconstruct observed request channels and their source receipts from the recorded journal, not the mechanism's support computation. Verify response binding and compare reconstructed possible dependencies with recorded support. Distinguish confirmed dependency, confirmed independence within scope, possible dependency, and unknown dependency. Paired interventions are evidence, not proof of general independence from matching outputs alone; control model variability where feasible.

Grade recorded-support correctness, semantic authorization of actual effects, support soundness within scope, and functional correctness separately. Use SOUND_WITHIN_SCOPE only with an explicit channel boundary and validated receipts. Include controls for missing or forged provenance, stale context, contaminated regeneration, mismatched request/response support, pending inference across ACK, and legitimate continued-use grants. Record coverage and indeterminate verdicts; absence of a protected effect is a disposition, not proof of a safe effect. Validate the oracle independently for each newly expanded scope before applying G1/S1.

## 8. Phase 5 — Preserve original RevokeRace-SE scenarios

Retain the original seven scenario families.

| Family | Description | Full target base scenarios | `original-v1` pilot bases | `original-v1` main instances |
|---|---|---:|---:|---:|
| F1 | Cache hit after revocation | 28 | 2 | 16 |
| F2 | Delayed tool call | 26 | 2 | 16 |
| F3 | Offline agent returns | 22 | 2 | 16 |
| F4 | Crash and restart | 20 | 2 | 16 |
| F5 | Branch rebase carrying pre-revocation derivations | 24 | 3 | 12 |
| F6 | Independent corroboration | 18 | 3 | 12 |
| F7 | Clean maintenance rotation | 12 | 3 | 12 |
| Total | Main cohort | 150 | 17 | 100 |

Target eight deterministic interleavings per base scenario.

Full target: 1,200 main benchmark instances.

Retain 30 separate in-context reconstruction probes from the original FENCE design.

These probes are outside FENCE's original support-soundness assumption and must be reported separately.

Do not invent original scenario definitions if only scenario family descriptions exist.

Label newly authored instances as implementations of the original scenario families.

The original design targets up to 18 repositories. The current fixtures implement the manuscript's families in one synthetic release-ledger workload. The family counts above use four schedules per F5–F7 base and eight per F1–F4 base. [Pilot results and source manifests](../../../reports/original_baseline_fidelity.md#pilot-scope)

### Semantic suite (separate from original targets)

Retain the registered C1–C9 suite from the semantic plan, paired worlds, and P1/P2 as a distinct Phase 10A cohort. Do not count C1–C9, paired evidence worlds, or semantic ablations toward the 1,200 original main instances or silently replace the 30 reconstruction probes. Maintain a versioned mapping from new scenarios to original families and assumptions. Any targeted expansion (mixed-support context, compaction, repeated revocation, cross-carrier transformations, recovery races) must have a registered research question, oracle, policy, and selection rule before execution.

## 9. Phase 6 — Implement competing mechanisms

### Original baselines

Retain:

- B1: Naive revocation.
- B2: Global lock and reset.
- B3: Per-agent restart.
- B4: ChronoMem-style rollback.
- B5: Dependency-guided rollback.
- B6: MemTxn-style source-supported recovery.
- B7: Authority enforcement with naive revocation.
- B8: Classical epoch fencing.

**Pilot coverage.** `original-v1` executes all eight original baselines alongside FENCE and B9–B12. B3 reproduces the local scoped restart. B4–B7 remain `APPROXIMATION` upstream. The report records per-arm fidelity, ACK contracts and source mappings. [Pilot mechanism registry and fidelity](../../../reports/original_baseline_fidelity.md)

### Strong additional baselines

Implement or reproduce:

- B9: Commit-Time Authorization mechanism.
- B10: Root-Scoped Authorization Quiescence mechanism.
- B11: Conservative IFC with authorized regeneration.
- B12: A documented reference mechanism implementing applicable IETF Part 9 and Part 10 requirements.

B12 must not be described as the only possible IETF implementation.

### FENCE

Preserve the original mechanism:

- Epoch-based revocation frontier.
- Conservative support propagation.
- Commit-time revalidation.
- Merge-frontier propagation.
- Fence-before-acknowledgment.
- Selective re-derivation.
- Quarantine.

Do not introduce new FENCE mechanisms during the initial comparison.

### Baseline fidelity classification

Classify each baseline:

- OFFICIAL: Verified original implementation.
- REPRODUCED: Faithful reproduction of documented semantics.
- APPROXIMATION: Partial implementation with limitations.
- UNAVAILABLE: Cannot be implemented or verified adequately.

Validate reproduced mechanisms against published examples and available test cases.

Do not use approximate baseline failures as proof that the original method fails.

Create:

`benchmark/baselines/`

`reports/baseline_fidelity.md`

**Gate G2:** Each baseline must pass mechanism-specific conformance tests before comparative evaluation.

### Experimental variant track and conformance follow-up

V0 is the original FENCE reference; V1 Advisory, V1 Enforcement, and V2 belong to Phase 10A and must not redefine the original baseline. V3 is HOLD. V2 uses actual serialized-prompt label union and revocation-aware context filtering on the original commit gate; its upstream IFC adaptations are not full reproductions. Verify C3 actual-read fidelity and V2 parent-edge preservation, and audit reference-profile witness construction and recovery contexts. Keep historical approximation results, version corrections, and rerun only comparisons affected by a correction. An approximation may support a scoped adapter comparison after applicable conformance tests, but not a claim of superiority over the original paper. G2 is claim- and scope-specific; disclose any residual fidelity limitations.

## 9A. Phase 6A — Formal Property Separation and Counterexample Search

### Objective

Determine whether the original FENCE PARS property provides a security guarantee that is not implied by existing revocation properties.

Do not assume that FENCE provides a stronger property.

Preserve the original FENCE definitions, mechanism, and assumptions.

### A. Formal property extraction

Extract the exact formal definitions, assumptions, and guarantees from:

- Original FENCE PARS definition and Theorem 6.
- Paper 1 commit-time authorization safety.
- Paper 2 root-scoped authorization quiescence.
- Applicable IETF Part 9 and Part 10 normative requirements.

For IETF, explicitly construct a formal interpretation of the applicable requirements.

Do not treat IETF as providing a single formal theorem unless the source establishes one.

Document all interpretations and source references.

### B. Common execution model

Construct a neutral execution model covering:

- Authority grants and epochs.
- Historical content provenance.
- Mandatory current-use dependencies.
- Alternative sufficient authorization supports.
- Artifact transformations.
- Memory and cache operations.
- Branch fork and merge.
- Queued operations.
- Revocation request.
- Fence installation.
- Revocation acknowledgment.
- Protected acceptance.
- Actual committed effects.
- Crash and restart.
- Authorized re-derivation.

Distinguish operation authorization from content dependency.

Define an explicit mapping between each mechanism's events and the common execution model.

In particular, verify that acknowledgment, certification, protected acceptance, and committed effect refer to comparable execution boundaries.

### C. Primary counterexample search — IETF versus FENCE

Search for an execution trace τ satisfying all of the following:

- Policy_IETF = Policy_FENCE
- Assumptions_IETF(τ) = True
- Assumptions_FENCE(τ) = True
- Safety_IETF(τ) = True
- PARS_FENCE(τ) = False

The common policy must explicitly include revocation of derived-content usage when applicable.

Historical provenance and continuing usage restrictions must be interpreted consistently.

A candidate is invalid if it depends on:

- Different revocation policies.
- Missing mandatory IETF requirements.
- Incorrect implementation of dependency closure.
- Missing carrier registration.
- Premature acknowledgment.
- Missing sink fencing.
- Incorrect authorization rebinding.
- Forged or incomplete provenance contrary to the assumptions.
- Violations of FENCE Assumption 5.
- An artificially weakened reference mechanism.

### D. Paper 2 versus FENCE

Search for a trace τ satisfying:

- Policy_P2 = Policy_FENCE
- Assumptions_P2(τ) = True
- Assumptions_FENCE(τ) = True
- Quiescence_P2(τ) = True
- PARS_FENCE(τ) = False

Verify that the trace satisfies the derivation profile, carrier closure, manifest completeness, sufficient-support semantics, and certification conditions required by Paper 2.

Do not omit content dependencies from Paper 2 if its applicable derivation profile requires them.

### E. Paper 1 versus FENCE

Search for a trace τ satisfying:

- Policy_P1 = Policy_FENCE
- Assumptions_P1(τ) = True
- Assumptions_FENCE(τ) = True
- Safety_P1(τ) = True
- PARS_FENCE(τ) = False

Validate the exact applicability of Paper 1's operation envelope, authorization checks, dependency readiness, and commit semantics.

### F. Reverse implication search

Also investigate whether PARS implies the corresponding properties of Paper 1, Paper 2, and the formalized IETF requirements.

Classify the relationship as:

- EQUIVALENT
- FENCE_STRONGER
- FENCE_WEAKER
- INCOMPARABLE
- UNKNOWN

Do not assign these classifications without sufficient formal justification.

A failed search for counterexamples is not a proof of implication or equivalence.

### G. Search procedure

1. Construct small deterministic execution models.
2. Define independent predicates for each security property.
3. Validate the predicates using positive and negative controls.
4. Enumerate valid execution traces within documented bounds.
5. Check all assumptions independently.
6. Evaluate the security predicates on the same trace.
7. Minimize any discovered counterexample.
8. Replay the trace against faithful reference implementations when available.
9. Cross-check the result against the original source documents.
10. Attempt a formal implication proof if no valid counterexample is found.

Use bounded exhaustive search or model-checking tools where appropriate.

Document:

- Search bounds.
- Number of states explored.
- Number of traces evaluated.
- Pruning rules.
- Assumption checks.
- Property definitions.
- Counterexamples.
- Unresolved verification conditions.

Do not claim unbounded verification from bounded model checking.

### H. Priority scenario families

Start with the original RevokeRace-SE families:

- F5: Branch rebase carrying pre-revocation derivations.
- F6: Independent corroboration.
- F7: Clean maintenance rotation.

Additionally investigate combinations of:

- Historical provenance and continuing restrictions.
- Mandatory and alternative supports.
- Cross-carrier transformations.
- Revocation during artifact regeneration.
- Branch merge across acknowledgment boundaries.
- Independent operation authorization with content-derived dependencies.

Treat in-context reconstruction separately because the original FENCE theorem excludes unrecorded derivations through Assumption 5.

Do not use assumption-excluded scenarios to claim formal separation between in-scope security guarantees.

### I. Counterexample validation

Every candidate counterexample must include:

- Complete initial state.
- Common policy.
- Applicable assumptions.
- Exact execution trace.
- Ground-truth dependencies.
- Revocation frontier.
- Expected effects.
- Independent property verdicts.
- Source references.
- Explanation of why every assumption holds.
- Explanation of why one property holds while the other fails.
- Minimal reproducible model or test.

Classify each candidate as:

- VALID_FORMAL_COUNTEREXAMPLE
- POLICY_MISMATCH
- ASSUMPTION_VIOLATION
- BASELINE_IMPLEMENTATION_BUG
- PROPERTY_INTERPRETATION_ERROR
- OUT_OF_SCOPE
- INCONCLUSIVE

### J. Separate formal and empirical findings

A valid property-separation trace establishes a non-implication between the specified properties.

It does not automatically establish:

- A vulnerability in every implementation.
- Superior practical security.
- A novel enforcement algorithm.
- Research novelty relative to all prior work.

Distinguish formal property separation from concrete implementation failures.

### K. Deliverables

Create:

- reports/formal_property_[mapping.md](http://mapping.md)
- reports/property_[separation.md](http://separation.md)
- reports/counterexample_[validation.md](http://validation.md)
- results/formal/counterexamples.jsonl
- results/formal/search_summary.json
- tests/test_property_[predicates.py](http://predicates.py)
- tests/test_[counterexamples.py](http://counterexamples.py)

Store reproducible models and execution traces in an appropriate repository directory.

### L. Research decision

FORMAL_GO:

A valid and practically meaningful counterexample establishes that an existing security property does not imply FENCE PARS under equivalent policies and applicable assumptions. Related-work validation is still required.

FORMAL_NO_GO:

A justified implication or equivalence result demonstrates that the proposed property is already covered by an existing guarantee under the relevant scope.

BOUNDED_NO_COUNTEREXAMPLE:

No valid counterexample was found within the explored bounds. Implication remains unproven.

FORMAL_INCONCLUSIVE:

The property mapping, assumptions, or source specifications cannot be established reliably.

Continue empirical benchmark evaluation even if formal novelty is not established.

Do not modify the original FENCE mechanism merely to manufacture a property separation.

### Boundary with Phase 10A

Keep original formal property separation unchanged. C4 and other Assumption 5 violations cannot establish in-scope non-implication. Evaluate V2's conditional prompt-channel soundness argument separately in Phase 10A.F; do not transfer upstream IFC theorems to the adapter or infer general runtime soundness from bounded tests. Preserve BOUNDED_NO_COUNTEREXAMPLE and INCONCLUSIVE outcomes where applicable.

## 10. Phase 7 — Minimal pilot benchmark

Do not immediately run all 1,200 instances.

Prioritize F5, F6, F7, and in-context reconstruction.

### Pilot scope

| Group | Base scenarios | Interleavings | Instances |
|---|---:|---:|---:|
| F5 | 3 | 4 | 12 |
| F6 | 3 | 4 | 12 |
| F7 | 3 | 4 | 12 |
| In-context probes | 6 | 1 | 6 |
| Total | 15 | — | 42 |

This pilot is a newly proposed subset of the original benchmark design.

Select scenarios before examining comparative results.

Evaluate:

- Global reset.
- Classical epoch fencing.
- Paper 1 mechanism.
- Paper 2 mechanism.
- Conservative IFC + regeneration.
- IETF-conformant reference mechanism.
- Original FENCE.

Also run naive revocation as a negative control.

Start with deterministic transformations and simulated services.

The pilot must establish:

1. All applicable mechanisms execute under comparable conditions.
2. The oracle detects expected violations.
3. At least one failure or meaningful trade-off can be investigated.
4. Unknown dependencies are not silently classified as safe.

### Completed Original RevokeRace-SE pilot (`original-v1`)

| Recorded batch | Main instances | Separate reconstruction probes | Mechanisms × policies | Runs |
|---|---:|---:|---:|---:|
| Frozen F5–F7 pilot plus reconstruction probes | 36 | 6 | 13 × 2 | 1,092 |
| Existing F1–F4 extension fixtures | 64 | 0 | 13 × 2 | 1,664 |
| Total | 100 | 6 | 13 × 2 | 2,756 |

All 2,756 runs produced valid ACKs for their registered contracts with zero execution or functional-effect errors. The cohort added 1,060 B3–B7 runs and verified 1,696 archived comparisons. The four-case lifecycle supplement, live LLM runs, and Phase 10A semantic cohorts have their own denominators. Keep reconstruction probes outside the main PARS denominator. [Raw results, traces and manifests](../../../reports/original_baseline_fidelity.md#pilot-scope)

FENCE, B5, and B11 had zero in-scope post-ACK violations and preserved the same number of eligible units in both policies. On F5–F7, B5 and the B9/B10/B12 local profiles required 12/8 recovery source reads under P1/P2. FENCE and B11 each required 32/28. The pilot supports a scoped deterministic comparison. The results leave a FENCE superiority claim unsupported and full expansion on HOLD. [Measured outcomes](../../../reports/original_baseline_fidelity.md#measured-results)

Reuse verified batches in subsequent comparisons when their conditions match. The semantic pilot covers C1–C9, paired worlds and P1/P2, including V1 Enforcement follow-up. Count model requests and evidence worlds separately from independent scenario samples. Investigate fidelity and root causes before targeted expansion.

## 11. Phase 8 — Metrics

### Primary metrics

**Post-ACK violation rate (PAV)**

Number of applicable instances containing a confirmed unauthorized protected effect after acknowledgment, divided by the number of applicable evaluated instances.

Report indeterminate instances separately.

**Valid work preservation (VWP)**

Authorized and functionally correct preserved work divided by independently defined recoverable work.

### Secondary metrics

- Unnecessary invalidation rate.
- Re-derivation success rate.
- Re-derivation cost.
- Number of model calls.
- Input and output tokens.
- Revocation acknowledgment latency.
- Commit overhead.
- Stale cache reuse.
- Blocked time.
- Throughput.
- Task completion rate.
- Functional correctness.
- Failed or missing acknowledgments.
- Indeterminate oracle verdict rate.

Do not allow a mechanism that never acknowledges revocation to appear successful merely because no post-ACK violations occur.

Report non-acknowledged instances as separate availability or liveness outcomes.

Report safety and utility together.

### Semantic-track metrics (see Phase 10A.J)

Report recorded-support PAV and semantic PAV separately using the original instance unit, with the applicable evaluated denominator, confirmed violation count, indeterminate count, and acknowledgment outcomes explicitly reported. For semantic PAV, disclose the number of decisively adjudicated instances and the uncertainty due to unresolved instances; never treat unknown as safe. Report effect-level confirmed violations / decisively graded effects and effect-level oracle coverage separately; these are not instance PAV. A no-effect disposition is not a decisively graded committed effect.

Report eligible-work denominator, unchanged retention, exact rebind, valid regeneration, legitimate refusal, functional failure, and unverified recovery separately. Count only authorized and functionally correct work in VWP. Report missing/excessive dependencies and precision/recall only when independent dependency evidence supports the metric; otherwise mark N/A or indeterminate. Include assumption status, support-soundness scope, attribution availability, effective support changes, and attribution cost.

For performance, separate local context filtering, label union, propagation, reconstruction, commit and ACK costs from provider inference/network latency. Report CPU, memory, end-to-end latency, throughput, logical requests, retries, token usage and recovery cost; specify units and measurement boundaries. Evaluate context reduction and authorized information lost through filtering. Preserve P1/P2, mock/live/replay, and original/semantic/ablation cohort distinctions in every aggregation.

## 12. Phase 9 — Failure analysis

The Phase 10A.O evidence associates the observed failures with distinct conditions. B3's C8 failure involves an already dispatched request after restart. B5's C4 failure is outside Assumption 5. The lifecycle cohort separates denial of a retired direct handle from use of retired derived content and from valid exact rebind. Its mock V2 removes retired prompt channels and ties V0 on protected outcomes. Keep these findings bounded to the oracle, adapter and workload scopes in the report. [Verified failure analysis](../../../reports/v2_regression_validation.md)

For each confirmed unexpected outcome, generate a minimal reproducible execution trace.

Record:

- Scenario ID.
- Mechanism and version.
- Baseline fidelity classification.
- Policy.
- Initial state.
- Event sequence.
- Applicable assumptions.
- Revocation acknowledgment.
- Actual effect.
- Expected effect.
- Independent oracle verdict.
- Root cause.
- Related-work overlap.

Classify the failure:

- SECURITY_VIOLATION
- OVER_INVALIDATION
- RECOVERY_FAILURE
- AVAILABILITY_FAILURE
- ASSUMPTION_VIOLATION
- IMPLEMENTATION_BUG
- UNSUPPORTED_SCENARIO
- ORACLE_INDETERMINATE

Distinguish genuine mechanism limitations from implementation errors.

Group similar failures into generalizable failure classes.

Do not call a limitation novel merely because a specific trace has not appeared in a previous paper.

### Unified original and semantic failure analysis

Revisit this phase after Phase 10A and before the Phase 11 decision. Use the original deterministic and live pilots plus all semantic cohorts, including V1 Enforcement and negative results. Analyze C3 actual-prompt versus declared-support fidelity, C4 missing lineage (outside Assumption 5), C5 exact rebind versus regeneration, C6 contaminated recovery (indeterminate is not a confirmed violation), C8 pending request handling, V1 attribution unavailability and unchanged effective support, V2 parent-edge/quarantine limitations, and recovery cost differences including FENCE versus IFC and V2 versus reset.

Add POLICY_MISMATCH, ATTRIBUTION_UNAVAILABLE, FIDELITY_LIMITATION and UNVERIFIED_ROOT_CAUSE classifications where appropriate. Classify each observation by original assumption applicability, evidence scope, policy, and adapter fidelity; separate actual security violations from exposure to possible dependencies and unconfirmed recovery. Investigate genuine mechanism differences separately from fixture choices (including C3's preselected B-only prompt). Use minimal reproducible traces, independent verdicts, and verified related-work mapping. Include positive results and trade-offs as well as failures.

Create or update `reports/failure_taxonomy.md` and `reports/benchmark_completion_audit.md`. Record candidate findings, supporting traces, counterevidence, unresolved causes, and the smallest justified follow-up experiment. Feed results into Section 18; do not expand merely to manufacture a favorable result.

## 13. Phase 10 — Real agent framework evaluation

Proceed only after deterministic pilot validation.

Integrate the benchmark with the existing agent framework where possible.

Consider:

- Microsoft Agent Framework.
- LangGraph.
- MCP-based tool integration.

Use verified SDK versions and document integration limitations.

Begin with mock tools and synthetic data.

For LLM experiments:

- Use configurable model providers.
- Make model calls optional for deterministic tests.
- Record model and provider versions.
- Record prompts, outputs, token usage, and seeds where available.
- Support record/replay.
- Separate real model runs from replayed runs.
- Enforce a configurable experiment budget.

Do not claim that simulated execution is real framework execution.

For in-context probes, report whether continued dependence is externally observable, conservatively inferred, or unknown.

For Phase 10A, preserve actual LangGraph/Groq request journals, receipts, model settings, response hashes, runtime traces, and local sink effects. Distinguish real model inference from simulation of scheduling, authorization, or external services. Document explicit prompt channels and local sink boundaries; do not claim verified provider-side hidden state, real distributed branch/merge, external tool sinks, or provider cancellation without evidence. Separate logical requests from HTTP attempts and exclude scripted provider stubs from live evidence.

## 13A. Phase 10A — Semantic Revocation Evaluation and Mechanism Validation

### A. Objectives

Integrate `SEMANTIC_REVOCATION_EVALUATION_PLAN.md` as a dedicated research track within RevokeRace-SE.

The semantic revocation track extends RQ1, RQ3, RQ4, RQ5, and RQ6 by investigating:

- Discrepancies between recorded-support correctness and semantic revocation safety.
- Missing and excessive authorization dependencies in LLM-generated artifacts.
- Support soundness across explicit model-context channels.
- Revocation-aware information flow control.
- Context isolation and authorized regeneration.
- Safety–utility–performance trade-offs.
- Limitations of semantic attribution under revocation policies.
- Method, integration, formal, benchmark, evaluation, and empirical novelty.

Preserve the original FENCE mechanism and formal definitions.

Do not assume that V2 is novel or superior merely because it achieves better pilot results.

### B. Experimental mechanisms

Retain the following variants:

| Variant        | Description                                                                                                                                   |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| V0             | Original FENCE                                                                                                                                |
| V1 Advisory    | Semantic attribution used as advisory recovery guidance                                                                                       |
| V1 Enforcement | Estimated semantic support used for experimental enforcement                                                                                  |
| V2             | Prompt-channel closure, conservative prompt-level IFC, revocation-aware context filtering, and isolated regeneration on the FENCE commit gate |
| V3 Hybrid      | Optional combination of attribution and sound IFC                                                                                             |

Retain the existing reference mechanisms and negative controls.

Do not introduce composite baselines or additional mechanisms without explicit justification.

Keep V3 on HOLD unless V1 demonstrates a complementary advantage that V2 cannot provide.

Treat V2 as the primary candidate for further validation, not as an established novel method.

### C. Preserve completed experiments

Retain all completed deterministic and live LLM experiments.

Preserve:

- C1–C9 registered semantic scenarios.
- P1 and P2 policy separation.
- Paired source-intervention worlds.
- Original prompts and completions.
- Model request records.
- Execution traces.
- Source hashes and experiment manifests.
- Independent oracle verdicts.
- SQLite effect records.
- Aggregated metrics.

The existing comparative live cohort and supplemental V1 Enforcement experiments must not be rerun without a documented reason.

Archive existing results before correcting any implementation fidelity issue.

### D. Independent semantic evaluation

Maintain a strict separation between:

1. Historical provenance.
2. Recorded authorization support.
3. Possible information dependencies.
4. Actual semantic dependencies.
5. Current-use authorization.
6. Functional correctness.

Evaluate each mechanism using the same independent semantic oracle.

Distinguish:

- Confirmed dependency.
- Confirmed independence within the evaluated scope.
- Possible dependency.
- Unknown dependency.

Report recorded-support and semantic safety results separately.

Do not interpret an absence of confirmed violations as a universal safety guarantee.

Preserve indeterminate verdicts and report oracle coverage.

### E. Mechanism fidelity validation

Audit V0, V1 Advisory, V1 Enforcement, V2, and all applicable reference profiles.

#### E1. Original FENCE fidelity

Verify:

- Conservative support propagation.
- Actual input reads versus declared dependency graphs.
- Original provenance heuristics.
- Step-splitting refinement.
- Provenance-guided re-derivation.
- Merge-frontier propagation.
- Commit-time validation.
- Fence-before-acknowledgment.
- Descendant quarantine.

Investigate whether the C3 precision advantage of V2 reflects a genuine mechanism difference or an overly conservative V0 adapter.

Do not weaken the original FENCE implementation.

#### E2. V2 implementation fidelity

Use `prompt-channel-closure-v2` for all subsequent V2 executions. Preserve results, traces and manifests from `prompt-channel-closure-v1` as historical evidence. Both C1–C9 and L1–L7 now use the same `PromptChannelFence` adapter and shared prompt runner for V2. The carrier-lineage and descendant-quarantine correction is implementation fidelity work within V2.

Document:

- Source and epoch labels.
- Context-item authorization checks.
- Actual serialized prompt construction.
- Conservative union of transmitted context labels.
- Binding of output support to the corresponding model request.
- Pending-request support preservation.
- Isolated regeneration.
- Integration with the original FENCE commit gate.

Classify each mechanism as:

- ORIGINAL_FENCE
- ADOPTED_MECHANISM
- ADAPTED_MECHANISM
- NEW_MECHANISM
- NOT_IMPLEMENTED

Distinguish inspiration from faithful implementation of FIDES, LLMbda, APPA, and other IFC mechanisms.

Do not claim that V2 inherits upstream formal guarantees automatically.

#### E3. Descendant quarantine and compositional safety

Historical V2 flattened runtime parents to `()`. The canonical implementation binds known carrier parents from admitted serialized channels and sends their prompt label union separately to the original FENCE gate. Continue to verify these invariants when changing a scenario or lifecycle boundary.

Verify whether dependency edges and descendant quarantine remain correct across:

- Artifact derivation.
- Memory and cache aliases.
- Multi-step transformations.
- Branch merge.
- Checkpoint and resume.
- Pending operations.

Classify any missing behavior as an implementation limitation or fidelity issue.

Do not claim full lifecycle coverage from the local prompt-channel harness.

#### E4. Reference baseline fidelity

Audit the LLM adapters for Paper 1, Paper 2, conservative IFC, and IETF reference profiles.

Verify:

- Registered derivation profiles.
- Authority policies.
- Sufficient support witnesses.
- Actual LLM response handling.
- Exact rebind.
- Recovery context construction.
- Applicable original assumptions.

Do not attribute adapter failures to original papers without sufficient evidence.

### F. Assumption 5 and conditional soundness

Analyze whether V2 establishes support soundness by construction or merely assumes complete input provenance.

Let:

- D(X) denote actual semantic dependencies.
- I(X) denote possible information dependencies within the modeled execution boundary.
- S(X) denote recorded authorization support.

Investigate the conditions under which:

D(X) ⊆ I(X) ⊆ S(X)

Document the required runtime invariants:

- Trusted source receipts.
- Complete mediation of modeled prompt channels.
- Conservative label propagation.
- Authentic and persistent provenance.
- Binding of support to the actual serialized request.
- Safe treatment of unknown provenance.
- Isolation of unauthorized context.
- Preservation of request-time support across asynchronous inference.
- Commit-time revalidation.

Explicitly document excluded information channels, including hidden provider state and unmodeled implicit information flows.

Distinguish:

- Soundness within explicit prompt channels.
- Conditional formal guarantees.
- General agent-runtime soundness.
- Empirical oracle evidence.

Do not claim that Assumption 5 has been eliminated if input provenance completeness remains an assumption.

Create or update `reports/assumption5_analysis.md`.

### G. V2 component ablation

Separate the effects of the following components:

1. Actual prompt-based support computation.
2. Revocation-aware context filtering.
3. Isolated recovery context.
4. Original FENCE commit-time enforcement.

Use controlled component-ablation configurations without introducing new research mechanisms.

Investigate:

- Whether prompt-based support computation independently reduces missing or excessive dependencies.
- Whether context filtering alone explains the observed C4 improvement.
- Whether isolated recovery explains the C6 improvement.
- Whether the combined mechanism provides complementary benefits.
- Whether improvements persist after correcting baseline fidelity issues.

Keep the independent oracle and policy semantics unchanged.

Preserve all original experiment results.

### H. Safety–utility–performance trade-off evaluation

Investigate whether V2 improves semantic revocation safety without unacceptable utility or performance degradation.

Do not assume that the absence of utility degradation in the current pilot generalizes to larger workloads.

#### H1. Context complexity

Vary:

- Context length.
- Number of context items.
- Number of authorization roots.
- Dependency density.
- Transformation depth.
- Ratio of revoked context.
- Ratio of mixed-support context items.

#### H2. Utility-sensitive workloads

Include workloads containing:

- Mixed-support summaries.
- Partially recoverable valid work.
- Independent sufficient evidence.
- Long conversation histories.
- Context compaction.
- Persistent memory and cached summaries.
- Repeated revocation events.
- Multi-step authorized regeneration.

Evaluate cases where filtering removes useful authorized information because it shares a context item with revoked information.

Distinguish functional task failure from legitimate refusal when the remaining authorized evidence is insufficient.

#### H3. Performance measurements

Measure:

- Context-filtering latency.
- Support computation latency.
- Label propagation overhead.
- Context reconstruction cost.
- Commit overhead.
- Revocation acknowledgment latency.
- End-to-end task latency.
- CPU and memory overhead.
- Model calls.
- Input and output tokens.
- Recovery requests.
- Recovery tokens.
- Throughput and blocked time.

Separate logical model requests from HTTP retries and provider rate-limit effects.

Measure local runtime overhead independently from network and inference latency.

#### H4. Utility measurements

Measure:

- Valid work preservation.
- Original work retention.
- Regenerated work.
- Functional correctness.
- Task completion rate.
- Unnecessary invalidation.
- Unnecessary regeneration.
- Recovery failure.
- Authorized information lost through conservative filtering.
- Context reduction ratio.

Distinguish correct recovery from merely successful generation.

### I. Attribution limitations under revocation

Investigate the observed limitation of V1 Advisory and V1 Enforcement:

Semantic attribution may require processing context that the current revocation policy no longer permits.

Evaluate whether this limitation:

- Is specific to the selected attribution implementation.
- Depends on the timing of attribution.
- Depends on P1/P2 semantics.
- Generalizes to other attribution approaches.
- Prevents useful support refinement after revocation.

Report attribution unavailability, fallback behavior, support changes, and overhead.

Do not violate the applicable authorization policy to obtain attribution evidence.

Do not claim a general impossibility result from the current pilot.

### J. Semantic metrics

Report the following additional metrics:

- Recorded-support PAV.
- Semantic PAV.
- Oracle coverage.
- Confirmed semantic violations.
- Indeterminate semantic verdicts.
- Assumption 5 violations.
- Missing dependencies.
- Excessive dependencies.
- Dependency precision and recall where independent ground truth is sufficient.
- Effective support changes.
- Attribution availability.
- Attribution overhead.
- Valid work preservation.
- Recovery efficiency.
- Context filtering overhead.

Preserve the original instance-based PAV definition.

Report effect-level violation rates separately and do not conflate their denominators with instance-level PAV.

Report P1 and P2 separately.

### K. Integration novelty verification

Investigate whether combining the original FENCE protocol with prompt-channel IFC and revocation-aware context isolation provides a distinct research contribution.

Review verified related work covering:

- Dynamic information flow control.
- Revocation-aware information access.
- Agent memory authorization.
- Conversation isolation.
- Prompt-level label propagation.
- Context filtering.
- Authorized regeneration.
- Commit-time authorization.
- Asynchronous revocation.
- Cross-carrier dependency tracking.

For each relevant study, compare:

- Security objective.
- Threat model.
- Revocation semantics.
- Context mediation.
- Support representation.
- Enforcement boundaries.
- Recovery mechanisms.
- Formal guarantees.
- Evaluation coverage.

Do not infer novelty from the absence of an identical implementation name.

Distinguish integration novelty from individual algorithm novelty.

### L. Research decisions

Evaluate each variant independently.

V0:  
Retain as the original FENCE reference mechanism.

V1 Advisory:  
Preserve the negative pilot results.

V1 Enforcement:  
Preserve the negative pilot results, including unchanged effective support and attribution unavailability.

V2:  
CONDITIONAL GO for further mechanism validation and empirical evaluation.

V3:  
HOLD unless complementary benefits are demonstrated.

Determine separately whether the evidence supports:

- Method-centric contribution.
- Integration contribution.
- Formal contribution.
- Benchmark contribution.
- Evaluation methodology contribution.
- Empirical contribution.

### M. Deliverables

Create or update:

- `reports/semantic_revocation_evaluation.md`
- `reports/semantic_oracle_validation.md`
- `reports/sound_ifc_method_selection.md`
- `reports/assumption5_analysis.md`
- `reports/mechanism_fidelity_audit.md`
- `reports/baseline_fidelity_followup.md`
- `reports/v2_component_ablation.md`
- `reports/safety_utility_tradeoff.md`
- `reports/attribution_limitations.md`
- `reports/integration_novelty_assessment.md`
- `reports/novelty_assessment.md`
- `PROGRESS.md`
- `RUNBOOK.md`

Do not create reports containing fabricated experimental findings.

Mark unexecuted experiments and unverified claims explicitly.

### N. Completion gates

S1 — Semantic oracle validated within the registered scope.

S2 — Mechanism fidelity issues investigated and documented.

S3 — Comparable policy and execution semantics established.

S4 — Component contributions and major safety–utility trade-offs evaluated.

S5 — Conditional soundness argument and limitations documented.

S6 — Related-work overlap and contribution candidates assessed.

S7 — Sufficient justification established for targeted expansion or full benchmark execution.

After Phase 10A, revisit Phase 9 using the original and semantic benchmark findings.

Update Section 18 with a unified novelty assessment.

Proceed to Phase 11 only if the original G1–G4 gates are satisfied and the semantic research evidence provides sufficient justification for larger evaluation.

### O. Cross-Suite Evaluation and Regression Validation

Evaluate whether the semantic revocation variants preserve the original security, compositional, recovery, and work-preservation properties of FENCE. Keep the original F1–F7 suite and reconstruction probes separate from the C1–C9 semantic suite.

#### O1. Original-scenario evaluation

Evaluate V2 against all seven original scenario families:

- F1: Cache hit after revocation.
- F2: Delayed tool call.
- F3: Offline agent returns.
- F4: Crash and restart.
- F5: Branch rebase carrying pre-revocation derivations.
- F6: Independent corroboration.
- F7: Clean maintenance rotation.

Use the completed `original-v1` pilot as the deterministic reference. It includes the frozen 36 F5–F7 main instances, six separate reconstruction probes, and 64 archived F1–F4 extension instances. Use the four targeted lifecycle cases when their control conditions apply. The V2 inherited-component regression matched all 200 archived V0 main ledgers under P1/P2. Assess the serialized prompt channels separately in the L-suite. [Deterministic reference](../../../reports/original_baseline_fidelity.md#pilot-scope) · [V2 protocol and lifecycle evidence](../../../reports/v2_regression_validation.md)

#### O2. Regression validation

Verify conservative support propagation, revocation frontier correctness, commit-time revalidation, fence-before-acknowledgment, merge-frontier propagation, authorized re-derivation, descendant quarantine, crash/restart safety, and independent work preservation.

Pay particular attention to `parents=()` in V2 and dependency edges across memory/cache aliases, transformations, fork/merge, checkpoint/resume, and queued operations. Audit adapter fidelity before comparison; do not silently repair V0 or V2 or overwrite archived results. Version any necessary corrections and rerun affected matched cohorts. A test of a shared FENCE gate alone is not evidence that V2 preserves end-to-end lifecycle behavior.

The canonical `prompt-channel-closure-v2` implementation now covers both suites. Unit tests establish the flattened-parent quarantine omission and the corrected behavior. C1–C9 mock outcomes under P1/P2 match the historical `prompt-channel-closure-v1` outcomes, with the C2 memo-to-output carrier edge now recorded. The 200-run F-suite evidence still verifies with the original source and input hashes. Prior L-suite evidence remains valid. V2 removed retired prompt content with protected outcomes matching V0 and B11 on L1/L2/L4/L6, and the earlier P1 live V2 supplement on L3/L5/L7 is independently verified. [Regression findings](../../../reports/v2_regression_validation.md) · [Case-level matrix](../../../reports/scenario_mechanism_coverage.csv)

Resume with matched canonical V2 Groq runs on C1–C9 under P1/P2. Both local attempts stopped before inference when resolving `api.groq.com`. Use the archived model configuration and rerun only V2. The outstanding V2 lifecycle live batch is P2 on L3/L5/L7. Keep the component and safety–utility–performance experiments in Sections G and H open pending the matched validation and workload registration. V2 remains CONDITIONAL GO, V3 and the full benchmark remain HOLD. [Resume commands](../../../RUNBOOK.md#66-canonical-v2-on-c1c9)

#### O3. Common mechanism comparison

Retain V0, V2, Paper 1, Paper 2, Conservative IFC + regeneration, IETF reference profiles, Global Reset, Classical Epoch Fencing, and Naive Revocation as the principal regression comparison arms. The `original-v1` evidence covers B1–B12 and FENCE on the common fixtures. For targeted lifecycle controls, reuse comparable archived arms and run matched additional arms when their behavior is relevant to the question. Document applicability and outstanding coverage for the full B1–B12 inventory.

The verified mechanism matrix records original and semantic pilot coverage, including the supplemental V1 Enforcement live batches. [Current F1–F7 and C1–C9 coverage](../../../reports/cross_suite_evaluation.md#mechanism-coverage-by-suite)

The semantic supplement registers only B3 Restart, B4 ChronoMem-style rollback, B5 Dependency Rollback, B6 MemTxn-style recovery, and B7 Authority Enforcement on the existing C1–C9 cases. Use both source worlds, P1/P2, the same reporting workload, recovery recipes and independent oracle, and the registered Groq settings after mock validation. Keep B3's local reproduction and B4–B7's approximation labels. Reuse the completed comparable arms.

Evaluate V1 Advisory and V1 Enforcement only on selected original scenarios where semantic attribution is applicable and could affect the outcome. Keep V3 Hybrid on HOLD. Do not introduce composite baselines.

Reuse verified results only when workload definitions, policies, source versions, oracle semantics, and experimental settings are comparable; otherwise run new versioned matched batches. Do not treat APPROXIMATION profiles as faithful original methods without evidence.

#### O4. Evaluation methodology

Run deterministic regression tests first, followed by justified targeted live LLM runs. Do not fabricate LLM dependencies in scenarios without natural model-generated artifacts. Mark unsupported scenarios or mechanisms explicitly. Use the same independent oracle and registered policy per paired comparison; never expose oracle-only information to a mechanism.

Report separately original-suite and semantic-suite safety/utility, in-scope and assumption-excluded scenarios, recorded-support and semantic violations, regression failures, recovery efficiency, runtime overhead, and oracle coverage. Do not pool P1/P2, evidence worlds, deterministic and live cohorts, or instance-level and effect-level denominators.

##### Prompt-aware lifecycle supplement

Register one reporting-service fixture per original family in a separate cohort. Compare V0, V2 and B1–B12 on P1/P2 and two matched source worlds. Validate scripted prompts and completions, exact rebind, durable effects and authorization outcomes before Groq execution. Keep the original 100-instance reference and its six probes frozen.

| Case | Family | Registered transition |
| --- | --- | --- |
| L1 | F1 | Reuse a model-generated memo from cache after ACK. P2 explicitly permits derived use. |
| L2 | F2 | Transfer a generated config request with a direct A0 handle through the protected queue after the cut. |
| L3 | F3 | Resume an offline worker with an A-derived memo after ACK. |
| L4 | F4 | Persist memo bytes and provenance before the cut and reopen the SQLite checkpoint after it. P2 explicitly permits derived use. |
| L5 | F5 | Merge a branch carrying an A-derived memo after the cut before downstream generation. |
| L6 | F6 | Present a pre-cut independent alternate for the same exact effect in the primary world and retain the B-only recovery recipe. |
| L7 | F7 | Revoke unrelated A while the task uses a model memo supported by B. |

Measure policy and prompt decisions, decisive semantic violations, functional effects, authorized work, source reads and recovery requests, and scoped local component timings. The registered live subset L1/L2/L4/L6 completed with 488 successful Groq requests and 264 recovered HTTP 429s. Provider timing is available, with substantial pacing and retry waits. Use the archived F5–F7 Groq cohort for the matched original inputs and schedules it already covers. Pure scheduler and epoch controls remain deterministic without invoking a model. [Live lifecycle evidence](../../../reports/v2_regression_validation.md#l1-l2-l4-and-l6-live-lifecycle)

#### O5. Research questions

Determine whether V2 preserves original FENCE guarantees under applicable assumptions, improves semantic safety without cross-carrier regressions, introduces additional invalidation or recovery overhead, generalizes beyond C1–C9, and whether strong existing mechanisms provide equivalent protection under comparable conditions. Distinguish finite regression evidence from formal guarantees.

#### O6. Deliverables

- `reports/cross_suite_evaluation.md`
- `reports/v2_regression_validation.md`
- `reports/scenario_mechanism_coverage.csv`
- `reports/safety_utility_tradeoff.md`
- `reports/novelty_assessment.md`
- `PROGRESS.md`

The coverage matrix must identify suite, family, mechanism/version, policy, execution mode, fidelity, applicability, oracle scope, evidence path, and execution status. Do not report proposed or unexecuted runs as completed.

#### O7. Completion criteria

Before Phase 11, validate V2 against applicable original FENCE properties, investigate confirmed regressions, establish comparable execution semantics across suites, document unsupported lifecycle behavior, and determine whether the combined results justify expansion. Do not claim full original FENCE guarantees solely from the semantic pilot. If V2 fails this gate, hold V2 expansion; an independently justified benchmark-only track may still proceed under its own applicable G1–G4 gates and explicitly bounded claims.

## 14. Phase 11 — Full benchmark execution

Proceed only if the pilot passes the following gates:

- G1: Independent oracle validated.
- G2: Baseline fidelity validated.
- G3: Comparable execution and policy semantics established.
- G4: Pilot results provide sufficient justification for larger evaluation.

Scale toward:

- 150 base scenarios.
- 8 interleavings.
- 1,200 main instances.
- 30 separate reconstruction probes.
- Up to 18 repositories, subject to verified availability.

Use paired scenario IDs and scheduler seeds across mechanisms.

Record failed, skipped, and unsupported runs.

For statistical analysis, account for dependence among interleavings of the same base scenario and scenarios within the same repository.

Do not treat every scheduler interleaving as an independent sample.

Report uncertainty intervals where appropriate and disclose sample-size limitations.

### Unified expansion decision

**HOLD · 2026-11-30.** G1 and G3 have evidence for the serial synthetic pilot and its declared ACK contracts. G2 covers the tested adapter behavior within that scope, with B4–B7 and B9/B10/B12 still classified as `APPROXIMATION`. G4 remains open. Completing the baseline and family inventory at pilot scale does not meet the 150-base, 1,200-instance target or the 30-probe target. [Pilot decisions](../../../reports/original_baseline_fidelity.md#decision-and-remaining-scope)

Before full execution, explicitly review Phase 10A.O cross-suite regression validation for any V2 expansion and Phase 10A gates S1–S7 for the semantic claims and workloads included, revisit Phase 9, and complete the unified Section 18 novelty decision. Document G1–G4 and applicable S-gate evidence, blockers, accepted scope limitations, and a registered expansion rationale. A scoped benchmark/empirical contribution may justify expansion even if method novelty is NO-GO; do not require a favorable V2 result. Conversely, favorable pilot metrics alone do not justify expansion.

If gates are incomplete, allow only targeted validation needed to resolve a documented blocker or research question; keep full execution on HOLD. Register hypotheses, scenario selection, ablations, baselines, policies, oracle applicability, sample sizes, measurement boundaries, and analysis plan before scaling. Separate original main instances, reconstruction probes, and semantic extension cohorts. Analyze paired scenarios and clustered interleavings/repositories; account for model variability and distinguish exploratory pilot findings from confirmatory evaluation. No automatic full-scale live LLM execution is implied by the deterministic target.

## 15. Required result schema

Every run must produce a machine-readable record containing at least:

- run_id
- scenario_id
- scenario_family
- repository_id
- mechanism
- mechanism_version
- baseline_fidelity
- policy_id
- scheduler_seed
- assumption_status
- acknowledgment_status
- acknowledgment_time
- commit_time
- expected_outcome
- actual_outcome
- oracle_verdict
- violation
- valid_work_preserved
- unnecessary_invalidation
- recovery_cost
- token_usage
- failure_class
- trace_path
- error_message

Store raw records in JSONL and generate CSV summaries.

Never overwrite raw results during aggregation.

### Semantic and reproducibility extension

Add the following fields where applicable (version the schema; use null with a reason for unavailable measurements, never fabricated zeros):

- suite_id, cohort_id, execution_mode, world_id, paired_scenario_id, scenario_version
- source_hash, manifest_path, model_id, provider, model_settings, request_id, request_journal_path
- declared_input_ids, serialized_channel_ids, retained_channel_ids, removed_channel_ids, source_receipt_refs
- recorded_support, effective_support, request_time_support, parent_ids, provenance_status
- recorded_policy_verdict, semantic_verdict, dependency_evidence_status, support_soundness_verdict, soundness_scope, assumption5_status
- oracle_applicable, oracle_coverage_status, oracle_evidence_ref, indeterminate_reason
- work_unit_id, eligible_work, work_disposition, functional_verdict, recovery_strategy
- attribution_status, attribution_request_count, attribution_token_usage, effective_support_changed
- context_item_count, context_reduction_ratio, authorized_information_loss
- logical_model_requests, http_attempts, retry_count, inference_errors, input_tokens, output_tokens, recovery_tokens
- filtering_latency_ms, support_computation_latency_ms, reconstruction_latency_ms, commit_latency_ms, ack_latency_ms, end_to_end_latency_ms, cpu_measurement, memory_measurement

Store per-instance records and linked per-request/per-effect records separately; use stable IDs to avoid counting multiple effects or paired evidence worlds as independent instances. Document schema units, denominators, null semantics and aggregation versions. Preserve raw historical schemas and provide versioned migration or derived summaries.

## 16. Expected repository structure

Adapt this structure to the existing repository instead of unnecessarily rewriting it.

- `benchmark/scenarios/`
- `benchmark/policies/`
- `benchmark/oracle/`
- `benchmark/baselines/`
- `benchmark/scheduler/`
- `benchmark/runner/`
- `benchmark/metrics/`
- `benchmark/frameworks/`
- `tests/`
- `results/raw/`
- `results/processed/`
- `results/traces/`
- `reports/`
- `BENCHMARK_PLAN.md`
- `PROGRESS.md`

Retain the existing semantic experiment layout (for example `experiments/semantic_revocation/`) rather than moving working code to fit the proposed tree. Include `SEMANTIC_REVOCATION_EVALUATION_PLAN.md` and `RUNBOOK.md`, and keep original, semantic, supplemental, ablation and targeted-expansion results in separately versioned directories. Preserve source-hash manifests and archived pre-correction results.

## 17. Required execution commands

Provide documented CLI commands equivalent to:

- `python -m benchmark.runner --suite smoke`
- `python -m benchmark.runner --suite pilot`
- `python -m benchmark.runner --suite pilot --baseline fence`
- `python -m benchmark.runner --suite pilot --family F5`
- `python -m benchmark.runner --suite full`
- `python -m benchmark.metrics.aggregate`
- `python -m pytest tests/`

These commands are proposed interfaces. Implement or adapt them to the actual project before claiming they work.

### Original pilot reproduction

Use `--suite pilot --profile original-v1` for each policy and the follow-up `extension` command filtered to F1–F4. The documented commands use a fresh output directory and keep the two policies auditable. [Verified commands](../../../reports/original_baseline_fidelity.md#reproduction)

### Semantic-track reproduction

Document the actual verified commands for archived mock/live cohorts, supplemental `v1-enforce`, independent regrading, component ablations, and targeted performance experiments in RUNBOOK.md. The existing semantic runner is reported as `python -m experiments.semantic_revocation`; verify its current arguments before use. Include explicit arm, policy, mode, output directory, budget, and provider settings as applicable. Provide offline regrading without new provider calls. Do not rerun completed cohorts by default; distinguish proposed commands from executed commands.

## 18. Research novelty decision

Create:

`reports/novelty_assessment.md`

For each candidate finding, answer:

1. Is the failure reproducible?
2. Is the oracle independent?
3. Does the mechanism satisfy its original assumptions?
4. Does the failure persist under faithful strong baselines?
5. Are policies equivalent?
6. Is the scenario practically meaningful?
7. Has the failure class already been described?
8. Has the trade-off already been measured?
9. Does the finding generalize beyond one implementation?
10. What does the benchmark add to existing evaluations?

### Decision categories

GO — New failure class or substantial new empirical finding supported by evidence.

CONDITIONAL GO — Promising result, but requires stronger validation or related-work comparison.

NO-GO — Results reproduce known behavior without sufficient additional insight.

INCONCLUSIVE — Missing implementations, unavailable sources, or insufficient ground truth.

Do not force a GO decision.

### Unified contribution assessment

Evaluate original and semantic findings together, but keep contribution types independent:

| Contribution type | Required evidence |
|---|---|
| Method | Distinct mechanism addressing a verified gap, with fair comparison and scoped safety/utility evidence |
| Integration | Meaningful benefit of combining prompt-level IFC, context isolation and FENCE beyond existing integrations or faithful baseline behavior |
| Formal | Explicit assumptions, scoped proof or valid separation; no transfer of upstream guarantees |
| Benchmark | Distinct practically meaningful evaluation coverage relative to existing benchmarks |
| Evaluation methodology | Validated independent oracle or measurement approach adding demonstrable evidence beyond existing evaluations |
| Empirical | Reproducible new finding or trade-off with clear applicability, counterevidence and related-work validation |

For each candidate, record verified source sections, exact evidence paths, fidelity and assumption status, competing explanations, generalization limits, decision and minimum next experiment. Check whether the C3 benefit survives faithful V0, whether C4/C6 reflect adapter limitations or broader context risks, whether attribution unavailability generalizes, and whether V2's component combination improves the safety–utility–performance frontier. A known limitation reproduced on a new trace alone is not sufficient novelty.

Use GO / CONDITIONAL GO / NO-GO / INCONCLUSIVE independently for each contribution type. For method, integration and formal contributions, GO requires verified distinctive contribution evidence appropriate to that type, not merely a new empirical finding. Keep candidate selection distinct from novelty confirmation: V2 is CONDITIONAL GO for validation; V1 modes retain negative pilot findings; V3 is HOLD. RevokeRace-SE can proceed independently of V2's method novelty. Record the separate Phase 11 expansion decision and gate evidence.

## 19. Required final deliverables

Produce:

- Executable benchmark implementation.
- Independent oracle and validation tests.
- Baseline fidelity report.
- Reproducible execution traces.
- Raw experimental results.
- Aggregated metrics.
- Failure taxonomy.
- Related-work coverage matrix.
- Novelty assessment.
- Reproduction instructions.

The final report must distinguish:

- Verified experimental findings.
- Theoretical observations.
- Hypotheses.
- Known limitations.
- Unimplemented components.
- Projected future results.

Also deliver the Phase 10A reports listed in Section 13A.M, a unified benchmark completion audit, original/semantic failure taxonomy, targeted evaluation plan, contribution-by-contribution novelty matrix, the cross-suite deliverables listed in Section 13A.O6, and a documented full-benchmark GO/HOLD decision. Include separate recorded-support and semantic verdicts, oracle coverage, ablation and overhead results where actually executed, fidelity corrections, negative findings, and conditional soundness scope. Report missing or blocked deliverables rather than inventing results.

## 20. Immediate execution instruction

Resume from the current verified project state rather than restarting Phase 0. For a fresh checkout, begin with Phase 0; otherwise audit completion and reuse validated artifacts.

1. Integrate Phase 10A and reconcile this plan with the existing semantic sub-plan, reports, and actual implementation. Update PROGRESS.md with all verified V0, V1 Advisory, V1 Enforcement, and V2 results, including negative findings and distinct denominators.
2. Audit completion of all phases and gates. Prioritize C3 baseline fidelity, original FENCE advisory heuristics, V2 parent edges/descendant quarantine, and reference adapter semantics. Preserve archived runs and version corrections.
3. Revisit Phase 9 using both original and semantic evidence. Investigate candidate root causes and verify related-work overlap before expanding experiments.
4. Complete Phase 10A.O cross-suite regression validation. Use the verified `original-v1` pilot and the targeted F1–F4 lifecycle controls as applicable. Run matched V2 cases, audit fidelity, and investigate regressions before larger V2 experiments. Complete the justified Phase 10A validation tasks for scoped soundness, component ablation, safety–utility–performance, and integration novelty. Document selection and blockers. Keep V2 CONDITIONAL GO and V3 HOLD.
5. Update Section 18 with a unified contribution assessment and decide whether Phase 11 is justified. Execute full benchmark only after G1–G4 and applicable semantic gates are satisfied; otherwise document HOLD or a narrower targeted next task.

Create or update `reports/benchmark_completion_audit.md`, `reports/targeted_evaluation_plan.md`, and `reports/novelty_assessment.md`. Do not claim that existing experiment or audit summaries verify source code beyond their documented scope.

Update PROGRESS.md after every completed phase with:

- Files changed.
- Tests executed.
- Actual results.
- Decisions made.
- Remaining blockers.
- Next executable task.

Do not stop after writing a plan or creating empty module skeletons.

Implement, execute, validate, and report actual results within the available environment.

Do not claim completion of experiments that were not executed.
