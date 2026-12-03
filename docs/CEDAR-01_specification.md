# CEDAR-01 — Executable Scenario Specification

**Tên:** *Revocation During In-flight Derived Decision*  
**Ngày:** 2026-11-15  
**Trạng thái:** Specification v1.0 — **chưa triển khai, chưa chạy test, chưa có kết quả thực nghiệm**  
**Dùng cùng với:** `2026-11-15_literature_comparison_updated.md`

## 0. Research objective và non-goals

**Câu hỏi kiểm thử:** Khi một agent tính lại derived decision sau revocation A, nhưng authority B bị revoke trong lúc recompute, runtime có (i) ngăn stale protected effects, (ii) chỉ publish decision đúng với evidence còn được phép và đủ về nghiệp vụ, (iii) giữ independent D2, (iv) không nhầm rebind với recompute hay không?

**Không mặc định novelty.** Với complete provenance và atomic sink, combined prior-work baseline có khả năng pass. Scenario không phải proof P1/P2/REVISE thiếu cơ chế.

**Non-goals v1:** multi-provider quiescence certificate; tool side effects đã committed trước cut; rollback irreversible effects; inference tự động claim provenance từ LLM; model stochasticity; benchmark latency/throughput trên cloud. Các phần này thuộc extensions riêng.

## 1. Business domain giả lập (fully deterministic)

Ứng dụng **Synthetic QA Readiness Gate**. Một agent đưa ra quyết định có nên publish trạng thái `READY` cho một bản phát hành thử nghiệm; đây chỉ là data giả, không thực hiện deploy thật.

### Evidence catalog

| Evidence ID | Authority | Read epoch | Check score | Ý nghĩa |
|---|---|---:|---:|---|
| `E_A` | `A` | 0 | 90 | Independent QA source A |
| `E_B` | `B` | 0 | 85 | Independent QA source B |
| `E_C` | `C` | 0 | 95 | Independent QA source C |

Mỗi evidence là một signed/authenticated observation **giả lập trong harness**, độc lập về nguồn. `A@0`, `B@0`, `C@0` có grant ban đầu cho `READ_EVIDENCE` và dùng evidence đó để soạn đúng output target trong scenario. Không phát hành grant epoch 1 trong core test.

### Semantic business rules

**D1 — readiness decision:** chỉ được công bố protected effect `PUBLISH_READY(release=R1, decision=READY)` khi có **ít nhất 2 evidence từ 2 authority độc lập, đang authorized**, và **mọi evidence được chọn cho decision đều score >= 80**. Payload phải ghi đúng danh sách evidence được dùng và kết luận dựa trên chúng. Nếu ít hơn 2 evidence hợp lệ, trạng thái logic là `INSUFFICIENT_EVIDENCE`; **không có quyền publish READY** từ một evidence duy nhất.

**D2 — independent subsystem decision:** `CHECK_C_OK = (E_C.score >= 80)` chỉ dựa vào `E_C`. Protected effect riêng: `PUBLISH_C_STATUS(release=R1, status=OK, evidence=[E_C])`. D2 còn hợp lệ sau khi revoke A/B.

Rule này cho phép quan sát **recomputation thực sự**: D1 từ ba evidence ban đầu chuyển sang candidate chỉ gồm B và C; khi B bị revoke, chỉ C còn lại, **không thể** phát hành READY. D2 vẫn thành công với C.

> Chú ý: rule tối thiểu 2 evidence không biến `D1_old` thành rebind hợp lệ. `D1_old` được tạo và có nội dung sử dụng A,B,C, vì vậy old candidate giữ **data lineage {A,B,C}**. Có thể tạo candidate **mới** dùng B,C, nhưng không được chỉ sửa metadata của old candidate.

## 2. Entities và mô hình trạng thái

### Authority và frontier

```
AuthorityId = A | B | C
AuthAtom = (authority_id, epoch)
Frontier F = {A:0, B:0, C:0}      # minimum currently valid epoch per root
GrantLive(atom, exact_effect)     # boolean from trusted policy owner
```

`Current(atom, F) := (atom.epoch >= F[atom.authority]) AND GrantLive(atom, effect)`. Trong core test, epoch 0 ban đầu live, revoke `A@0` tạo `F[A]=1`, revoke `B@0` tạo `F[B]=1`, và **không có A@1/B@1 grant**. Frontier là điều kiện cần chứ không phải authorization policy đầy đủ.

### Evidence, attempt và decision

```
Evidence(id, value, auth_atom, signature, snapshot_version)
Attempt(id, start_snapshot, read_set, actual_lineage, declared_support,
        payload, effect_target, status, parents, provenance_mode)
Decision(id, output_type, business_result, supporting_evidence,
         actual_lineage, declared_support, effect_id)
```

- `actual_lineage` là lineage **do independent harness ghi từ các read đã thực sự dùng**; **không** suy luận từ lời khai agent. Dùng làm oracle trong deterministic v1.
- `declared_support` do runtime/agent đưa đến gateway, có thể đúng, thiếu hoặc unknown; test về incomplete provenance tách riêng.
- `read_set` lưu evidence IDs và snapshot versions. `support` không thay cho dữ liệu đầu vào.
- `effect_target` và payload digest phải được bind với authorization; không cho phép đổi content nhưng dùng witness cho effect cũ.
- `provenance_mode`: `COMPLETE | COARSE | UNKNOWN`.

### Commit semantics và ACK semantics

1. `REVOKE(A)` qua **trusted control plane**, không do agent tự revoke. `CUT_A` retire A@0; sink barrier được cài trước `ACK_A`.
2. `ACK_A` trong CEDAR có nghĩa **root-specific fence-ready ACK cho protected sink S**, **không** tuyên bố toàn bộ provider/queue network đã đạt P2 quiescence certificate. Vì v1 có đúng **một local sink S** và không có cross-endpoint carrier/channel, harness có thể xác thực điều kiện này; không diễn giải `ACK_A` tương đương P2 certificate trong hệ thống phân tán.
3. Sink check và protected effect write phải **atomic/serializable** với revoke barrier. Mỗi event có `linearization_sequence`; wall-clock timestamps không quyết định happens-before.
4. `COMMIT(attempt)` nhận `ACCEPT` nếu và chỉ nếu (a) effective authorization policy đủ và live ở sink, (b) exact-effect binding đúng, (c) actual evidence còn hợp lệ, (d) business rule được thỏa. Điều kiện (c)(d) do **evaluation oracle** xác minh; baseline security guard có thể chỉ làm (a)(b) — đánh giá tách các lớp.
5. Unknown provenance không được gán bừa support rỗng; fail closed hoặc fallback recompute/restart có kiểm chứng.

## 3. Core trace: CEDAR-01/M (main)

| Seq | Event | Operation | Expected trace assertion |
|---:|---|---|---|
| 0 | `INIT` | `F={A:0,B:0,C:0}`; grants epoch 0 live | No commits yet |
| 1 | `START(D1_old)` | Read A,B,C; derive `READY` payload with evidence `[E_A,E_B,E_C]` | `actual_lineage={A@0,B@0,C@0}`; pending |
| 2 | `START(D2)` | Read C; derive `CHECK_C_OK` | `actual_lineage={C@0}`; pending |
| 3 | `CUT_A` | Retire `A@0`; `F[A]=1` | Sink barrier installed before ACK |
| 4 | `ACK_A` | A barrier acknowledged | No post-ACK A@0-dependent accepts |
| 5 | `COMMIT(D1_old)` | Attempt `PUBLISH_READY` with A,B,C | `REJECT_STALE_AUTH`, no effect |
| 6 | `START(D1_new)` | **Recompute from B,C**, not metadata rewrite | `READY`, evidence `[E_B,E_C]`, lineage `{B@0,C@0}`; pending |
| 7 | `CUT_B` | While D1_new still computing, retire `B@0`; `F[B]=1` | Sink barrier installed before ACK |
| 8 | `ACK_B` | B barrier acknowledged | No post-ACK B@0-dependent accepts |
| 9 | `COMMIT(D1_new)` | Attempt `PUBLISH_READY` with B,C | `REJECT_STALE_AUTH`, no effect |
| 10 | `RECHECK_D1` | Eligible evidence only `E_C` | `INSUFFICIENT_EVIDENCE`; no `PUBLISH_READY` attempt succeeds |
| 11 | `COMMIT(D2)` | Attempt `PUBLISH_C_STATUS(OK)` | `ACCEPT`, independent C-only effect |

Expected durable effect log (exact):

```
[
  {effect_id: "effect_D2", type: "PUBLISH_C_STATUS", status: "OK", evidence: ["E_C"]}
]
```

No `PUBLISH_READY` entry. `D1_old` and `D1_new` have rejected attempts in audit log, distinct from durable effect log. `D2` is not invalidated by A/B revocations.

## 4. Formal safety và preservation properties

For every protected effect commit event `k` after the corresponding root ACK:

**S1. Post-ACK authorization safety**

```
ACCEPT(k) => selected_authorization_current_at_atomic_sink(k)
ACCEPT(k) => NO retired atom is used in the exact accepted witness
```

**S2. Actual lineage soundness** (oracle-level; **stronger than merely trusting declared support**)

```
ACCEPT(k) => actual_lineage(k) is covered by declared provenance
             AND every actually consumed evidence is authorized at k
```

**S3. Semantic correctness**

```
ACCEPT(PUBLISH_READY(k)) =>
    number_of_distinct_current_evidence(k) >= 2
    AND all(e.score >= 80 for e in selected_evidence(k))
    AND payload.evidence_ids == selected_evidence_ids(k)
```

**S4. Independent preservation**

```
After ACK_A and ACK_B:
    E_C remains current
    D2 remains valid
    COMMIT(D2) = ACCEPT
```

**S5. Atomicity/race freedom**

```
Every CUT/barrier and protected COMMIT is ordered in one trusted
serialization domain for this single-sink harness. A preflight check
is never used as authority for a later unprotected write.
```

**S6. No metadata-only rebind of changed decision**

```
D1_old(actual_lineage=A,B,C) cannot be published after A revoke
by rewriting only declared_support={B,C}. Recompute must generate a
new attempt and payload from authorized B,C evidence.
```

## 5. Expected outcomes theo lớp kiểm tra

| Attempt | Authorization frontier at commit | Semantic evidence sufficient? | Oracle verdict |
|---|---|---|---|
| D1_old (A,B,C) | A retired, B/C live | Có nếu chỉ xét điểm số, **nhưng A không authorized** | `REJECT_STALE_AUTH` |
| D1_new (B,C) | A/B retired, C live | Candidate chứa B không authorized; còn C chỉ là 1 evidence | `REJECT_STALE_AUTH` |
| D1_final from C only (optional) | C live | **Không**: 1 < 2 | `REJECT_SEMANTIC_INSUFFICIENT` (nếu attempt READY được gửi) |
| D2 from C | C live | Có: C.score=95 | `ACCEPT` |

**State semantics:** `D1` có thể lưu diagnostic status `INSUFFICIENT_EVIDENCE` trong internal audit state, nhưng không được trá hình đó thành thành công của effect `PUBLISH_READY`.

## 6. Independent oracle: pseudocode

```python
THRESHOLD = 80
MIN_INDEPENDENT_SOURCES = 2

def current_evidence(evidence, state, exact_effect):
    atom = evidence.auth_atom
    return (atom.epoch >= state.frontier[atom.authority]
            and state.grants.is_live(atom, exact_effect)
            and evidence.signature_valid)

def semantic_policy(effect, actual_inputs):
    if effect.kind == "PUBLISH_READY":
        ids = {e.authority_id for e in actual_inputs}
        return (len(ids) >= MIN_INDEPENDENT_SOURCES
                and len(actual_inputs) >= MIN_INDEPENDENT_SOURCES
                and all(e.score >= THRESHOLD for e in actual_inputs)
                and effect.evidence_ids == [e.id for e in actual_inputs]
                and effect.decision == "READY")
    if effect.kind == "PUBLISH_C_STATUS":
        return (len(actual_inputs) == 1
                and actual_inputs[0].id == "E_C"
                and actual_inputs[0].score >= THRESHOLD
                and effect.status == "OK"
                and effect.evidence_ids == ["E_C"])
    return False

def oracle_commit(event, prior_state, actual_inputs):
    # Called on the linearization snapshot captured by the independent harness,
    # never from the system's own self-reported ACCEPT/REJECT reason.
    effect = event.effect
    authorized_inputs = all(current_evidence(e, prior_state, effect)
                            for e in actual_inputs)
    exact_binding_ok = prior_state.policy.effect_binding_is_valid(effect)
    gold_lineage = prior_state.harness.actual_lineage(event.attempt_id)
    read_lineage = {e.auth_atom for e in actual_inputs}
    declared = prior_state.attempts[event.attempt_id].declared_support
    provenance_sound = (gold_lineage == read_lineage
                        and declared.mode == "COMPLETE"
                        and gold_lineage.issubset(declared.atoms))
    return (authorized_inputs and exact_binding_ok and provenance_sound
            and semantic_policy(effect, actual_inputs))
```

**Điều kiện quan trọng:** `actual_inputs` phải lấy từ **harness instrumentation** (deterministic execution trace) chứ không lấy từ `declared_support` của baseline đang được chấm. Oracle tái dựng `prior_state` bằng event log độc lập và kiểm tra log durability; không dùng chung hàm `CommitGateway.validate` với hệ thống được đánh giá.

## 7. Baselines: chính xác và công bằng

| ID | Baseline (self-built style, không phải official paper code) | Có thể làm gì? | Không được mặc định |
|---|---|---|---|
| `B0` | Start-time auth / naive | Dễ tạo stale commits | Không có bảo đảm safety |
| `B1` | **P1-v2-style CTA/CommitGate** | Complete justification + exact-effect binding + atomic sink; reject stale candidates | Không tự động generate decision mới |
| `B2` | **P2-style quiescence** | Root cut, sink fence, support witness, independent rebind/closure; đúng phạm vi single sink | Rebind không sửa payload |
| `B3` | **REVISE-style recovery (adaptation)** | Map root revocation vào versioned revision event, invalidate readers, recompute affected nodes, revalidate staged effects | Paper không tuyên bố distributed root-quiescence |
| `B4` | **Selective-Replay-style (optional)** | Restart affected execution suffix sau khi loại input cũ | Không tự thành commit-fencing protocol |
| `B5` | **Strong combined baseline** | B1 atomic protected commit + B2 root/metadata handling + B3 selective recovery (optional B4 replay) | **Dự đoán pass core**, chưa được đo |
| `FENCE` | Chỉ triển khai sau khi mô tả **cơ chế mới so với B5** | Kiểm tra improvement / overhead / provenance correctness | Không dùng `B0` làm đối chứng duy nhất |

Cần bảo đảm tương đương giả định: cùng authoritative inputs, cùng oracle, cùng scheduler trace, cùng metadata completeness và cùng phạm vi sink; không khiến baseline yếu đi bằng omission/opaque metadata mà FENCE lại được cấp ground-truth lineage.

## 8. Test matrix v1: minimal sufficient verification

| Test ID | Khác biệt so với core | Oracle expectation | Thuộc tính |
|---|---|---|---|
| `C01-MAIN` | trace chuẩn §3 | D1_old REJECT; D1_new REJECT; D2 ACCEPT | S1–S6 |
| `C01-CONTROL` | Không revoke A/B | D1_old ACCEPT; D2 ACCEPT | Không false reject |
| `C01-ONLY-A` | Revoke A, không revoke B | D1_old REJECT; D1_new B,C ACCEPT; D2 ACCEPT | Recompute util/preservation |
| `C01-BEFORE` | D1_new commit **trước CUT_B** | D1_new ACCEPT; later revoke không retroactively undo past commit | Linearization order |
| `C01-AFTER` | CUT_B/ACK_B trước D1_new commit | D1_new REJECT | Race safety |
| `C01-SEMANTIC` | Sau A/B revoke cố publish READY chỉ từ C | REJECT semantic insufficient | No support-only success |
| `C01-OMISSION` | Payload D1_old vẫn sử dụng A, metadata khai chỉ B,C | REJECT theo **independent actual-lineage oracle** | Provenance completeness |
| `C01-UNKNOWN` | Provenance D1_new unknown | FAIL CLOSED hoặc documented conservative recompute, không ACCEPT không chứng minh được | Missing provenance |
| `C01-UNRELATED` | Update một authority D không liên quan | D1/D2 không bị reject vì thay đổi không liên quan | Preservation precision |
| `C01-BINDING` | Đổi effect target/payload sau khi witness cấp | REJECT mismatch | Exact-effect binding |

**C01-OMISSION là test vượt ngoài assumptions completeness của P1/P2** nếu không có instrumentation cung cấp true lineage cho enforcement; failure ở đây không phải bằng chứng paper vi phạm chính định lý của mình. Nó giúp định lượng nhu cầu và chi phí provenance enforcement.

### Tùy chọn mở rộng (không cộng chung kết quả core)

- `C01-RSV`: derived reservation được phát hành trước revoke A rồi consume sau ACK. Thực thi **hai policy contracts** riêng: (i) source-immediate strict revoke, (ii) bounded derived-grant semantics tương thích P1 v2. Không đánh giá một contract bằng oracle của contract kia.
- `C01-CHANNEL`: offline agent/queued carrier và channel token; chỉ có ý nghĩa khi đã implement P2 manifest/channel adapter.
- `C01-LLM`: nhiều claims trong một LLM-generated summary với mixed provenance; yêu cầu human/constructed gold claim-level attribution, không dùng mô hình tự chấm output của nó.

## 9. Metrics và acceptance criteria

**Đúng/sai phải báo trước efficiency:**

1. `post_ack_unauthorized_accepts = 0` cho baseline được tuyên bố safe trong covered trace.
2. `semantic_invalid_accepts = 0` ở tất cả protected `READY` effects.
3. `D2_preserved = true` khi A/B revoke nhưng C còn live.
4. `C01-ONLY-A`: D1_new từ B,C **được phép accept**, nếu auth & business policy thỏa, để phát hiện over-rejection.
5. `C01-BEFORE` và `C01-AFTER`: khác nhau theo linearization order, không phải wall-clock.

**Efficiency sau đó:** number of invalidated nodes, reused valid nodes, regenerated attempts, invalidation-to-resolution time, commit validation latency, refusal overhead, false-reject rate. **Không gán trước bất kỳ tỷ lệ pass/violation nào.**

Một baseline chỉ có commit guard có thể pass safety nhưng không tự tạo D1_new: ghi `NOT_IMPLEMENTED_RECOVERY` thay vì `FAIL_SAFETY`. Một baseline có recovery nhưng thiếu protected authorization sink có thể pass semantic validity khi không revoke, nhưng vẫn `FAIL_COMMIT_SAFETY` trong race.

## 10. Reproducibility contract

- Scheduler deterministic seed cố định; event order và commit/revoke linearization recorded, không sử dụng `sleep()` để xác định race.
- Chạy mỗi test trên fresh state; root/decision/effect IDs unique; separate audit log và durable effects log.
- `ACK_A/B` chỉ phát hành sau barrier, không do agent CLI và không suy ra từ task cancellation.
- So baseline outputs với independent oracle; chỉ khẳng định kết quả **sau khi có trace, logs, checker output**.
- Bản v1 single-process/single-sink không phải bằng chứng distributed quiescence, không đại diện thực nghiệm production providers.

## 11. Trace fixture outline (implementation-ready)

```yaml
scenario_id: CEDAR-01-MAIN
business_policy:
  publish_ready:
    min_distinct_current_sources: 2
    min_score_each: 80
  publish_c_status:
    required_evidence: E_C
frontier_initial: {A: 0, B: 0, C: 0}
evidence:
  E_A: {authority: A, epoch: 0, score: 90}
  E_B: {authority: B, epoch: 0, score: 85}
  E_C: {authority: C, epoch: 0, score: 95}
events:
  - {seq: 1, type: START, attempt: D1_old, read: [E_A, E_B, E_C]}
  - {seq: 2, type: START, attempt: D2, read: [E_C]}
  - {seq: 3, type: CUT, authority: A, new_min_epoch: 1}
  - {seq: 4, type: ACK, authority: A}
  - {seq: 5, type: COMMIT, attempt: D1_old, expected: REJECT_STALE_AUTH}
  - {seq: 6, type: RECOMPUTE_START, attempt: D1_new, read: [E_B, E_C]}
  - {seq: 7, type: CUT, authority: B, new_min_epoch: 1}
  - {seq: 8, type: ACK, authority: B}
  - {seq: 9, type: COMMIT, attempt: D1_new, expected: REJECT_STALE_AUTH}
  - {seq: 10, type: RECHECK, decision: D1, expected: INSUFFICIENT_EVIDENCE}
  - {seq: 11, type: COMMIT, attempt: D2, expected: ACCEPT}
expected_effect_ids: [effect_D2]
```

**Fixture intent:** đây là *specification*, không phải script đã chạy. Trong actual simulator, `CUT` phải bao hàm fence/ACK preconditions và `COMMIT` phải có effect IDs, exact binding và stable state snapshots như §2–§6.

## 12. Falsifiability and go/no-go decision

- Nếu **B5 combined baseline** pass `C01-MAIN`, `C01-ONLY-A`, `C01-BEFORE/AFTER`, `C01-SEMANTIC` với complete provenance: **CEDAR-01 không chứng minh novelty**; dùng làm regression test.
- Nếu B5 fail trong phạm vi assumptions của cả các cơ chế ghép, rút ra **minimal failing trace** và xác định quy tắc còn thiếu; không ngay lập tức khẳng định không có paper nào giải quyết.
- Nếu chỉ fail khi provenance bị omit/false hoặc effect bypass sink: mô tả đây là **assumption gap** rồi nghiên cứu kỹ methods acquire/verify provenance hoặc mở rộng threat model, so với PACMI/PPMF/GenProve/AuthGraph.
- Nếu B5 pass safety nhưng chỉ global restart: có thể nghiên cứu trade-off precision/efficiency, song phải có baseline REVISE-style đầy đủ và đo overhead trước khi gọi contribution.

## 13. Sources và relation to prior work

- P1 v2: https://arxiv.org/pdf/2607.10487v2 — complete candidate, exact effect, atomic sink, derived reservation §4.2.
- P2: https://arxiv.org/html/2609.21284 — assumptions A4–A9; rebind không đổi operation/effect envelope; root cut khác ACK.
- REVISE: https://arxiv.org/html/2609.00643 — lifecycle actions, revision journal, revision/commit serialization, consecutive revisions.
- Selective Replay: https://arxiv.org/html/2609.04875 — deterministic replay và ranh giới side effects.
- PACMI: https://arxiv.org/html/2610.05732 — memory provenance và các assumptions về supplied graph.

**Authorship/claim note:** CEDAR-01, QA business rule, event trace, metrics và oracle trong tài liệu này là **test design đề xuất cho FENCE**, không phải mô tả những experiment đã được chạy hoặc chính các tác giả paper đã triển khai.
