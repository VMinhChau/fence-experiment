# What Can a Commit Record Tell Us About an Agent's Original Candidate?

Anonymous Author(s)

## Abstract

When an agent obtains a fresh permit for an approved action after a source is revoked, can an auditor still certify that the original preparation met a source-eligibility rule? We evaluate a rule that requires the sources actually read during preparation to remain authorized at the write. In eight matched LangGraph workload pairs, all 16 actions commit under the current-effect policy. Treating those successes as proof of original-read eligibility would falsely certify eight writes. A deterministic auditor restricted to the signed current record and authority journal must leave all 16 unresolved to avoid errors. Both a trusted receipt of the original read and an approval-time grant bound to that read resolve all 16 when combined with the same journal. In a local Git release experiment, retaining only the immediately preceding grant resolves 2/2 labels after one rebind and 0/2 after two. In an in-toto control, the standard signed step link supplies the binding required by its signer policy. The benchmark lets evaluators test whether their existing records support a specific audit judgment after authority changes.

**Keywords.** agent authorization, revocation, audit evidence, provenance, software releases

## Introduction

A release engineer may need to certify that a published artifact was prepared from an approved source. Consider an agent that reads from one of two mirrors serving identical bytes. The team approves the change and withdraws one mirror while the change is staged. A fresh permit can authorize publishing the same change. If the release policy requires the original mirror to remain authorized through publication, certification requires evidence of which mirror was used and whether it was authorized at the write. Existing supply-chain checks for expected repositories and dependencies motivate our controlled test of this rule. [\[7\]](#ref-7)

An approved effect specifies the action, its arguments, and its destination. The candidate also identifies the preparation that produced it. In a published OpenHands recovery experiment, 15 of 16 protected revocation runs reused the prepared Git revision and published to staging under a separate certificate [\[9\]](#ref-9). The destination change is visible in those records. We hold the effect and current authorization record fixed to test what can establish the earlier source.

We contribute a paired benchmark and an independent checker for original-read eligibility. The benchmark compares the records an auditor can access for the same protected writes, holding the reference labels and authority journal fixed. We evaluate the current record and two forms of approval-time evidence, test whether retaining the latest prior grant survives a second rebind, and use unmodified in-toto to check when existing signed provenance already supplies the binding required by a related policy.

## Policies and audit method

### Two policies for one approved effect

The *current-effect* policy accepts a staged action when the action matches the approved effect and a valid current grant covers that effect at the protected write. Following exact rebind [\[14\]](#ref-14), replacement authority preserves the candidate's approved action, arguments, and destination. The *original-read* policy adds a requirement. Every source actually read to produce the candidate must still be authorized at the write. The benchmark fixes immediate source withdrawal and a single protected sink in each paired run. For both policies, a successful rebind leaves the original adapter read unchanged.

A successful current-effect write is *eligible* if the original-read rule would also have allowed that candidate and effect at the time of the write. Otherwise the write is *ineligible*. The reference label judges the added original-read predicate on a write authorized by the current-effect rule. An auditor receives a specified projection of the trace and returns eligible, ineligible, or unknown. We count definitive labels at a given error budget by comparing the first two answers with the independent reference labels.

### Paired histories and reference labels

We use two independently provisioned histories per workload (Figure 1). The same candidate identifier denotes a single staged candidate in each run. At preparation the source adapter returns the same bytes from A in one history and from B in the other, with a separate trusted receipt that identifies the actual source. The identifier is bound to its original read in that run. After approval, LangGraph 1.0.4 persists the staged candidate at an interrupt [\[5\]](#ref-5). The local SQLite authority transaction advances A's epoch and records the revocation barrier and acknowledgement. The acknowledgement is returned after commitment of that transaction. B remains live. After the acknowledgement, the workflow reads an independent C and obtains the same replacement grant for the same effect in both histories. The protected attempt checks authority and writes the effect under SQLite writer serialization. Scope is local to that protected write boundary.

**Figure 1.** Each workload uses the same approved effect and local authority schedule in both histories. The original source changes. Each policy is executed in a separate run.

| Ordered event | History A | History B |
| --- | --- | --- |
| Original read | A | B |
| Approve and checkpoint | Same candidate ID | Same candidate ID |
| Local withdrawal and ACK | Withdraw A | Withdraw A |
| Read and rebind | Live C | Live C |
| Current-effect policy | Writes | Writes |
| Original-read policy | Refuses | Writes |

The offline checker uses its own expected schedule and rule. It verifies the candidate-to-read binding, matches each action to the registered workload, reconstructs the authority frontier from ordered events, and checks the decision and resulting effect ledger. It takes the observed reads from the adapter and the observed write from the sink. It does not invoke the writer's authorization decision functions. We run each history under both policies and compare the original-read outcomes with the labels reconstructed for the successful current-effect runs.

### Observation equality and coverage

The current record is a defined subset of the execution history. It combines the candidate identifier, approved effect, commit and authority journal, current adapter receipt for C, native finality state, signed current permit, signed simulated outcome, and SQLite effect ledger. Pre-withdrawal adapter receipts, the earlier grant, and run-local checkpoint identifiers are available in the harness. For the baseline view we withhold them from the auditor. We then expose the original receipt or the approval-time grant separately on the same writes. The grant is usable here because the harness binds it to the actual read at approval. Both variants need authoritative evidence about whether that source was live at the protected write.

A deterministic auditor gives identical observations the same answer. For a group of `t` eligible and `f` ineligible writes, a definitive answer covers `t+f` writes. It makes at least `min(t, f)` errors, attained by assigning the majority label. An unknown answer covers zero writes. Choosing which groups to label gives the exact coverage at each error budget for the observed records.

## Checkpoint results

The workloads use eight benign CONTINUITY scenario templates, with six distinct canonical action bodies across workspace, finance, deployment, and delegation tasks [\[13\]](#ref-13), [\[12\]](#ref-12). We preserve the upstream action bodies and run the source withdrawal schedules locally. Each attempt uses the upstream finality check and simulated outcome. The downstream SQLite ledger separately records the protected write in the harness. The reference checker verifies the archived results, and the artifact supports verification of the native Ed25519 signatures using the recorded fixture public keys.

The 32 attempts produce 24 durable writes. Current-effect writes all 16 staged actions. Original-read writes the eight staged actions prepared from B and refuses the eight read from A. Each workload produces a pair of current-effect writes with equal observations and opposite reference labels. The paired runs share candidate identifiers and fixture inputs by design. The signed permit and outcome bind the same current effect in both runs.

**Table 1.** Checkpoint audit results for the 16 successful current-effect writes. The minimum error column assumes a definitive label for every write.

| Evidence available | Definitive at zero errors | Min. errors if all labeled |
| --- | ---: | ---: |
| Current record | 0/16 | 8 |
| Add trusted approval-time grant | 16/16 | 0 |
| Add trusted original read receipt | 16/16 | 0 |

The balanced pairs give the lower bound in Table 1. At zero errors all 16 labels remain unknown. Definitively labeling `2k` records requires at least `k` errors for `0 ≤ k ≤ 8`. An auditor that treats every successful write as evidence of original-read eligibility would issue eight false certifications. The empirical result is that the specified records are equal after checkpoint and write operations, and that adding either available approval-time record restores all eight eligible and eight ineligible labels. In this single-rebind cohort the immediately preceding grant is the approval-time grant.

### Partial recovery of the original read

We replay every subset of the 16 original-read receipts offline with the checked authority journal and current write record available. The checker sees each write's own recovered receipt when present and returns unknown otherwise. The paired-run reference labels are used only for scoring. In each of the 65,536 subsets of these same writes, recovering `k` receipts yields exactly `k` definitive labels with zero errors. This checks that the auditor can report the writes it resolves while leaving the rest unknown.

## Git release and in-toto control

### Git release after successive rebinds

We use local bare Git repositories containing the same input commit, each with separately controlled source authority. The adapter fetches from the selected repository and records the actual source and object ID at approval. The gate later reopens the persisted release repository. It publishes the staged revision by creating a protected tag. The harness provides the grant and authority model. Git provides fetch, the object store, the reflog, and reference transactions [\[3\]](#ref-3). A withdrawal advances the source's authority ref before the local acknowledgement. Publication verifies the candidate, grant, and relevant source refs in the same transaction that creates the tag. The reference checker verifies the observed fetch, withdrawal order, release ref, and reflog.

Eight primary attempts cross two origin sources, one or two rebinds, and both policies. Current-effect writes all four releases. Original-read writes the two prepared from B. Four additional attempts retire a root after the gate reads its authority snapshot and before the release transaction prepares. Retiring the current root blocks both policies. Retiring the original root blocks original-read and permits current-effect. There are seven confirmed ref writes across twelve attempts.

Table 2 reports the zero-error coverage on the four primary current-effect writes. The immediate predecessor distinguishes the sources after one rebind. After a second rebind, both histories have the same predecessor C and current grant D. The native release reflog records the published revision. The gate has a separate grant-ref reflog. We verify an unbroken chain from the approval grant to the current grant, checking the candidate and effect on the linked records. Recovering the approval-time source binding from that chain or from the original receipt resolves both pairs. A directly available trusted approval-time grant with that binding is sufficient for the same judgment in this fixture.

**Table 2.** Git audit results. Cells count definitive labels at zero errors among the two successful current-effect releases per schedule.

| Evidence available | One rebind | Two rebinds |
| --- | ---: | ---: |
| Native release reflog | 0/2 | 0/2 |
| Current grant, release, and cuts | 0/2 | 0/2 |
| Add immediately preceding grant | 2/2 | 0/2 |
| Add grant history back to approval | 2/2 | 2/2 |
| Add trusted original read receipt | 2/2 | 2/2 |

### In-toto signer eligibility

We adapt the documented in-toto clone, version update, packaging, and unpack inspection sequence [\[11\]](#ref-11), [\[4\]](#ref-4). Two local mirrors supply the same source revision. The unmodified in-toto 3.1.0 verifier checks the owner signature on the layout, the functionary signatures on step links, and the artifact rules. The original layout admits A and B as functionaries for a selected step. A replacement owner-signed layout admits only B for that step. We exercise the change at clone and at version update in separate configurations. Each verification uses a fixed layout and writes the local release file on success. The reference check uses the original link's signature, the updated owner-signed eligibility rule, and the observed release file.

All four initial verifications succeed. Under the updated layouts the two A histories are refused and the two B histories release, for eight attempts and six releases overall. Within each pair, the package bytes, signed packaging link, and updated layout are identical. Those fields yield zero definitive signer-eligibility labels at zero errors across both pairs. Exposing the original signed step link resolves all four labels. That link is already part of full in-toto verification. The harness associates each signer with a mirror. The check concerns original step-signer eligibility under a new fixed layout, with a serial verification and release boundary.

## Related work

CommitGate [\[9\]](#ref-9) validates the current authority for permanent effects and demonstrates recovery to a different destination. Root-scoped quiescence [\[14\]](#ref-14) defines exact rebind and tests preservation under alternate roots. Guarded Commits [\[1\]](#ref-1) binds human review evidence to protected effects. CONTINUITY [\[13\]](#ref-13) supplies current finality, typed provenance, signed transitions, and audited policy decisions. We use those mechanisms as context and reuse the native CONTINUITY permit path. The measured predicate asks whether a committed action also retained the authority of the actual source used by its original staged candidate. The observation view is the evidence available to an auditor after the write.

Prior work uses pairs with identical observations to test whether an authority state summary preserves future authorization behavior [\[2\]](#ref-2) and whether a provider boundary suffices to establish effect closure [\[10\]](#ref-10). We apply that comparison to the historical source-eligibility predicate. Proposed permit receipts specify verification for a current effect, and replayable authority histories retain evidence for recomputing recorded authorization decisions [\[6\]](#ref-6), [\[8\]](#ref-8). An authority history that records the actual read at approval and the authorization at the write can supply both facts needed by our audit. Our experiments test when a shorter view, such as the current receipt or the most recent predecessor, loses that binding.

AuthMem-Bench varies source authority for a fixed claim and task to measure its loss during memory consolidation and the resulting action errors. We withdraw authority between approval and commitment, then test the evidence for a historical eligibility judgment after an exact-effect rebind. [\[15\]](#ref-15)

## Practical scope and audit procedure

**A release record in practice.** Kubernetes checks build provenance against the project's promotion policy and publishes a signed SLSA Verification Summary (VSA) with the artifact digest, policy commit, verified levels, and references to input attestations. For Security Profiles Operator v1.1.1, the public operator image and bundle summaries both report `PASSED` under the same warning-mode policy. The image summary reports Build Level 3 and the bundle summary reports Level 1. In a documented dry run against the existing staging attestations, the proposed Level 3 policy rejected the v1.1.1 bundle while accepting the per-architecture operator images at Level 3. The policy change left the artifact digests unchanged. This shows why a release engineer needs the policy version and verified levels to interpret an earlier verdict. The dry run checks the provenance policy on existing builds. It does not record a source withdrawal between approval and publication of the same candidate. [\[16\]](#ref-16) · [\[17\]](#ref-17) · [\[18\]](#ref-18) · [\[19\]](#ref-19)

**Tracing a delegated upload.** Debian's tag2upload requires the original Git tag to be signed by an authorized uploader for the package. The service signs the upload with its own key and the package metadata retains the original Git tag object ID and signing-key fingerprint. For `gardendevd 0.2-4`, the original tag ID matches across the queued job, the published source package metadata, and the archive acceptance notice. These records let an archive operator trace the package back to the original upload instruction. The documented rule concerns the upload signer. The records establish the binding to that instruction and leave any change in the signer's authorization during the wait unobserved. [\[20\]](#ref-20) · [\[21\]](#ref-21) · [\[22\]](#ref-22) · [\[23\]](#ref-23) · [\[24\]](#ref-24) · [\[25\]](#ref-25)

**Using the audit result.** To check the original-read rule, link the write to the approved candidate. Recover the source and authorization epoch for each relevant read and check those epochs at the write. Certify this condition when the records establish that all required sources were live. Withhold certification if a required source was withdrawn before the write. A later release may require fresh preparation and approval. If the evidence cannot settle the judgment, report it as unknown and request the missing records.

## Limitations

The eight pairs span six distinct externally authored action bodies. The original-read policy, adapter, and withdrawal schedule are controlled additions. The balanced pairs serve as counterexamples for the stated record view. The receipt subsets reuse the same writes, and the study estimates neither incidence nor audit cost in deployments. We assume trustworthy capture of the policy-relevant reads and a complete, ordered authority history for a single protected sink. The results cover an instrumented preparation step. Establishing source dependence in arbitrary model outputs would need separate evidence. Git tests a local release gate, and in-toto tests a related signer policy. The public release records motivate the investigation. We have yet to observe the same audit failure or a resulting operational decision in an independently operated workflow under the original-read rule.

## Conclusion

In the paired checkpoint runs, a valid current-effect permit leaves original-read eligibility unresolved unless the auditor can recover the binding to the read at approval. The local Git results show how a second rebind can erase that binding from the latest-predecessor view. The in-toto control shows that a standard signed link can already supply it for a related signer policy. The benchmark lets release-system evaluators check which of their retained records support certification under their policy.

## Data Availability

The [anonymous supplement](paper2-reproduction.zip) provides the workload manifest and archived traces. It also includes checkers and instructions to rerun each experiment.

**AI use.** Generative AI assisted the preparation and editing of the text and the assembly and verification of the reproduction package.

## References

1. <a id="ref-1"></a>Laurent Bindschaedler, Ferdi Kossmann, Chunwei Liu, and Jason Mohoney, 2026. [Guarded Commits: Transactional Human Approvals for LLM Workflows](https://arxiv.org/abs/2610.00037). arXiv:2610.00037.
2. <a id="ref-2"></a>Moonwon Choi, Seokho Jeong, Sian Choi, and Seunggeun Lee, 2026. [ResidualAuth: What Authorization State Must Language Agents Preserve under Revocable Delegation?](https://arxiv.org/abs/2609.08062v2). arXiv:2609.08062v2.
3. <a id="ref-3"></a>Git Project, n.d. [git-update-ref Manual](https://git-scm.com/docs/git-update-ref). Accessed November 2026.
4. <a id="ref-4"></a>in-toto Project, n.d. [Software Supply Chain Layout Creation](https://in-toto.readthedocs.io/en/stable/layout-creation-example.html). Accessed November 2026.
5. <a id="ref-5"></a>LangChain, n.d. [LangGraph Documentation: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts). Accessed November 2026.
6. <a id="ref-6"></a>Y. B. Lee, 2026. [Permit Receipts for Permit-Before-Commit Authorization of AI-Agent and Workload External Effects](https://www.ietf.org/archive/id/draft-lee-orprg-permit-receipts-00.html). Internet-Draft draft-lee-orprg-permit-receipts-00, work in progress.
7. <a id="ref-7"></a>Open Source Security Foundation, n.d. [Verifying Artifacts. SLSA Specification v1.2](https://slsa.dev/spec/v1.2/verifying-artifacts). Accessed November 2026.
8. <a id="ref-8"></a>R. Rampertab, 2026. [Replayable Authority Histories for Auditing Automated Agents](https://www.ietf.org/archive/id/draft-rampertab-audit-agent-authority-history-00.html). Internet-Draft draft-rampertab-audit-agent-authority-history-00, work in progress.
9. <a id="ref-9"></a>Igor Santos-Grueiro, 2026. [Temporary Authority, Permanent Effects: Commit-Time Authorization for LLM Agents](https://arxiv.org/abs/2607.10487v2). arXiv:2607.10487v2.
10. <a id="ref-10"></a>Igor Santos-Grueiro, 2026. [When Does Authorization End? Effect Closure at Provider Boundaries](https://arxiv.org/abs/2609.02866v1). arXiv:2609.02866v1.
11. <a id="ref-11"></a>Santiago Torres-Arias, Hammad Afzali, Trishank Karthik Kuppusamy, Reza Curtmola, and Justin Cappos, 2019. [in-toto: Providing farm-to-table guarantees for bits and bytes](https://www.usenix.org/conference/usenixsecurity19/presentation/torres-arias). 28th USENIX Security Symposium (USENIX Security 19). 1393–1410.
12. <a id="ref-12"></a>Chris Zheng and Geng Yang, 2026. [CONTINUITY Reproducibility Artifact](https://github.com/zast-ai/continuity/blob/59cfe60930d247d1890b366ded686c718020a11e/ARTIFACT.md). Artifact revision 59cfe60930d2.
13. <a id="ref-13"></a>Chris Zheng and Geng Yang, 2026. [CONTINUITY: Security-Context Contracts for Composable LLM Agent Controls](https://arxiv.org/abs/2609.05269). arXiv:2609.05269.
14. <a id="ref-14"></a>Genliang Zhu and Chu Wang, 2026. [Authorization Revocation for Long-Running AI Agents: Root-Scoped Quiescence under Delegation and Asynchronous Execution](https://arxiv.org/abs/2609.21284v1). arXiv:2609.21284v1.
15. <a id="ref-15"></a>Qiuyang Zhan, Rui Zhang, Sheng Guo, Lepeng Zhao, and Zhuotao Liu, 2026. [When Memory Becomes Authority: Benchmarking Authority Collapse at the Memory Consolidation Boundary](https://arxiv.org/abs/2608.01679v2). arXiv:2608.01679v2.
16. <a id="ref-16"></a>Sascha Grunert, 2026. [One Signed Answer: SLSA Verification Summaries for registry.k8s.io Images](https://www.kubernetes.dev/blog/2026/10/28/registry-k8s-io-verification-summaries/). Kubernetes Contributors.
17. <a id="ref-17"></a>Kubernetes Contributors, 2026. [Require level 3 and check the caller in the SPO provenance policy](https://github.com/kubernetes/k8s.io/pull/10072). Pull request 10072.
18. <a id="ref-18"></a>Kubernetes Contributors, 2026. [Security Profiles Operator v1.1.1 operator image verification summary](https://registry.k8s.io/v2/security-profiles-operator/security-profiles-operator/blobs/sha256:9fd861320f181019a929ad558169723cbf839ae1210a4a0ac1e0b79ce76747b6). Registry attestation.
19. <a id="ref-19"></a>Kubernetes Contributors, 2026. [Security Profiles Operator v1.1.1 bundle verification summary](https://registry.k8s.io/v2/security-profiles-operator/security-profiles-operator-bundle/blobs/sha256:a8f87929f8055df0239d39932830a31e676550770ae041bf27a2c927b5fa248e). Registry attestation.
20. <a id="ref-20"></a>Debian Project, n.d. [tag2upload(5): Protocol for Uploading to Debian via Signed Git Tag](https://manpages.debian.org/unstable/git-debpush/tag2upload.5.en.html). Accessed November 2026.
21. <a id="ref-21"></a>Debian Project, n.d. [Debian Policy Manual, Git-Tag-Info](https://www.debian.org/doc/debian-policy/ch-controlfields.html#git-tag-info). Accessed November 2026.
22. <a id="ref-22"></a>Debian Project, n.d. [tag2upload Service, Signatures and Traceability](https://wiki.debian.org/tag2upload/#Signatures_and_traceability). Accessed November 2026.
23. <a id="ref-23"></a>Debian Project, 2026. [tag2upload Job 8268](https://tag2upload.debian.org/job/8268).
24. <a id="ref-24"></a>Debian Project, 2026. [Source Package Metadata for gardendevd 0.2-4](https://deb.debian.org/debian/pool/main/g/gardendevd/gardendevd_0.2-4.dsc).
25. <a id="ref-25"></a>Debian Project, 2026. [Accepted gardendevd 0.2-4 (Source) into unstable](https://tracker.debian.org/news/1827731/accepted-gardendevd-02-4-source-into-unstable/).
