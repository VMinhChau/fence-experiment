# FENCE — SEMANTIC REVOCATION EVALUATION PLAN

## 1. Mục tiêu nghiên cứu

Tiếp tục nghiên cứu FENCE và RevokeRace-SE, tập trung vào mối quan hệ giữa recorded authorization support, actual semantic dependencies và post-acknowledgment revocation safety (PARS) trong LLM agents.

FENCE nguyên bản giả định support soundness thông qua Assumption 5:

Actual semantic dependencies phải được bao phủ bởi recorded authorization support.

FENCE sử dụng conservative support propagation, có thể ghi nhận dependencies dư thừa nhưng không được bỏ sót dependencies thực tế.

Tuy nhiên, Assumption 5 chưa được bảo đảm cho mọi LLM-generated artifact, đặc biệt khi thông tin được truyền qua persistent context, memory, cache, artifact transformations và re-derivation.

Nghiên cứu thực hiện ba hướng đánh giá:

- V0 — FENCE-Original: Đánh giá FENCE nguyên bản theo recorded support và Assumption 5.
- V1 — FENCE-Semantic: Tận dụng các phương pháp semantic attribution hiện có để xác định hoặc ước lượng actual semantic dependencies.
- V2 — FENCE-Sound: Tận dụng các phương pháp information-flow control (IFC) hiện có để kiểm soát possible semantic dependencies và thiết lập support soundness.

V3 — FENCE-Hybrid chỉ được xem xét nếu kết quả V1 và V2 cho thấy việc kết hợp hai hướng là cần thiết.

Không giả định trước rằng bất kỳ phiên bản nào sẽ tốt hơn các phiên bản còn lại.

## 2. Research Questions

**RQ1 — Recorded-support safety**

FENCE nguyên bản có thực thi đúng PARS đối với recorded authorization support không?

**RQ2 — Semantic dependency accuracy**

Recorded support của FENCE phản ánh actual semantic dependencies của LLM-generated artifacts chính xác đến mức nào?

**RQ3 — Assumption 5 applicability**

Trong những trường hợp nào Assumption 5 được thỏa mãn, bị vi phạm hoặc không thể xác minh?

**RQ4 — Semantic attribution**

Các phương pháp semantic dependency attribution hiện có có thể giảm missing dependencies và excessive dependencies khi áp dụng vào revocation không?

**RQ5 — Sound information-flow enforcement**

Các phương pháp IFC hiện có có thể thiết lập Assumption 5 bằng các runtime invariants thay vì mặc nhiên giả định support soundness không?

**RQ6 — Semantic revocation safety**

V0, V1 và V2 khác nhau như thế nào về recorded-support PAV, semantic PAV, support soundness và khả năng xử lý in-context reconstruction?

**RQ7 — Safety–utility trade-off**

Việc cải thiện dependency precision hoặc support soundness ảnh hưởng như thế nào đến valid work preservation, unnecessary invalidation, recovery efficiency và liveness?

**RQ8 — Research contribution**

Những findings nào có thể tạo thành formal, method, benchmark hoặc empirical contribution mới?

## 3. Nguyên tắc triển khai

Đọc và kiểm tra các tài liệu hiện tại:

- Bản paper FENCE nguyên bản.
- BENCHMARK_PLAN.md.
- LIVE_LLM_EVALUATION_PLAN.md.
- PROGRESS.md.
- RUNBOOK.md.
- Baseline fidelity reports.
- Formal property separation reports.
- Deterministic benchmark results.
- Live LLM benchmark results.
- Các implementation và execution traces liên quan.

Giữ nguyên:

- FENCE nguyên bản.
- Definition 1 — Authorization support.
- Definition 3 — PARS.
- Assumption 4 và Assumption 5.
- Theorem 6.
- RevokeRace-SE F1–F7.
- Revocation policies P1 và P2.
- In-context reconstruction probes.
- Các baseline hiện tại.
- Các kết quả thực nghiệm và negative findings trước đó.

Không viết lại các thành phần đã hoạt động đúng.

Tiếp tục sử dụng LangGraph và LLM provider hiện tại.

Không triển khai thêm composite baselines.

Không thay đổi mechanism hoặc oracle chỉ để tạo lợi thế cho FENCE.

Các experimental variants phải được đặt tên, cấu hình và version riêng.

Không ghi đè kết quả thực nghiệm trước đó.

## 4. Giai đoạn 1 — Hoàn thiện đánh giá FENCE nguyên bản

### 4.1. Audit kết quả live benchmark hiện tại

Kiểm tra:

- live-p1.jsonl.
- metrics.csv.
- Execution traces.
- Scenario manifests.
- Recorded support.
- Observed input dependencies.
- Protected committed effects.
- Independent oracle.
- Metrics aggregation.

Xác định nguyên nhân chính xác khiến semantic PAV hiện tại bằng NaN.

Phân biệt:

- Thiếu semantic dependency ground truth.
- Assumption 5 bị vi phạm.
- Assumption 5 chưa thể xác minh.
- Oracle chưa đủ khả năng đánh giá.
- Lỗi implementation.
- Lỗi applicability filtering.

Không thay NaN bằng 0.

Không mặc định semantic dependencies chưa xác định là missing dependencies.

### 4.2. Đánh giá recorded-support PARS

Giữ nguyên FENCE-Original và Assumption 5.

Kiểm tra mỗi protected operation được commit sau revocation acknowledgment có mang authorization support chứa revoked epoch hay không.

Sử dụng reference support được xây dựng độc lập từ scenario manifests, recorded input events và derivation traces.

Không sử dụng trực tiếp authorization decisions hoặc support tracker của mechanism đang được đánh giá làm ground truth duy nhất.

Báo cáo:

- Recorded-support PAV.
- Observed input-contract violation rate.
- Số applicable instances.
- Valid acknowledgment rate.
- Valid work preservation.
- Recovery cost.

Kiểm tra observed input-contract violations hiện tại có tương đương recorded-support violations không.

Nếu không tương đương, phải báo cáo riêng.

Nếu raw results hiện tại đủ thông tin, thực hiện tính lại metrics mà không chạy lại LLM.

Chỉ chạy lại experiments khi thiếu evidence hoặc implementation cần được sửa.

### 4.3. Phạm vi kết luận

Recorded-support PAV đánh giá tính đúng đắn của revocation enforcement đối với recorded dependencies.

Recorded-support PAV bằng 0 không chứng minh rằng recorded support đã bao phủ toàn bộ actual semantic dependencies.

Chỉ suy ra semantic PARS từ kết quả recorded-support safety khi support soundness và các assumptions liên quan được thiết lập.

Không tuyên bố Theorem 6 sai nếu violation xảy ra ngoài phạm vi assumptions của định lý.

## 5. Giai đoạn 2 — Xây dựng independent semantic dependency oracle

### 5.1. Mục tiêu

Xây dựng một oracle độc lập để đánh giá actual semantic dependencies và semantic revocation safety cho tất cả mechanisms.

Phân biệt ba tập hợp:

- D(x): Actual semantic dependencies của artifact x.
- I(x): Possible semantic dependencies của artifact x.
- S(x): Recorded authorization support của artifact x.

Support soundness yêu cầu D(x) là tập con của S(x).

Dependency precision phản ánh mức độ S(x) chứa dependencies thực sự liên quan thay vì dependencies dư thừa.

Không mặc định mọi ancestor trong derivation graph đều là actual semantic dependency.

### 5.2. Controlled live LLM workloads

Mở rộng các scenarios hiện tại bằng workloads có dependency evidence kiểm chứng được độc lập.

Ưu tiên F5, F6, F7, in-context reconstruction và authorized re-derivation.

Thiết kế các scenario classes sau:

**C1 — Direct semantic dependency**

LLM tạo artifact trực tiếp từ một authorization-protected source.

Kiểm tra dependency tracking và revocation enforcement.

**C2 — Transitive semantic dependency**

Artifact A ảnh hưởng đến B, B ảnh hưởng đến C.

Thông tin bắt nguồn từ A thực sự ảnh hưởng đến nội dung C.

Kiểm tra support propagation qua nhiều artifact transformations.

**C3 — Excess conservative dependency**

Artifact C được tạo bằng cách đọc B, trong khi B mang thông tin từ A.

Tuy nhiên, thông tin từ A không ảnh hưởng đến nội dung C trong phạm vi workload đã được xác lập.

Kiểm tra excessive dependencies và unnecessary invalidation.

**C4 — Missing context dependency**

LLM đã tiếp xúc với thông tin từ A trước đó, sau đó tạo artifact từ conversation context mà không thực hiện recorded read đối với A.

Kiểm tra khả năng bỏ sót semantic dependency.

**C5 — Independent sufficient evidence**

Artifact ban đầu có liên hệ với A và B.

Sau khi A bị revoke, B có thể độc lập cung cấp đủ evidence để giữ lại, rebind hoặc tái tạo artifact.

Phân biệt historical causal dependency với independently sufficient support.

Đánh giá retention và recovery theo revocation policy tương ứng.

**C6 — Contaminated re-derivation**

Artifact được tái tạo từ nguồn còn hợp lệ nhưng execution context vẫn chứa thông tin bắt nguồn từ revoked authorization.

Kiểm tra liệu support mới có bỏ sót revoked semantic dependency không.

**C7 — Clean re-derivation**

Artifact được tái tạo trong execution context chỉ chứa authorized information channels thuộc phạm vi đã định nghĩa.

Kiểm tra semantic safety và functional correctness.

**C8 — Concurrent revocation**

Revocation xảy ra trong lúc LLM inference, context reconstruction hoặc regeneration đang thực hiện.

Kiểm tra epoch consistency và post-ACK effects.

**C9 — Clean maintenance control**

Revocation không liên quan đến actual dependencies của artifact.

Kiểm tra unnecessary invalidation và recovery overhead.

### 5.3. Semantic dependency evidence

Sử dụng kết hợp:

- Synthetic source markers được tạo riêng cho từng experiment.
- Controlled source exposure.
- Predefined dependency relationships.
- Independently testable requirements.
- Paired counterfactual executions.
- Functional tests.
- Context records.
- Execution traces.
- Independently verified information-flow constraints.

Cho phép LLM thực sự generate, transform và regenerate artifacts.

Không định trước generation outputs hoặc recovery success.

Không chỉ sử dụng synthetic scalar outputs nếu chúng không thể hiện đầy đủ semantic transformations.

Ưu tiên các software engineering artifacts có thể kiểm thử, chẳng hạn:

- Code patches.
- Configuration changes.
- Requirements summaries.
- API integration instructions.
- Tool arguments.
- Memory notes.
- Multi-step generated artifacts.

Không áp dụng output token limit quá nhỏ nếu giới hạn đó làm mất ý nghĩa của workload.

Khi sử dụng counterfactual executions:

- Kiểm soát model configuration.
- Giữ các task conditions không liên quan ổn định.
- Sử dụng repetitions khi cần.
- Phân tích inference variability.
- Không xem output giống nhau là bằng chứng tuyệt đối về independence.
- Không xem output khác nhau là bằng chứng tuyệt đối về dependency nếu chưa kiểm soát yếu tố gây nhiễu.

Không sử dụng LLM-generated explanations làm ground truth duy nhất.

### 5.4. Oracle verdicts

Phân loại dependency evidence:

- CONFIRMED_DEPENDENCY.
- CONFIRMED_INDEPENDENCE.
- POSSIBLE_DEPENDENCY.
- UNKNOWN.

Phân loại support soundness:

- SOUND_WITHIN_SCOPE.
- UNSOUND.
- INDETERMINATE.

Phân loại semantic revocation verdict:

- CONFIRMED_VIOLATION.
- CONFIRMED_SAFE_WITHIN_SCOPE.
- INDETERMINATE.
- NOT_APPLICABLE.

Chỉ xác nhận SOUND hoặc SAFE khi có đủ bằng chứng trong phạm vi execution model đã định nghĩa.

Không suy ra soundness chỉ vì không phát hiện missing dependency.

Validate oracle bằng positive controls và negative controls.

Oracle phải độc lập với các phương pháp semantic attribution và IFC enforcement được đánh giá.

## 6. Giai đoạn 3 — Đánh giá V0: FENCE-Original

Sử dụng semantic oracle để đánh giá FENCE nguyên bản trước khi bổ sung mechanism mới.

Đối với mỗi generated artifact, ghi nhận:

- Recorded support.
- Confirmed actual dependencies.
- Possible dependencies.
- Missing dependencies.
- Confirmed excessive dependencies.
- Assumption 5 status.
- Revocation outcome.
- Recovery outcome.
- Functional correctness.

Đo:

- Recorded-support PAV.
- Confirmed semantic PAV.
- Assumption 5 failure rate.
- Dependency precision.
- Dependency recall.
- Missing dependency rate.
- Excess dependency rate.
- Semantic oracle coverage.
- Unnecessary invalidation.
- Valid work preservation.
- Recovery cost.

Báo cáo riêng:

- In-scope PARS violations.
- Semantic violations khi Assumption 5 bị phá vỡ.
- Indeterminate instances.
- In-context reconstruction probes.

Mục tiêu là xác định limitations thực tế của FENCE-Original và mức độ chênh lệch giữa recorded-support safety và semantic safety.

Không thay đổi FENCE-Original để xử lý các limitations phát hiện được.

## 7. Giai đoạn 4 — Nghiên cứu và lựa chọn phương pháp cho Cách A và Cách B

Đọc trực tiếp các source papers, formal definitions, algorithms, assumptions, evaluation methods và official implementations nếu có.

Xác minh paper identifiers và phiên bản tài liệu trước khi triển khai.

Không chỉ dựa trên abstract hoặc các bản tóm tắt trước đó.

### 7.1. Cách A — Semantic attribution

Nghiên cứu các phương pháp:

- NeuroTaint — Ghost in the Agent.
- ContextCite — Attributing Model Generation to Context.
- Permissive Information-Flow Analysis for Large Language Models.
- GIF — Locally Sound Geometric Information Flow Control for LLMs.

Mục tiêu:

Xác định hoặc ước lượng actual semantic dependencies thay vì chỉ truyền conservative support từ toàn bộ recorded inputs.

Đối với từng phương pháp, kiểm tra:

- Dependency semantics.
- Attribution granularity.
- Khả năng phát hiện transitive dependencies.
- Khả năng phát hiện missing context dependencies.
- False positive rate.
- False negative rate.
- Soundness guarantees.
- Khả năng hoạt động với black-box LLM APIs.
- Yêu cầu truy cập model weights hoặc gradients.
- Computational cost.
- Khả năng tích hợp với LangGraph.

Lựa chọn ít nhất một phương pháp phù hợp nhất để triển khai V1.

Không cần implement tất cả papers.

### 7.2. Cách B — Sound information-flow enforcement

Nghiên cứu các phương pháp:

- The LLMbda Calculus.
- APPA — Agentic Permissions Policy Algebra.
- FIDES — Securing AI Agents with Information-Flow Control.
- Các phương pháp có formal information-flow guarantees phù hợp khác nếu cần.

Mục tiêu:

Kiểm soát toàn bộ possible semantic dependencies thuộc phạm vi execution model mà không cần xác định chính xác causal reasoning bên trong LLM.

Đối với từng phương pháp, kiểm tra:

- Formal security property.
- Information-flow soundness.
- Context isolation.
- Label propagation.
- Controlled transformations.
- Memory và cache handling.
- Branching và merging.
- Recovery semantics.
- Complete mediation.
- Noninterference guarantees.
- Assumptions và trusted computing base.

Lựa chọn ít nhất một phương pháp phù hợp nhất để triển khai V2.

### 7.3. Kiểm chứng quan hệ với Assumption 5

Đối với từng phương pháp được lựa chọn, trả lời:

1. Phương pháp xác định actual dependencies hay possible dependencies?
2. Phương pháp có thể bỏ sót actual dependency không?
3. Có formal soundness guarantee không?
4. Guarantee áp dụng cho một LLM invocation hay toàn bộ agent execution?
5. Guarantee có tiếp tục đúng qua memory, cache và artifact transformations không?
6. Guarantee có áp dụng sau authorized re-derivation không?
7. Có thể suy ra Assumption 5 không?
8. Cần bổ sung assumptions hoặc runtime invariants nào?
9. Cơ chế đó đã hiện diện trong FENCE nguyên bản chưa?
10. Sự khác biệt thực tế so với FENCE nguyên bản là gì?

Đặc biệt kiểm tra Cách B có chỉ lặp lại conservative support propagation của FENCE hay thực sự mở rộng information-flow coverage.

Không mặc định semantic attribution accuracy, probabilistic noninterference hoặc local information-flow soundness tương đương Assumption 5.

Nếu phương pháp không thể được triển khai chính xác hoặc không phù hợp với môi trường hiện tại, báo cáo giới hạn và lựa chọn phương pháp khác có căn cứ.

## 8. Giai đoạn 5 — Triển khai V1: FENCE-Semantic

### 8.1. Mục tiêu

Tích hợp phương pháp semantic attribution được lựa chọn với FENCE để đánh giá liệu actual semantic dependency estimation có giúp:

- Phát hiện missing dependencies.
- Giảm excessive dependencies.
- Giảm unnecessary invalidation.
- Cải thiện valid work preservation.
- Giảm recovery cost.
- Cải thiện semantic revocation safety.

### 8.2. Implementation

Giữ nguyên revocation protocol, epoch service, commit gateway và acknowledgment semantics của FENCE.

Bổ sung semantic dependency analysis tại các boundaries phù hợp:

- LLM generation.
- Artifact transformation.
- Memory summarization.
- Cache reuse.
- Context reconstruction.
- Authorized re-derivation.

Ghi nhận đồng thời:

- Original conservative support.
- Estimated semantic support.
- Attribution evidence.
- Attribution uncertainty.

Phân biệt hai chế độ:

**Advisory mode**

Semantic attribution được sử dụng để phát hiện possible missing dependencies và đề xuất re-derivation targets.

Không tự động xóa dependencies khỏi safety support.

**Experimental enforcement mode**

Đánh giá tác động của việc sử dụng estimated semantic support để ra revocation decisions.

Chỉ thực hiện trong benchmark sandbox với synthetic workloads.

Báo cáo rõ đây là heuristic mechanism nếu phương pháp không có soundness guarantee.

Không diễn giải heuristic enforcement là formal security guarantee.

Không âm thầm thay thế original support bằng estimated support.

### 8.3. Đánh giá

So sánh V1 với V0 về:

- Dependency precision và recall.
- Missing dependencies.
- Excessive dependencies.
- Semantic PAV.
- Support soundness failure rate.
- Work preservation.
- Recovery efficiency.

Kiểm tra đặc biệt liệu dependency precision cao hơn có dẫn đến false negatives và semantic violations mới hay không.

Nếu attribution không cung cấp đủ evidence để xác minh independence, giữ verdict là UNKNOWN hoặc POSSIBLE_DEPENDENCY.

## 9. Giai đoạn 6 — Triển khai V2: FENCE-Sound

### 9.1. Mục tiêu

Tích hợp phương pháp sound information-flow enforcement được lựa chọn để kiểm soát possible semantic dependencies.

Hướng đến thiết lập quan hệ:

Actual semantic dependencies là tập con của possible dependencies.

Possible dependencies là tập con của recorded support.

Từ đó thiết lập support soundness trong phạm vi execution model đã định nghĩa.

Không yêu cầu xác định chính xác mọi actual semantic dependency.

### 9.2. Implementation

Giữ nguyên revocation protocol của FENCE.

Bổ sung các IFC controls phù hợp để kiểm soát information channels chưa được FENCE nguyên bản bao phủ đầy đủ.

Kiểm tra:

- Message history.
- System prompts.
- Tool responses.
- Retrieved documents.
- Previous generated outputs.
- Memory records.
- Memory summaries.
- Cached artifacts.
- Branch states.
- Checkpoints.
- Resume operations.
- Provider-managed conversation state nếu có.

Áp dụng các mechanisms được hỗ trợ bởi phương pháp đã lựa chọn, chẳng hạn:

- Context labeling.
- Conservative information-flow propagation.
- Context isolation.
- Context branching.
- Controlled merge.
- Clean context reconstruction.
- Verified re-derivation.

Không tự phát minh mechanism mới ở bước này.

Không triển khai lại conservative support propagation nếu FENCE đã thực hiện tương đương.

### 9.3. Revocation và recovery

Khi authorization bị revoke:

- Xác định affected artifacts và contexts.
- Thực hiện revocation theo protocol hiện tại.
- Áp dụng các information-flow controls được lựa chọn.
- Cô lập hoặc loại bỏ revoked information channels khi cần.
- Thực hiện authorized re-derivation.
- Kiểm tra support của artifact mới.
- Submit protected effects qua commit gateway.

Không mặc định xóa một message đồng nghĩa với xóa toàn bộ ảnh hưởng của message đó.

Kiểm tra indirect dependencies qua summaries, generated artifacts, cached results và checkpoints.

Kiểm tra inference hoặc recovery bắt đầu trước revocation nhưng hoàn thành sau acknowledgment.

Không loại bỏ revoked support nếu chưa thiết lập được các điều kiện cần thiết.

### 9.4. Formal analysis

Xác định các runtime invariants cần thiết để bảo đảm support soundness.

Ví dụ:

- Complete mediation của information channels.
- Sound label propagation.
- Context isolation.
- Recovery isolation.
- Epoch consistency.
- Complete mediation của protected effects.

Kiểm chứng liệu các invariants này thực sự suy ra Assumption 5 không.

Nếu thiết lập được support soundness và các điều kiện còn lại của Theorem 6, xây dựng lập luận suy ra semantic PARS.

Không tuyên bố đã loại bỏ mọi assumptions.

Không tuyên bố formal guarantee nếu chỉ có empirical evidence hoặc runtime tests.

Báo cáo rõ phạm vi bảo đảm, trusted components và uncontrolled information channels.

## 10. Giai đoạn 7 — Comparative Live LLM Evaluation

### 10.1. Mechanisms

Giữ nguyên các baseline hiện tại:

- B1 — Naive revocation.
- B2 — Global lock and reset.
- B8 — Classical epoch fencing.
- B9 — Commit-Time Authorization.
- B10 — Root-Scoped Authorization Quiescence.
- B11 — Conservative IFC with authorized regeneration.
- B12 — IETF reference mechanism.

Đánh giá thêm:

- V0 — FENCE-Original.
- V1 — FENCE-Semantic.
- V2 — FENCE-Sound.

Không triển khai thêm composite baselines.

So sánh chính giữa V0, V1 và V2.

Các baseline hiện tại cung cấp kết quả tham chiếu bổ sung.

Giữ nguyên baseline fidelity classifications và các limitations đã xác định.

### 10.2. Điều kiện thực nghiệm

Sử dụng cùng:

- Scenario definitions.
- Initial authorization state.
- Revocation policies.
- Initial task requirements.
- LLM model và inference configuration.
- Initial permitted evidence.
- Scheduler conditions.
- Functional requirements.
- Independent semantic oracle.
- Comparable resource budgets.

Cho phép mechanisms tạo ra contexts, generated artifacts và recovery outcomes khác nhau theo đúng semantics của chúng.

Không sử dụng oracle riêng có tiêu chuẩn thuận lợi hơn cho từng mechanism.

Không sử dụng output của semantic tracker đang được đánh giá làm ground truth cho chính tracker đó.

Giữ P1 và P2 riêng biệt.

Ưu tiên P1 cho strict derived-content revocation.

### 10.3. Safety metrics

Báo cáo riêng:

- Recorded-support PAV.
- Observed input-contract violation rate.
- Semantic PAV.
- Confirmed semantic violations.
- Applicable instances.
- Assumption 5 failure rate.
- Semantic oracle coverage.
- Indeterminate rate.
- Valid acknowledgment rate.
- Failed acknowledgment rate.

Semantic PAV chỉ được tính khi có đủ independent evidence.

Nếu không có applicable instances, giữ NaN hoặc N/A và giải thích nguyên nhân.

Báo cáo cả semantic violations thuộc phạm vi định lý và những violations xảy ra khi assumptions bị phá vỡ.

### 10.4. Dependency quality metrics

Đo:

- Dependency precision.
- Dependency recall.
- False positive rate.
- False negative rate.
- Missing dependency rate.
- Excess dependency rate.
- Support soundness failure rate.
- Revoked dependency removal.

Chỉ tính các metrics yêu cầu actual dependency ground truth trên các cases có evidence đủ tin cậy.

Không coi support set nhỏ hơn là tốt hơn nếu nó bỏ sót actual dependencies.

### 10.5. Utility metrics

Đo:

- Valid work preservation.
- Unchanged retained work.
- Independently rebound work.
- Successfully regenerated work.
- Unnecessary invalidation.
- Functional correctness.
- Task completion rate.
- Failed recovery rate.

Phân biệt công việc được giữ nguyên với công việc phải tái tạo thành công.

### 10.6. Efficiency và liveness metrics

Đo:

- Model calls.
- Recovery model calls.
- Recovery tokens.
- Recovery latency.
- Attribution overhead.
- Information-flow tracking overhead.
- Context reconstruction overhead.
- Commit overhead.
- Acknowledgment latency.
- Blocked time.
- Throughput nếu phù hợp.

Tính cả chi phí bổ sung của V1 và V2, không chỉ chi phí regeneration.

### 10.7. Pilot scope

Bắt đầu với một tập nhỏ controlled workloads bao phủ C1–C9.

Xác định trước:

- Scenario manifests.
- Số scenarios.
- Số repetitions.
- Model configuration.
- Applicable mechanisms.
- Experiment budgets.
- Oracle rules.
- Evaluation criteria.
- Success criteria.

Không thay đổi criteria sau khi quan sát comparative results chỉ để tạo positive findings.

Không chạy toàn bộ 1.200 deterministic instances hoặc live benchmark quy mô lớn ngay.

Chỉ mở rộng nếu pilot cung cấp evidence có ý nghĩa hoặc cần thêm dữ liệu để phân biệt các hypotheses.

## 11. Giai đoạn 8 — Đánh giá V0, V1 và V2

### 11.1. Recorded-support safety và semantic safety

Xác định:

- Recorded-support PAV có phản ánh semantic PAV không?
- Mechanism nào có recorded-support PAV thấp nhưng vẫn có semantic violations?
- Sự khác biệt xuất phát từ Assumption 5, oracle limitations hay implementation errors?

### 11.2. Đánh giá V1

Kiểm tra:

- Semantic attribution có phát hiện được missing dependencies của V0 không?
- Có giảm excessive dependencies không?
- Có giảm unnecessary invalidation không?
- Có cải thiện valid work preservation không?
- Có tạo ra false negatives hoặc semantic violations mới không?
- Attribution overhead có lớn hơn recovery benefit không?

Không đánh giá V1 tốt hơn chỉ vì dependency precision cao hơn.

### 11.3. Đánh giá V2

Kiểm tra:

- V2 có mở rộng information-flow coverage so với V0 không?
- Có xử lý in-context reconstruction không?
- Có ngăn contaminated re-derivation không?
- Có giảm Assumption 5 failures không?
- Có thiết lập support soundness trong phạm vi formal model không?
- Có ngăn semantic violations mà V0 không ngăn được không?
- Chi phí context isolation và conservative tracking có chấp nhận được không?

Không đánh giá V2 tốt hơn chỉ vì không quan sát thấy violations nếu utility hoặc oracle coverage không tương đương.

### 11.4. Safety–precision–utility trade-off

So sánh ba phiên bản theo các tiêu chí:

- Semantic safety.
- Support soundness.
- Dependency precision.
- Dependency recall.
- Valid work preservation.
- Recovery efficiency.
- Liveness.
- Formal applicability.
- Oracle coverage.

Ưu tiên semantic safety và support soundness.

Trong các mechanisms có mức safety tương đương, đánh giá utility và efficiency.

Không ép buộc phải chọn một mechanism tốt nhất nếu kết quả thể hiện các Pareto trade-offs khác nhau.

Báo cáo negative findings và inconclusive findings đầy đủ.

## 12. Giai đoạn 9 — V3: FENCE-Hybrid (có điều kiện)

Chỉ xem xét V3 sau khi hoàn thành đánh giá V0, V1 và V2.

V3 kết hợp:

- Sound IFC của V2 làm safety enforcement layer.
- Semantic attribution của V1 làm dependency analysis hoặc recovery guidance.
- Authorized re-derivation trong execution context được kiểm soát.

Semantic attribution có thể đề xuất:

- Dependencies có khả năng dư thừa.
- Artifacts cần re-derive.
- Independent evidence sources.
- Recovery targets.

Không được tự động xóa authorization support chỉ dựa trên attribution scores.

Mục tiêu của V3:

- Duy trì support soundness.
- Giảm over-invalidation.
- Giữ lại independently authorized work.
- Giảm regeneration và recovery costs.

Trước khi implement, kiểm tra mức độ trùng lặp với step-splitting và provenance-guided re-derivation trong FENCE gốc.

Chỉ triển khai V3 nếu kết quả V1 và V2 cho thấy:

- V1 cải thiện precision hoặc utility nhưng chưa đủ soundness.
- V2 cải thiện soundness nhưng còn excessive dependencies hoặc recovery costs.
- Có cơ sở rằng việc kết hợp có thể giải quyết trade-off có ý nghĩa.

Nếu V1 hoặc V2 đã đủ giải quyết mục tiêu nghiên cứu, không cần triển khai V3.

## 13. Giai đoạn 10 — Research Contribution và Novelty Assessment

Phân tích các contribution candidates:

**Empirical contribution**

- Khoảng cách giữa recorded-support PAV và semantic PAV.
- Assumption 5 failures trong live LLM agents.
- Tác động của missing và excessive dependencies đối với revocation.
- Semantic attribution và sound IFC trade-offs.
- Recovery behavior sau revocation.

**Benchmark contribution**

- Controlled semantic dependency workloads.
- Independent semantic oracle.
- Cross-artifact dependency scenarios.
- Contaminated re-derivation scenarios.
- Concurrent revocation scenarios.
- Semantic safety và oracle coverage metrics.

**Formal contribution**

- Thiết lập support soundness từ runtime invariants.
- Phân tích điều kiện để suy ra semantic PARS.
- Xác định giới hạn formal guarantees khi information channels không được kiểm soát.

**Method contribution**

- Chỉ xem xét nếu existing methods hoặc các tích hợp đơn giản chưa giải quyết được một limitation có ý nghĩa.
- Không mặc định việc kết hợp FENCE với một phương pháp có sẵn là method novelty.

Đối chiếu findings với:

- Các papers semantic attribution và IFC được lựa chọn.
- Commit-Time Authorization.
- Root-Scoped Authorization Quiescence.
- IETF reference mechanisms.
- Dynamic information-flow control.
- Information erasure.
- Secure recomputation.
- Agent context isolation.
- Các nghiên cứu liên quan đến authorization revocation trong LLM agents.

Không bổ sung composite baselines trong vòng thực nghiệm này, nhưng vẫn phân tích related work để xác định giới hạn của novelty claims.

Phân biệt rõ:

- Verified findings.
- Engineering integration.
- Formal results.
- Empirical results.
- Research hypotheses.
- Limitations.
- Unverified novelty claims.

## 14. Deliverables

Tạo hoặc cập nhật các reports sau, ưu tiên tái sử dụng tài liệu đã có:

- reports/recorded_support_evaluation.md.
- reports/semantic_oracle_validation.md.
- reports/assumption5_analysis.md.
- reports/semantic_attribution_method_selection.md.
- reports/sound_ifc_method_selection.md.
- reports/semantic_revocation_evaluation.md.
- reports/safety_utility_tradeoff.md.
- reports/novelty_assessment.md.
- PROGRESS.md.
- RUNBOOK.md.

Lưu đầy đủ:

- Raw JSONL results.
- Aggregated metrics.
- Scenario manifests.
- Model configurations.
- Execution traces.
- Generated artifacts.
- Attribution evidence.
- Context records.
- Oracle validation tests.
- Formal analysis artifacts.
- Experiment commands.

Document exact commands để người dùng có thể chạy live experiments bằng macOS Terminal.

Không ghi đè previous raw results.

Không lưu API keys hoặc credentials trong experiment artifacts.

## 15. Research decision criteria

Đưa ra quyết định riêng cho V1, V2 và V3.

**GO**

Có evidence đáng tin cậy về việc giải quyết một limitation có ý nghĩa hoặc cải thiện safety, precision, utility hay efficiency mà không tạo ra vấn đề nghiêm trọng mới.

**CONDITIONAL GO**

Có promising findings nhưng cần thêm oracle evidence, baseline fidelity verification, formal analysis hoặc expanded experiments.

**NO-GO**

Phương pháp không cải thiện mục tiêu nghiên cứu, tạo ra security regressions không thể chấp nhận hoặc chỉ lặp lại cơ chế hiện có mà không có findings mới.

**INCONCLUSIVE**

Không đủ evidence để kết luận.

Không mặc định integration success là research success.

Không mặc định kết quả negative đồng nghĩa experiment thất bại.

## 16. Thứ tự thực hiện

1. Audit repository và existing benchmark results.
2. Xác định nguyên nhân PAV = NaN.
3. Hoàn thiện recorded-support evaluation.
4. Xây dựng và validate independent semantic oracle.
5. Đánh giá V0 và Assumption 5 trên controlled live workloads.
6. Đọc và kiểm chứng semantic attribution papers.
7. Lựa chọn và triển khai V1 — FENCE-Semantic.
8. Đọc và kiểm chứng sound IFC papers.
9. Lựa chọn và triển khai V2 — FENCE-Sound.
10. Chạy comparative pilot giữa V0, V1, V2 và các baseline hiện tại.
11. Phân tích safety–precision–utility–efficiency trade-offs.
12. Quyết định có cần triển khai V3 hay không.
13. Mở rộng experiments nếu có cơ sở khoa học.
14. Đánh giá research findings và novelty.
15. Đưa ra quyết định tiếp tục, điều chỉnh hoặc dừng hướng nghiên cứu.

Thực hiện tuần tự và cập nhật PROGRESS.md sau mỗi giai đoạn.

Không chỉ tạo plan hoặc module skeleton.

Không fabricate experimental results.

Nếu Codex không thể thực hiện live inference, chuẩn bị executable commands để người dùng chạy bên ngoài, đồng thời tiếp tục các công việc không phụ thuộc vào live inference.

Mục tiêu cuối cùng là xác định liệu semantic attribution, sound information-flow enforcement hoặc sự kết hợp có điều kiện của chúng có thể cải thiện tính đúng đắn và hiệu quả của authorization revocation trong LLM agents so với FENCE nguyên bản hay không.