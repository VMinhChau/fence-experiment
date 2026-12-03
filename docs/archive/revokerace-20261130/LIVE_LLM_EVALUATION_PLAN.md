# FENCE — Comparative Live LLM Evaluation and Research Novelty Assessment

## Execution scope for the first local batch

Use `RUNBOOK.md` for the macOS sequence. The serial runner remains available for regression. The optional LangGraph path uses the same scenario definitions, protected write boundary, adapter registry and oracle. The cloud cohort selects GroqCloud with `qwen/qwen3.8-27b` for every mechanism. Requests use temperature 0, seed 42, up to 64 completion tokens and `reasoning_effort: none`. The runner records the API's backend fingerprint when present. The weights digest remains unverified and the seed is best effort. Successful model calls are a prerequisite for evaluating Stage D. [Model card](https://console.groq.com/docs/model/qwen/qwen3.8-27b) · [Chat Completions](https://console.groq.com/docs/api-reference#chat-create)

The first comparative batch generates synthetic release records. It measures functional correctness against fixed task requirements and revocation outcomes under the registered observed-input policy. Semantic dependencies of generated content remain indeterminate until supported by separate evidence. The context cohort checks actual retained and reset requests and records no protected effect. Real repository modification, semantic dependency verification for SE artifacts, full overhead measurement and the expanded corpus remain separate work.

Baseline v3 labels apply throughout. B9, B10 and B12 remain `APPROXIMATION`. Use Stage D to compare those scoped implementations. Preserve the original acceptance criteria for claims about published mechanisms. [Runbook](../../../RUNBOOK.md) · [Baseline fidelity](../../../reports/baseline_fidelity_followup.md)

## 1. Objective

Extend RevokeRace-SE with actual LangGraph execution and comparative live LLM experiments.

The primary research objective is to determine whether the original FENCE mechanism provides measurable advantages over existing authorization revocation mechanisms in long-running software engineering agents.

Investigate whether FENCE provides:

- Stronger revocation safety.
- Higher valid work preservation.
- Lower unnecessary invalidation.
- Lower recovery and regeneration costs.
- Better functional recovery.
- Better scalability.
- Better safety–utility–recovery trade-offs.

Additionally, investigate whether RevokeRace-SE exposes previously undocumented failure classes shared by multiple mechanisms.

BENCHMARK_PLAN.md remains the authoritative master research plan.

This document replaces LANGGRAPH_INTEGRATION_PLAN.md.

Preserve:

- Original FENCE mechanism.
- Original PARS definition and formal assumptions.
- Revocation policies P1 and P2.
- Existing security baselines.
- Independent oracle.
- Original F1–F7 scenario families.
- All 30 in-context reconstruction probes.
- Previous deterministic experimental results.
- Formal property separation results.
- All negative and inconclusive research findings.

Do not assume FENCE is superior.

Do not modify the original mechanism to manufacture positive experimental results.

Successful LangGraph integration and live LLM inference are experimental infrastructure, not research contributions by themselves.

## 2. Environment and Implementation Scope

Target environment:

- macOS ARM64.
- Python 3.13.
- Repository-local .venv.
- LangGraph as the primary agent framework.
- One available local or eligible LLM provider for initial evaluation.

Keep the implementation minimal.

Do not introduce additional frameworks or model providers unless experimental evidence justifies them.

Keep Microsoft Agent Framework and Apple Foundation Models optional.

Inspect existing dependencies and remove unnecessary requirements from the LangGraph execution path.

Do not require Hyperlight, A2A, or Microsoft Agent Framework packages unless actually used.

Validate dependency compatibility, installation, and imports.

External inference may be unavailable inside Codex.

Prepare verified manual execution commands for macOS Terminal.

Use synthetic authorization data, isolated repositories, and simulated protected external services.

Never expose confidential data or credentials.

## 3. Repository Audit and Baseline Fidelity

Inspect the existing:

- Benchmark runner.
- FENCE implementation.
- Baseline adapters.
- Independent oracle.
- Scenario manifests.
- Scheduler.
- Formal models.
- Agent framework integrations.
- LLM clients.
- Previous experimental results.
- Baseline fidelity reports.
- PROGRESS.md.

Reuse working implementations.

Do not restart completed research phases without justification.

Classify relevant components as IMPLEMENTED, PARTIAL, MISSING, or UNVERIFIED.

### 3.1 Mandatory Strong Baseline Validation

Prioritize:

- B9: Commit-Time Authorization.
- B10: Root-Scoped Authorization Quiescence.
- B11: Conservative IFC with authorized regeneration.
- B12: IETF reference mechanism.

Verify their documented:

- Security guarantees.
- Authorization semantics.
- Revocation policies.
- Dependency representations.
- Acknowledgment conditions.
- Independent-support preservation.
- Recovery strategies.
- Artifact granularity.
- Applicable assumptions.

Resolve material implementation discrepancies where source specifications are available.

Run mechanism-specific conformance tests.

Preserve baseline fidelity classifications:

- OFFICIAL.
- REPRODUCED.
- APPROXIMATION.
- UNAVAILABLE.

Do not upgrade baseline fidelity merely because a mechanism executes through LangGraph.

Exploratory comparisons may use approximations if their limitations are explicitly disclosed.

Do not attribute approximation failures to the original published mechanisms.

If fidelity cannot be established, mark affected research conclusions as INCONCLUSIVE.

### 3.2 Strong Baseline Requirements

Do not artificially weaken competing mechanisms.

In particular:

- Preserve independent-support handling where supported.
- Preserve legitimate exact rebinding.
- Allow authorized selective recovery.
- Preserve documented dependency granularity.
- Allow incremental regeneration where supported.
- Preserve acknowledgment and sink-fencing requirements.

Do not compare FENCE against an unnecessarily coarse IFC implementation if finer-grained recovery is supported by the relevant baseline specification.

## 4. Minimal LLM Provider Interface

Implement or reuse a provider-independent interface supporting:

- Input messages.
- Generated responses.
- Provider and model identifiers.
- Configurable inference parameters.
- Token usage and latency when available.
- Request timeout.
- Error handling.
- Experiment budget.
- Record and replay.

Support three execution modes.

### Mock

Deterministic responses for regression and framework validation.

No external inference required.

### Replay

Reproduce recorded model responses.

Validate request identity and context compatibility.

Never replay outputs into incompatible model contexts.

### Live

Actual model inference with dynamically generated outputs.

Implement only one live provider initially.

Never silently substitute mock or replay when live inference fails.

Record actual inference failures.

Do not hardcode provider-specific logic into FENCE, competing mechanisms, or the independent oracle.

Keep deterministic experiments independent of external inference services.

Never commit or log credentials.

## 5. LangGraph Adapter

Implement an actual LangGraph adapter using verified SDK APIs.

Reuse existing benchmark components.

Support:

- Agent state.
- Message history.
- Tool results.
- Materialized artifacts.
- Artifact provenance.
- Checkpoint and resume.
- Branch identifiers.
- Pending protected operations.
- Scheduled revocation events.
- Protected commit requests.

The trusted scheduler controls revocation timing.

Each evaluated mechanism controls authorization, enforcement, acknowledgment, and recovery according to its original semantics.

The independent oracle evaluates actual outcomes.

The LLM must not:

- Determine authorization validity.
- Modify trusted provenance.
- Acknowledge revocation.
- Determine oracle verdicts.
- Bypass the isolated experimental effect boundary.

Preserve historical provenance separately from current-use dependencies.

Preserve required support information across node execution, checkpointing, and recovery.

Do not force competing mechanisms to adopt FENCE-specific dependency representations.

Use a common instrumented effect boundary while preserving mechanism-specific enforcement behavior.

Do not accidentally apply FENCE enforcement to competing baselines.

Negative controls must remain capable of exhibiting expected unauthorized effects within the isolated synthetic benchmark.

Do not wrap the existing simulator and describe it as actual LangGraph execution.

## 6. Independent Oracle

Reuse and extend the existing independent oracle only where necessary.

Keep ground truth independent of:

- FENCE internal provenance.
- Baseline authorization decisions.
- LangGraph state.
- Model-generated explanations.

### 6.1 Temporal Correctness

Independently observe:

- Revocation requests.
- Revocation acknowledgments.
- Protected acceptance.
- Actual committed effects.
- Applicable authority state.

Use trusted scheduler events and independent effect logs.

Distinguish protected acceptance from actual effects.

### 6.2 Dependency Correctness

For actual LLM-generated artifacts, distinguish:

- Confirmed dependencies.
- Conservative possible dependencies.
- Unknown dependencies.

Use:

- Controlled synthetic evidence.
- Predefined source relationships.
- Independently observable output properties.
- Paired counterfactual executions.
- Independent validation of alternative supports.

Do not assume every model input was necessarily used.

Do not assume identical outputs establish identical semantic dependencies.

Do not treat model explanations as reliable causal provenance.

Counterfactual executions provide dependency evidence but do not establish complete causal provenance for arbitrary generated artifacts.

Mark unresolved dependency judgments as INDETERMINATE.

### 6.3 Functional Correctness

Evaluate generated and regenerated artifacts using:

- Independent unit tests.
- Integration tests where necessary.
- Predefined task requirements.
- Expected repository behavior.

Do not assume generation succeeds.

Do not assume regeneration succeeds.

Passing functional tests does not establish authorization correctness.

### 6.4 Valid Work Preservation

Define recoverable work units and preservation denominators before execution.

Count only work that remains authorized and functionally correct.

Distinguish:

- Unchanged retained work.
- Independently rebound work.
- Successfully regenerated work.
- Partially recovered work.
- Lost functionality.
- Indeterminate work.

Do not count unknown authorization status as confirmed valid work.

### 6.5 Assumption Boundaries

Keep in-context reconstruction outside FENCE Assumption 5 separate from in-scope PARS evaluation.

Do not classify assumption-excluded failures as violations of the original theorem.

Validate new oracle logic using positive and negative controls.

Preserve the oracle validation gates defined in BENCHMARK_PLAN.md.

## 7. Experimental Plan

### Stage A — Regression Validation

Run existing deterministic regression tests.

Confirm that framework integration does not unintentionally change:

- Original FENCE semantics.
- Baseline behavior.
- Revocation policies.
- Oracle semantics.
- Existing deterministic results.

Regression tests establish implementation stability.

They do not establish research novelty.

### Stage B — LangGraph Smoke Test

Execute a small subset of existing scenarios through actual LangGraph workflows using MockProvider.

Validate:

- Agent state transitions.
- Message history.
- Checkpoint and resume.
- Provenance propagation.
- Revocation scheduling.
- Mechanism-specific enforcement.
- Independent effect logging.
- Oracle integration.

Resolve integration errors before proceeding.

### Stage C — Compatibility Pilot

Execute the existing 42-instance pilot through LangGraph using deterministic or compatible replayed responses.

Compare against the original serial pilot.

Investigate unexplained discrepancies.

Do not force results to match if differences arise from genuine execution semantics.

Do not modify mechanisms merely to reproduce previous numerical results.

Execute this compatibility pilot once successfully.

Do not repeatedly rerun deterministic experiments after compatibility has been established.

### Stage D — Comparative Live LLM Research Pilot

Create a separate live LLM cohort within RevokeRace-SE.

Do not merely replace scripted responses with live inference while preserving predetermined:

- Artifact contents.
- Semantic dependencies.
- Recovery outcomes.
- Functional correctness.
- Regeneration success.

Allow actual artifacts and recovery outcomes to vary.

Do not require live LLM results to reproduce deterministic benchmark outcomes.

#### D1. Mandatory Mechanisms

Evaluate all eight mechanisms:

- B1: Naive revocation.
- B2: Global lock and reset.
- B8: Classical epoch fencing.
- B9: Commit-Time Authorization.
- B10: Root-Scoped Authorization Quiescence.
- B11: Conservative IFC with authorized regeneration.
- B12: IETF reference mechanism.
- Original FENCE.

All applicable mechanisms must execute through actual LangGraph workflows with live LLM inference.

Do not evaluate FENCE exclusively.

Do not use historical deterministic baseline results as the primary comparison against live FENCE results.

B3–B7 remain part of the master benchmark and may be included in expanded evaluation.

Explicitly report unsupported, unavailable, failed, and skipped mechanisms.

#### D2. Research Hypotheses

Treat all hypotheses as unverified.

##### H1 — Revocation Safety Advantage

Investigate whether the original FENCE mechanism prevents confirmed post-ACK violations that occur under faithful strong baselines.

Require equivalent policies and applicable assumptions.

Distinguish mechanism limitations from implementation errors.

Do not claim stronger formal guarantees solely from empirical observations.

##### H2 — Valid Work Preservation Advantage

Investigate whether FENCE retains more independently authorized and functionally correct work than competing mechanisms.

Measure:

- Retained work.
- Rebound work.
- Successfully regenerated work.
- Unnecessary invalidation.
- Lost functionality.

Evaluate whether any advantage follows from the original FENCE mechanism rather than newly introduced functionality.

##### H3 — Recovery Efficiency Advantage

Investigate whether FENCE achieves equivalent safety and valid work preservation with lower recovery costs.

Measure:

- Model calls.
- Input and output tokens.
- Regenerated artifacts.
- Recovery latency.
- Computation cost.
- Metadata overhead.

Prioritize comparisons against Paper 2 and conservative IFC with authorized regeneration.

##### H4 — Semantic Over-Invalidation

Investigate whether conservative dependency propagation unnecessarily invalidates work that remains authorized and functionally correct.

Measure its magnitude across all applicable mechanisms.

Distinguish confirmed over-invalidation from uncertain semantic dependencies.

##### H5 — Authorized Regeneration Quality

Investigate whether regeneration using remaining authorized evidence restores actual functionality.

Measure:

- Complete recovery.
- Partial recovery.
- Functional degradation.
- Failed regeneration.
- Additional inference cost.
- Newly introduced dependencies.

Do not assume that authorized regeneration automatically succeeds.

##### H6 — Independent Support Limitations

Investigate whether alternative authorized evidence is sufficient to preserve or reconstruct actual generated artifacts.

Compare:

- Exact artifact retention.
- Legitimate rebinding.
- Selective recovery.
- Functionally equivalent regeneration.
- Partial recovery.
- Complete invalidation.

Distinguish exact artifact equality from semantic and functional equivalence.

##### H7 — Cross-Artifact Dependency Limitations

Investigate actual artifact transformations across agent state, memory, and repository operations.

Evaluate whether transformations:

- Preserve required dependencies.
- Obscure dependencies.
- Introduce new dependencies.
- Conservatively propagate unnecessary restrictions.
- Increase recovery costs.

Do not assume an artifact-level dependency applies to every independently separable work unit.

##### H8 — Context Persistence

Investigate whether prior model context continues to influence generated artifacts after authorization revocation.

Evaluate actual model behavior using controlled synthetic contexts.

Distinguish observable, possible, and unknown dependencies.

Keep these findings separate from in-scope PARS evaluation.

Known context persistence alone is not research novelty.

Investigate whether its interaction with revocation and recovery creates a previously undocumented failure class or measurable trade-off.

##### H9 — Scalability Advantage

Investigate whether FENCE's relative safety, utility, or recovery efficiency improves as workload complexity increases.

Evaluate only after the initial pilot establishes a credible research direction.

Potential experimental variables include:

- Artifact count.
- Dependency graph depth.
- Dependency fan-out.
- Independent-support ratio.
- Number of branch and merge operations.
- Number of active authorities.
- Revocation frequency.
- Context length.

Do not assume FENCE scales better.

#### D3. Priority Scenario Families

F5 — Branch rebase carrying pre-revocation derivations.

Evaluate actual generated artifacts and transformations across repository operations.

Use actual isolated repository operations or clearly documented repository simulations.

LangGraph workflow branching is not equivalent to Git branch and rebase.

F6 — Independent corroboration.

Evaluate actual work preservation and recovery when remaining authorized evidence may independently support an artifact.

F7 — Clean maintenance rotation.

Use as a control for unnecessary invalidation and recovery overhead when valid work should remain usable.

In-context reconstruction.

Evaluate actual model-context behavior using controlled synthetic evidence.

Preserve all original F1–F7 scenarios and 30 reconstruction probes for expanded evaluation.

#### D4. Initial Live Pilot Scope

Use the following proposed initial configuration:

| Scenario group | Instances |
|---|---:|
| F5 | 3 |
| F6 | 3 |
| F7 | 2 |
| In-context reconstruction, separate paired cohort | 4 |
| Total across both cohorts | 12 |

Evaluate eight mechanisms in the release-record cohort. Each context pair instead compares two intervened retained conversations against their fresh-conversation reset controls. No mechanism or protected effect is enrolled in those four pairs.

Use three live repetitions per applicable scenario-mechanism combination initially.

Target **192 mechanism runs** for the primary policy and **up to 24 context model calls**. The first eight release cases are F5-01 through F5-03, F6-01 through F6-03, and F7-01 through F7-02, with scheduler seeds `0, 1, 2, 3, 0, 1, 2, 3` in that order. Use the first four registered `CTX-LLM` pairs. The runner records case order, policy, model identity, inference settings, source hashes, repetition count and call cap before inference.

This is an exploratory pilot, not a statistically justified final sample size.

Adjust the configuration before comparative execution if feasibility or budget requires it.

Document all adjustments.

Before inspecting comparative results, freeze:

- Scenario selection.
- Hypotheses.
- Applicable mechanisms.
- Revocation policy.
- Scheduler interleavings.
- Model version.
- Inference configuration.
- Repetition counts.
- Experiment budget.
- Functional requirements.
- Oracle criteria.
- Metrics.
- Exclusion criteria.
- Expansion criteria.

Store the configuration in a reproducible pilot manifest.

Use P1 as the primary policy.

Evaluate P2 separately where applicable.

Do not pool P1 and P2 results.

#### D5. Comparative Fairness

For each scenario, use equivalent:

- Initial workloads.
- Initial authorization state.
- Revocation policy.
- Scheduler interleaving.
- Model provider and version.
- Inference configuration.
- Permitted evidence.
- Functional requirements.
- Recovery budget.
- Independent evaluation criteria.

Allow each mechanism to retain its documented:

- Authorization semantics.
- Dependency representation.
- Recovery strategy.
- Revocation enforcement.
- Acknowledgment conditions.

Allow subsequent artifacts and model contexts to differ naturally.

Do not force mechanisms to receive identical subsequent contexts when legitimate execution behavior differs.

Evaluate two complementary modes.

Controlled replay:

Use compatible recorded responses to isolate mechanism-specific differences.

Independent live inference:

Allow actual generation and recovery outcomes to vary.

Report these modes separately.

Do not count replayed responses as independent live inference.

Where useful, pair mechanisms using a common initial generated artifact and evaluate their subsequent recovery behavior independently.

#### D6. Required Metrics

Security:

- Confirmed post-ACK violation rate.
- Invalid acknowledgment rate.
- Failed or missing acknowledgment rate.
- Indeterminate dependency rate.

Utility:

- Valid work preservation.
- Unchanged retained work.
- Independently rebound work.
- Unnecessary invalidation.
- Functional correctness.
- Task completion rate.
- Regeneration success rate.
- Partial functionality loss.

Recovery efficiency:

- Model calls.
- Input tokens.
- Output tokens.
- Recovery tokens.
- Inference latency.
- Recovery latency.
- Revocation acknowledgment latency.
- Regenerated artifacts.
- Recovery computation cost.

System overhead:

- Commit overhead.
- Provenance metadata size.
- Dependency tracking cost.
- Checkpoint overhead.
- Blocked time.
- Throughput where applicable.

Report safety, utility, liveness, recovery efficiency, and overhead together.

A mechanism must not appear safe merely because it never acknowledges revocation or never commits work.

Do not treat multiple interleavings or generations from the same base scenario as independent scenario samples.

Report uncertainty and variability where appropriate.

#### D7. Failure Analysis

For each meaningful unexpected outcome, record:

- Scenario identifier.
- Mechanism and version.
- Baseline fidelity.
- Applicable assumptions.
- Revocation policy.
- Initial state.
- Actual generated artifacts.
- Dependency evidence.
- Execution trace.
- Actual protected effects.
- Functional test results.
- Oracle verdict.
- Recovery behavior.
- Root cause.

Classify outcomes as:

- SECURITY_VIOLATION.
- OVER_INVALIDATION.
- RECOVERY_FAILURE.
- FUNCTIONAL_DEGRADATION.
- AVAILABILITY_FAILURE.
- ASSUMPTION_VIOLATION.
- IMPLEMENTATION_BUG.
- UNSUPPORTED_SCENARIO.
- ORACLE_INDETERMINATE.

Minimize meaningful counterexamples.

Distinguish genuine mechanism limitations from implementation bugs, model variability, incomplete evidence, and policy differences.

Preserve unfavorable and inconclusive results.

### Stage E — Comparative Advantage Assessment

Determine whether FENCE demonstrates a meaningful advantage over faithful strong baselines.

Evaluate the following contribution candidates.

#### E1. Safety Advantage

FENCE prevents confirmed post-ACK violations observed in strong baselines under equivalent policies and applicable assumptions.

A valid empirical safety advantage requires:

- Faithful baseline implementations.
- Independent oracle confirmation.
- Comparable execution conditions.
- Valid acknowledgment semantics.
- A reproducible failure class.
- Evidence that the advantage originates from the original FENCE mechanism.

#### E2. Work Preservation Advantage

FENCE achieves comparable safety while retaining more authorized and functionally correct work.

Verify that the improvement does not result from:

- Weaker revocation policies.
- Incomplete dependency tracking.
- Unsupported provenance assumptions.
- Artificially coarse baseline granularity.
- Predetermined recovery success.

#### E3. Recovery Efficiency Advantage

FENCE achieves comparable safety and valid work preservation with lower:

- Model calls.
- Token consumption.
- Regeneration workload.
- Recovery latency.
- Computation cost.

Account for FENCE's additional dependency tracking and metadata overhead.

#### E4. Safety–Utility–Recovery Trade-Off

Evaluate Pareto dominance and workload-specific trade-offs.

Do not claim overall superiority from improvement in a single metric while ignoring substantial degradation in other metrics.

Compare FENCE against individual strong baselines and their best supported configurations.

#### E5. Scalability Advantage

If initial results justify further evaluation, measure how performance changes as workload complexity increases.

Distinguish:

- Actual algorithmic scaling.
- Implementation efficiency.
- LLM inference variability.
- Provider latency.
- Workload-specific effects.

Do not claim an asymptotic complexity improvement from a small empirical experiment.

#### E6. Predefined Practical Effect Thresholds

Use the following proposed screening thresholds:

| Metric | Candidate practical advantage |
|---|---|
| In-scope confirmed post-ACK violations | Zero observed |
| Valid work preservation | Improvement of at least 10 percentage points |
| Unnecessary invalidation | Relative reduction of at least 20% |
| Recovery tokens | Relative reduction of at least 20% |
| Recovery latency | Relative reduction of at least 20% |
| Functional correctness | No meaningful degradation |
| Valid acknowledgment rate | No meaningful degradation |
| Task completion rate | No meaningful degradation |

These thresholds are proposed research screening criteria, not conference acceptance requirements.

They are not mandatory experimental outcomes.

Freeze or revise them before examining comparative results.

Define suitable non-inferiority margins for safety, utility, and liveness where relevant.

Do not interpret zero observed violations as proof of universal safety.

Report effect sizes, uncertainty intervals, sample-size limitations, and reproducibility.

Do not claim superiority when uncertainty is too large to support the comparison.

### Stage F — Mechanism Attribution and Ablation

Perform this stage only if the comparative pilot reveals a credible FENCE advantage.

Determine which original FENCE components explain the observed improvement.

Potential components:

- Revocation frontier.
- Conservative support propagation.
- Merge-frontier propagation.
- Commit-time revalidation.
- Fence-before-acknowledgment.
- Selective re-derivation.
- Quarantine.

Use controlled ablations where technically meaningful.

Do not remove components in ways that create invalid or misleading mechanism configurations.

Label ablated variants separately from original FENCE.

Preserve the original mechanism as the primary evaluation target.

Determine whether the advantage is attributable to:

- A distinctive FENCE mechanism.
- A combination of existing mechanisms.
- Implementation optimization.
- Baseline implementation weakness.
- Model behavior.
- Workload selection.

Do not claim method novelty without establishing mechanism-level attribution and related-work evidence.

### Stage G — Research Novelty Decision

Analyze all comparative evidence before expanding the benchmark.

For each candidate finding, determine:

1. Is the result reproducible?
2. Is the oracle independent?
3. Are the relevant assumptions satisfied?
4. Are policies equivalent?
5. Are strong baselines faithful?
6. Does the advantage persist across appropriate workloads?
7. Is the effect practically meaningful?
8. Does the advantage originate from original FENCE?
9. Has the same failure class already been described?
10. Has the same trade-off already been measured?
11. Does the finding justify broader evaluation?
12. Does the evidence support method novelty, empirical novelty, or benchmark novelty?

Verify relevant related-work claims against actual source documents.

Do not claim novelty merely because an identical scenario is absent from previous evaluations.

Classify the result as follows.

GO:

A credible and reproducible new failure class, meaningful mechanism advantage, or substantial empirical finding is supported by experimental evidence and related-work comparison.

CONDITIONAL_GO:

Promising results require stronger baseline fidelity, additional repetitions, improved oracle evidence, broader workloads, or further novelty verification.

NO_GO:

Results reproduce known behavior, show no meaningful advantage over strong baselines, or provide insufficient additional research insight.

INCONCLUSIVE:

Available implementations, source specifications, oracle coverage, or experimental evidence are insufficient.

Distinguish separately:

- FENCE formal property contribution.
- FENCE method contribution.
- RevokeRace-SE benchmark contribution.
- Empirical contribution.

A useful benchmark finding does not automatically establish FENCE method novelty.

FENCE outperforming only Naive or Classical Epoch Fencing is insufficient to establish superiority over existing strong mechanisms.

If all mechanisms exhibit a previously undocumented meaningful failure class, consider an empirical benchmark contribution even if FENCE does not outperform them.

Preserve negative findings.

### Stage H — Expanded Evaluation

Proceed only when justified by the research decision and the validation gates in BENCHMARK_PLAN.md.

Potential expanded evaluation includes:

- Remaining F1–F7 scenarios.
- Additional original baselines B3–B7.
- Larger dependency graphs.
- Multi-process execution.
- Durable persistence.
- Crash and restart.
- Controlled network partitions.
- Additional repository workloads.
- Additional live LLM models.
- Additional agent frameworks if needed for generalization.

Preserve the original benchmark target:

- 150 base scenarios.
- Eight deterministic interleavings per base scenario.
- 1,200 main deterministic instances.
- 30 separate reconstruction probes.

Do not automatically execute every deterministic instance using live LLM inference.

Determine expanded live cohort size based on:

- Observed effect sizes.
- Experimental variability.
- Dependency among scenarios.
- Oracle coverage.
- Research requirements.
- Available experiment budget.

If initial evidence does not justify expansion, report the negative or inconclusive result rather than performing large-scale evaluation without a research purpose.

## 8. Execution, Logging, and Deliverables

Extend the existing CLI rather than creating a separate benchmark runner.

Support equivalent commands for:

- Existing deterministic regression tests.
- LangGraph mock smoke tests.
- LangGraph compatibility pilot.
- Comparative live LLM pilot.
- In-context reconstruction evaluation.
- Baseline conformance tests.
- Results aggregation.
- Conditional scalability experiments.
- Conditional mechanism ablations.

Adapt arguments to the actual repository structure.

Verify commands before documenting them.

Keep execution modes distinguishable:

- Original deterministic execution.
- LangGraph with mock inference.
- LangGraph with replayed inference.
- LangGraph with live inference.
- Expanded distributed execution where implemented.

Extend the existing JSONL result schema with:

- Framework and version.
- Provider and model identifier.
- Inference configuration.
- Execution mode.
- Model calls and token usage.
- Prompt or synthetic input identifier.
- Actual generated artifact references.
- Dependency evidence.
- Functional test results.
- Recovery strategy.
- Recovery outcome.
- Inference latency.
- Recovery latency.
- System overhead.
- Baseline fidelity.
- Independent oracle verdict.
- Assumption status.
- Failure classification.
- Execution trace references.

Preserve all existing required result fields.

Record failed, skipped, unsupported, and indeterminate runs.

Never overwrite previous raw results.

### Required Deliverables

Maintain or produce:

- RUNBOOK.md.
- PROGRESS.md.
- Updated baseline fidelity report.
- Reproducible live pilot manifest.
- Combined LangGraph and provider validation report.
- Comparative live pilot report.
- Comparative advantage assessment.
- Updated novelty assessment.
- Raw JSONL results.
- Aggregated metrics.
- Reproducible execution traces.

Avoid duplicate reports and unnecessary documentation.

If live inference is unavailable inside Codex, provide exact manual execution commands for macOS Terminal.

Do not report unexecuted experiments as completed.

## 9. Acceptance Criteria and Execution Instruction

### Integration Acceptance

- Existing regression tests pass.
- Actual LangGraph workflows execute.
- Checkpoint and resume behavior is validated.
- Required provenance is preserved.
- Each mechanism retains its original enforcement semantics.
- Independent effect logging is available.
- Independent oracle remains independent.
- Mock and replay execution require no external inference.
- Original FENCE semantics remain unchanged.

### Experimental Acceptance

- FENCE and all applicable mandatory baselines are evaluated using comparable live workloads.
- Live artifact contents are not predetermined.
- Regeneration success is measured rather than assumed.
- Actual functionality is independently validated.
- Semantic dependencies are independently assessed.
- Unknown dependencies are explicitly reported.
- Baseline fidelity limitations are disclosed.
- Safety, utility, liveness, recovery cost, and overhead are recorded.
- Assumption-excluded findings remain separate.
- Negative and inconclusive results are preserved.
- Research hypotheses are distinguished from observed findings.

### Research Acceptance

Successful integration does not establish research novelty.

Determine whether at least one of the following contribution candidates is supported:

1. A meaningful safety advantage over faithful strong baselines.
2. Higher valid work preservation at comparable safety.
3. Lower recovery cost at comparable safety and utility.
4. A better safety–utility–recovery trade-off.
5. A meaningful scalability advantage.
6. A previously undocumented failure class shared by multiple mechanisms.
7. A substantial empirical finding that existing evaluations do not adequately characterize.

Do not require a positive outcome.

### Execution Instruction

Begin by inspecting the current repository.

Reconcile the actual implementation status with BENCHMARK_PLAN.md and PROGRESS.md.

Reuse existing working components.

Complete only the minimum engineering required for valid experiments.

Validate strong baseline readiness.

Implement or reuse the minimal LLM provider interface and actual LangGraph adapter.

Execute regression tests, smoke tests, and the compatibility pilot.

Then prioritize the comparative live LLM research pilot across FENCE and the seven mandatory baselines.

If manual live execution is required, prepare verified commands and continue independently executable validation tasks.

Analyze comparative results before expanding the benchmark.

Perform scalability analysis and mechanism ablations only when supported by initial evidence.

Do not stop at framework integration.

Do not fabricate results.

Do not modify FENCE to manufacture superiority.

Do not claim novelty solely from live inference, framework integration, or increased benchmark size.

The final objective is to determine whether original FENCE or RevokeRace-SE provides sufficient scientifically supported contributions to justify further research and conference submission.
