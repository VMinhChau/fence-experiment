# RevokeRace-SE — Benchmark Implementation and Evaluation Plan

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

## 8. Phase 5 — Preserve original RevokeRace-SE scenarios

Retain the original seven scenario families.

| Family | Description | Target count |
|---|---|---:|
| F1 | Cache hit after revocation | 28 |
| F2 | Delayed tool call | 26 |
| F3 | Offline agent returns | 22 |
| F4 | Crash and restart | 20 |
| F5 | Branch rebase carrying pre-revocation derivations | 24 |
| F6 | Independent corroboration | 18 |
| F7 | Clean maintenance rotation | 12 |
| Total | Base scenarios | 150 |

Target eight deterministic interleavings per base scenario.

Full target: 1,200 main benchmark instances.

Retain 30 separate in-context reconstruction probes from the original FENCE design.

These probes are outside FENCE's original support-soundness assumption and must be reported separately.

Do not invent original scenario definitions if only scenario family descriptions exist.

Label newly authored instances as implementations of the original scenario families.

The target of 18 repositories is a proposed experimental scope, not an existing dataset unless verified.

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

## 12. Phase 9 — Failure analysis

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

Preserve the audited `prompt-channel-closure-v1` implementation as the experimental reference.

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

Investigate the use of `parents=()` when preparing V2 artifacts.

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

## 20. Immediate execution instruction

Begin with Phase 0.

Audit the repository, run existing tests, document available components, and then proceed sequentially through the executable phases.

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