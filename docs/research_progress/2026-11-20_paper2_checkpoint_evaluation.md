# Paper 2 draft · Auditing original-candidate preservation after revocation

## Abstract

An agent may obtain a fresh permit for a previously approved action after the authority for its original read is revoked. FENCE evaluates what an auditor can establish about retention of the original candidate. Across eight matched pairs on LangGraph, both histories commit with identical signed CONTINUITY records, and only one history in each pair meets the original-read condition. A deterministic auditor restricted to that record incurs one error for every two definitive labels in this cohort. The trusted approval-time grant and the original read receipt each resolve all 16 labels. A local Git release workflow shows that the most recent prior grant can lose this binding after a second rebind. A separate in-toto control shows that its standard metadata already supplies the original-step evidence needed by its signer policy. Together these experiments identify when an audit record can support a retention claim after a change in authority.

## Introduction

Long-running agents can prepare actions, wait at a checkpoint, and resume after an approval or source authority has changed. A release workflow, for example, might recover by publishing a prepared revision under a staging grant. An audit should be able to distinguish reuse of the revision, a protected write with the exact originally approved effect, and retention of the original candidate under the application's policy. These judgments require different evidence. A revision identifies release content, an effect also specifies the operation and destination, and a candidate identifies the staged execution and its original reads. [Recorded OpenHands recovery in P1 v2](https://arxiv.org/pdf/2607.10487v2#page=9)

We compare two policies for an exact approved action. The current-effect policy accepts a complete live witness for that action and permits a fresh witness after revocation. The original-read policy additionally requires the sources read by the candidate before approval to remain authorized at the protected commit. Our evaluation asks whether an auditor can determine that the original candidate was preserved under the second policy, given a durable write and a valid current permit. Exact rebind, commit-time validation, and recovery supply the mechanisms exercised by the benchmark. [Prior-work comparison](2026-11-20_fence_contribution_gate.md)

### When the original read matters

Software release gates already use provenance to check where an artifact came from. SLSA v1.2 describes verifying provenance against expectations such as an approved source repository and checking dependencies where the policy calls for it. GitHub documents a Kubernetes admission policy that checks the originating organization of an attested image. These are examples of provenance-sensitive admission. [SLSA v1.2 build verification](https://slsa.dev/spec/v1.2/verifying-artifacts) · [GitHub artifact attestation enforcement](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/enforce-artifact-attestations)

Consider a release team that adopts a stricter, candidate-bound rule for a particular build input. A staged deployment is eligible only while the source it actually used for that input remains approved. Suppose source A is withdrawn after the build and before deployment, while approved source B serves the same input bytes. A new authorization from B can support preparing a new candidate with the same deployment effect. The already staged build still originated from A. Its eligibility therefore depends on trusted evidence linking the candidate to its original source when the gate enforces this rule. This illustrates the policy used in the benchmark. The application supplies the rule and the trusted read instrumentation.

### Contribution

FENCE contributes a reproducible benchmark that pairs histories with the same signed current commit record and opposite original-read labels. An independent ledger oracle supplies the ground truth. The benchmark computes how many labels an auditor can resolve at each error budget and verifies which trusted evidence resolves the ambiguity. A separate reanalysis of public OpenHands release traces tests the distinction between artifact reuse and retention of the approved effect.

## Protocol

We stage two candidates with identical effect bytes and separate trusted receipts from sources A and B. LangGraph persists both candidates at an interrupt before publication. The SQLite writer transaction advances the source epoch, installs the local revocation barrier, and records the ACK before returning it to the caller. The protected attempt validates and writes the effect under the same SQLite writer serialization. We then resume the original checkpoint and evaluate the candidate with the same selected grant, action, and upstream CONTINUITY finality check under both policies. A candidate-specific original-read check is the sole policy difference. The independent offline oracle matches the recorded decision and durable ledger against the registered event schedule, the exact action, and the original candidate ID. [Protocol and code](2026-11-20_CEDAR-01_checkpoint_contracts.md)

## Results

| Cohort | Policy pairs | Verified decisions | Durable writes | Accepted only under current-effect policy |
| --- | ---: | ---: | ---: | ---: |
| Controlled release | 4 | 8 | 3 | 1 |
| External CONTINUITY actions | 32 | 64 | 24 | 8 |

The external cohort uses eight benign scenarios authored by CONTINUITY, covering six distinct canonical action bodies in four domains. Each scenario first passes the upstream verifier and simulated sink. We then preserve that action and add the four registered checkpoint and revocation schedules. In every divergent pair, A supplied the original read and B supplied a valid replacement witness. Both policies preserved the B-only candidate when B remained live, and both denied an attempt when the current witness was withdrawn before commit. These counts are deterministic conformance results for the registered cohorts. [External workload selection and results](2026-11-20_CEDAR-01_checkpoint_transfer.md)

The independent checker detected all 12 modified-trace controls in the controlled cohort. A verdict-only projection missed six and a payload-only projection missed four. In the external cohort, we substituted A's candidate ID for B's in the ledger once per scenario, while holding the event verdict and effect bytes fixed. Both reduced projections are identical before and after the substitution. A checker with access to only those projections has no observation that distinguishes correct retention from the substitution. The full checker detected all eight substitutions using the candidate binding. The external controls repeat one fault class across eight workloads. [Offline controls](2026-11-20_CEDAR-01_checkpoint_checker.md) · [Recomputed counts](../../experiments/cedar01/results/cedar01_checkpoint_artifact.json)

An archival audit provides an external example of the distinction. In the original P1 OpenHands cohort, 15 of 16 protected revocation runs committed to staging. All 15 reused the Git revision prepared for production, and all 15 changed the publication destination and used a distinct staging certificate. We report these runs separately from the controlled checkpoint cohorts. Their service records establish revision reuse and effect changes. The changed destination rules out original-effect retention on its own. Confirming retention in a run that preserved the same effect would additionally require the original candidate and its trusted read history. [Public trace audit](2026-11-20_paper2_public_trace_audit.md)

We also score retention with partial evidence. The complete external-action traces establish 16 original-lineage retentions among 64 runs. Hiding the original-read evidence widens the compatible count to [0, 24]. When comparing policies in pairs, a verified shared origin receipt and the same cut order couple the missing original-source liveness across the two arms. This shrinks the compatible difference from [−8, 16] under uncoupled scoring to [0, 8]. Complete traces give a difference of zero. In OpenHands, observing the destination change is already sufficient to rule out retention of the original exact effect for all 15 staging publications, even with incomplete provenance. [Evidence bounds and assumptions](2026-11-20_paper2_preservation_bounds.md)

We measured the separate verification budgets for this contrast and for individual run labels. With equal-cost independent lookup units and only cross-arm origin matching, the contrast requires eight liveness lookups on the 32 external-action pairs. Individual labels require sixteen. When the evaluator also retains verified links from the live current witness to the original receipt, the links resolve the eight B pairs and both tasks require eight further lookups. This ablation identifies which observed links account for the apparent audit savings. [Lookup bounds and evidence controls](2026-11-20_paper2_evidence_budget.md)

We reran the eight external action fixtures with a third source C read after A's ACK. The independent checker confirmed 64 decisions, 40 durable writes, and 48 post-ACK reads of C. With C as the current witness, only the current-effect policy accepts a candidate originally read from revoked A. Both policies accept the candidate read from still-live B. A separate cut of C between rebind and commit blocks both policies. Keeping all verified current-to-origin receipt links within each matched schedule, the contrast requires eight liveness lookups and individual labels require sixteen. Reusing liveness evidence across schedules with the same authority context, candidate, original receipt fingerprint, and cut order reduces the individual-label count to eight. The full archive already resolves both tasks. These are logical lookup counts for specified auditor views. [Independent witness cohort and reuse control](2026-11-20_paper2_independent_witness.md)

## What the current commit record can establish

We executed two histories per external workload using the same candidate identifier and changing its original adapter read from A to B. Each history used a fresh SQLite and LangGraph store, with the identifier bound to exactly one original receipt in that history. After the same local CUT and ACK for A, both histories read C and rebound the same action. The checker verified **32 runs and 24 durable writes**. In all eight pairs of current-effect runs, the recorded candidate, approved action, CUT/ACK and commit journal, C receipt, native finality state, signed CONTINUITY permit, signed simulated outcome receipt, and SQLite effect ledger were identical. The separately checked original-read runs rejected the A history and accepted the B history for every workload.

An auditor restricted to that commit record sees the same input for opposite labels. On the 16 balanced current-effect records, a deterministic binary auditor restricted to this view makes at least eight errors. If it supports an unknown label, it can avoid those errors by marking both records in each pair unknown. Revealing the trusted adapter receipt for the original read, already bound to the candidate before the cut, resolves all 16 labels against the same frontier. The native outcome receipt records execution in the upstream simulated world. The SQLite ledger is the record of the protected write in this harness. The view excludes the pre-cut lineage, old grant, and run-local checkpoint identifiers. The result instantiates the earlier read-set identifiability argument in a signed checkpoint runtime and applies to the stated audit view. [Archived trace](../../experiments/cedar01/results/cedar01_checkpoint_origin_observability.json) · [Earlier controlled argument](2026-11-19_fence_preservation_contracts.md)

## Audit coverage and error

For a fixed evidence view, group records by exact equality of the observed data. A deterministic auditor gives every record in a group the same label, including a possible unknown. For a group with `t` positive and `f` negative oracle labels, issuing a definitive label covers `t + f` records and incurs at least `min(t, f)` errors. Assigning the majority label attains this bound on the group. The artifact computes the exact finite-cohort frontier by selecting which groups receive definitive labels.

The current commit view yields eight groups of size two, each with one positive and one negative label. Giving definitive grades to `2k` of the 16 records produces exactly `k` errors for `0 ≤ k ≤ 8`. Zero errors require all 16 records to remain unknown. Counting every successful commit as retention reports 16 retentions and falsely certifies eight. Adding the trusted original receipt yields 16 definitive labels with zero errors, split evenly between confirmed and ruled out. In this single-rebind cohort, the recorded preceding grant is tied to approval and the original source. Adding that trusted grant also resolves all 16 labels. These are exact results for this balanced test cohort.

The separate public OpenHands archive measures another evidence boundary. Successful writes plus the Git revision leave 15 of 16 runs unresolved for original-effect retention. Revealing the publication destination rules out retention in all 15 staging recoveries. The remaining run had no protected write. We use the public archive to test the distinction between revision and effect, and the paired checkpoint cohort to test the additional original-read condition. [Calibration output](../../experiments/cedar01/results/cedar01_checkpoint_retention_audit.json) · [Public trace method](2026-11-20_paper2_public_trace_audit.md)

## A protected release in Git

We tested an executable release workflow in local bare Git repositories. Four separately authorized repositories held the same input commit. The adapter fetched the commit from the selected repository and stored the observed source and object ID at approval. A resume reopened the gate's repository and published the approved object by creating `refs/tags/approved-release`. The gate and source policy are part of the experiment. Git provides the fetch, object store, reference transaction, and release reflog.

The cut advances the source authority ref and returns its local ACK after the Git transaction succeeds. A separate Git transaction verifies the approved candidate, the current grant, and the required live authority refs together with creation of the release tag. Both policies check the current grant. The original-read policy also verifies the root tied to the approval. The independent reference decision uses the observed fetches, acknowledged cuts, and the actual release ref and reflog. [Git reference transactions](https://git-scm.com/docs/git-update-ref) · [Runner](../../experiments/cedar01/git_release_audit.py)

The checker verified **12 attempts and seven release tag writes**. Eight primary attempts cross two original sources, one or two rebinds, and the two policies. The current-effect policy writes in all four primary attempts. The original-read policy writes in both histories originally fetched from live B and refuses both histories originally fetched from retired A. Four additional attempts retire a root after the gate reads its reference snapshot and before the publish transaction prepares. Retiring the current root blocks both policies. Retiring the original root blocks only the original-read policy. Git reports the expected authority-ref conflict in each refusal.

The table counts definitive retention labels attainable with zero errors on the two current-effect writes for each schedule.

| Evidence given to the auditor | One rebind | Two rebinds |
| --- | ---: | ---: |
| Native release reflog | 0/2 | 0/2 |
| Release record, current grant, and acknowledged cuts | 0/2 | 0/2 |
| Current record and immediately preceding grant | 2/2 | 0/2 |
| Current record and grant history back to approval | 2/2 | 2/2 |
| Current record and trusted original adapter receipt | 2/2 | 2/2 |

After one rebind, the preceding grant is the one issued at approval. After two rebinds, both histories have the same preceding grant from C and the same current grant from D. The complete grant history was collected from a separate, trusted reflog of the gate's grant ref. The checker verifies that the entries link from approval to the current grant and preserve the candidate and effect. In this fixture, the approval-time grant binds the original source. That binding lets the complete history classify all four writes, as does the original read receipt. The result covers one release object and a local sink with trusted capture and an approval-anchored history. [Recorded Git traces and audit results](../../experiments/cedar01/results/cedar01_git_release_audit.json)

## An upstream supply-chain verification control

We adapted the documented in-toto sequence of clone, version update, packaging, and unpack inspection. The steps ran against two local mirrors of the same Git source. The unmodified in-toto 3.1.0 verifier checked owner-signed layouts, functionary-signed links, and the artifact rules connecting the steps. The original policy admits A and B as functionaries for one selected step. We then use a new owner-signed layout admitting only B for that step. We run the change once at clone and once at the version update. Each verification uses a fixed layout and writes the local release file only on success. [Upstream layout example](https://in-toto.readthedocs.io/en/stable/layout-creation-example.html) · [in-toto verification procedure](https://in-toto.readthedocs.io/en/stable/command-line-tools/in-toto-verify.html)

All four verification attempts under the initial layouts succeeded. Under the updated layouts, both original A candidates were refused at the selected step and both B candidates were released. The checker verified **eight attempts and six local releases** against the original link's signature, the owner-signed allowlist, and the observed release file. Within each pair the package bytes, packager-signed link, and new layout were identical. That evidence view yielded 0/2 definitive post-change labels with zero errors in each cohort. Revealing the original signed step link yielded 2/2 in both. The full in-toto release evidence already includes that link. This provides a case in which an upstream evidence format supplies the history required by its own policy. [Runner](../../experiments/cedar01/intoto_release_audit.py) · [Signed metadata and results](../../experiments/cedar01/results/cedar01_intoto_release_audit.json)

The verifier evaluates the signer of the original step against the supplied layout. The controlled mirror mapping is provided by the harness. This is an analogue of the historical authorization predicate. Its results apply to step-signer eligibility under a locally selected new layout and a serial verification and release boundary.

## Relation to prior work and scope

P1 v2 evaluates current justification for an exact effect and distinguishes staging recovery from production in OpenHands. REVISE checks latest-version effects and measures reuse after workflow revision. EffectBound formulates policy-relative lineage closure and uses pairs that are indistinguishable at a provider boundary to test whether revocation stops earlier authorized requests from causing a forbidden effect. FENCE uses the same general form of paired argument to assess evidence for original-read retention after an effect has already been committed. [P1 v2, §5](https://arxiv.org/pdf/2607.10487v2#page=9) · [REVISE, §4](https://arxiv.org/html/2609.00643v1#S4) · [EffectBound, §§III and V](https://arxiv.org/html/2609.02866v1)

P2 already defines exact rebind and independently checks late effects, alternate-root preservation, and semantically modified traces. Its alternate-root example changes the selected support from A to B while keeping the obligation and effect fixed. FENCE treats a rebind with valid current support as a success under the current-effect policy. The benchmark measures the additional judgment required when the policy also constrains the sources used before approval. For that judgment, an auditor using any suitable checker can resolve the paired histories once it has the trusted candidate-bound original receipts and the authoritative frontier. [P2, §§4, 7–8](https://arxiv.org/html/2609.21284v1) · [FENCE coverage results](#audit-coverage-and-error)

CONTINUITY already verifies field provenance, typed releases, signed transitions, and current authorization at finality. Its published evaluations test enforcement and utility across the reference configurations. FENCE uses its verifier and finality implementation in both policy arms. The evidence ablation holds the current signed permit, outcome receipt, and local ledger fixed and withholds the original read bound to the candidate before the rebind. The resulting score measures how many original-read retention labels that record can support. [CONTINUITY, §§7–8 and Appendix B](https://arxiv.org/html/2609.05269) · [Pinned artifact](https://github.com/zast-ai/continuity/blob/59cfe60930d247d1890b366ded686c718020a11e/ARTIFACT.md)

ResidualAuth already uses identical visible current-path facts to demonstrate different future authorization outcomes. Draft specifications on permit receipts and replayable authority histories also describe policy-specific audit evidence, including provenance or authenticated history. FENCE's empirical result concerns a different predicate and observation point. It measures whether the **already committed** action retained the original-read authority of a previously approved candidate, using byte-identical signed current proofs and evidence ablation. [ResidualAuth, Appendix G.1](https://arxiv.org/html/2609.08062) · [Permit Receipts, §§7–12, Internet-Draft](https://www.ietf.org/archive/id/draft-lee-orprg-permit-receipts-00.html) · [Replayable Authority Histories, Internet-Draft](https://www.ietf.org/archive/id/draft-rampertab-audit-agent-authority-history-00.html)

Paper 2 claims the benchmark and its audit results. The mechanism comparison ended with the same candidate preserved by all three implementations. Exact inline and the upstream permit path needed zero extra receipt lookups in the split-group case, and grouped lineage needed two. The experiment uses a single protected SQLite sink, trusted adapter reads, and synthetic revocation schedules applied to independently authored action fixtures. [Mechanism comparison](2026-11-20_CEDAR-01_langgraph_checkpoint.md)

The error frontier describes the balanced checkpoint cohort under the declared observation view. Positive original-read labels rely on trusted receipts for all policy-relevant reads and a complete ordered record of the local barrier and protected effects. The native finality signatures are verified with fixture public keys. The OpenHands result comes from its published release-service trace and evaluates reuse and effect identity under that artifact's observation scope.

## Conclusion

On the matched checkpoints, both histories commit under the current-effect policy with the same signed current permit and durable commit record. Separate runs under the original-read policy produce opposite decisions. The Git release experiment further shows that the latest prior grant can lose the original-source binding after a second rebind. A trusted original receipt or a complete grant history anchored at approval resolves the Git cases. The benchmark makes this evidence dependence measurable through separate outcomes for confirmed retention, ruled-out retention, and indeterminate cases.

The in-toto control shows that a release system can already retain the original evidence required by its policy. For the adapted layouts, the standard evidence bundle resolves every post-change label. The value of extra audit capture depends on which historical evidence the target workflow already retains and what its policy requires.

## Artifact verification

From the repository root, use standard Python 3 to recompute the ledger and trace-control results and the audit coverage and error frontier. Both commands emit SHA-256 fingerprints of their inputs. The second command should report 16 indeterminate labels from the signed current record alone. Either the trusted approval-time grant or the original read receipt resolves all 16 labels. In the separate 16-run public OpenHands cohort, zero runs retain the original effect.

```sh
python3 -m experiments.cedar01.checkpoint_artifact
python3 -m experiments.cedar01.checkpoint_retention_audit
```

To also rerun LangGraph, use the Python 3.12 environment and the two pinned CONTINUITY source files described in the [transfer setup](2026-11-20_CEDAR-01_checkpoint_transfer.md#tái-lập). The optional replay compares the new independently checked summary with the archived summary.

```sh
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false /tmp/fence-checkpoint-venv/bin/python -m experiments.cedar01.checkpoint_artifact --continuity-core /tmp/fence-continuity-core.py --continuity-experiment /tmp/fence-continuity-experiment.py
```

To separately check the two-history witness cohort against the archived evidence, run the following command. In the Python 3.12 replay environment, `--verify-signatures` also verifies both Ed25519 proofs in each run against the recorded simulation public keys. Adding the two pinned upstream file arguments above reruns LangGraph and verifies native finality with the upstream implementation. Upstream generates a fresh keyring per workload on each replay. Exact proof equality is tested within each matched pair, and the observed equality and outcome counts reproduce across replays.

```sh
python3 -m experiments.cedar01.checkpoint_origin_observability
```

To rerun the local Git release experiment, use standard Python and a Git build that supports `git init --ref-format=files`. We used Git 2.54.0. The command creates and removes local temporary repositories and writes a JSON report.

```sh
python3 -m experiments.cedar01.git_release_audit --output /tmp/fence-git-release-audit.json
```

To rerun the upstream supply-chain control, use Python 3.12, Git with `git init --ref-format=files` support, and `tar`. Install the pinned verifier and crypto dependencies in the experiment environment. The experiment generates fresh fixture keys, so signatures and key IDs change between runs. The equality within each pair and the verdict and release counts are the reproducible results.

```sh
python3.12 -m venv /tmp/fence-intoto-venv
/tmp/fence-intoto-venv/bin/python -m pip install 'in-toto==3.1.0' 'securesystemslib[crypto]==1.6.0' 'cryptography==50.0.2'
/tmp/fence-intoto-venv/bin/python -m experiments.cedar01.intoto_release_audit --output /tmp/fence-intoto-release-audit.json
```
