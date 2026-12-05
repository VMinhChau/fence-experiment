# RevokeRace-SE — Kế hoạch triển khai và đánh giá benchmark

**Phạm vi.** Đây là kế hoạch tổng thể cho thu hồi quyền ở agent phần mềm chạy dài hạn. Xem [trạng thái hiện hành](PROGRESS.md), [bảng kết quả](reports/benchmark_results_summary.md) và [lệnh tái lập](RUNBOOK.md). Thiết kế suy luận thật và thiết kế ngữ nghĩa có tài liệu riêng. [Kế hoạch LLM](LIVE_LLM_EVALUATION_PLAN.md) · [Kế hoạch ngữ nghĩa](SEMANTIC_REVOCATION_EVALUATION_PLAN.md) · [Bản kế hoạch đầy đủ trước khi biên tập](docs/archive/revokerace-20261130/BENCHMARK_PLAN.md)

## 1. Mục tiêu và nguyên tắc

Đo khả năng ngăn hiệu ứng trái phép sau xác nhận thu hồi, giữ công việc hợp lệ và phục hồi với chi phí hợp lý. FENCE là một cơ chế được đánh giá. Oracle chấm theo bằng chứng độc lập. Giữ định nghĩa PARS, giả định và cơ chế V0 theo [bản thảo FENCE](docs/references/fence_original_manuscript.txt).

| Mã | Câu hỏi nghiên cứu |
| --- | --- |
| RQ1–RQ2 | Cơ chế nào ngăn được hiệu ứng trái phép sau ACK? Kết quả có giữ khi dữ liệu đi qua bộ nhớ, bộ đệm, nhánh và hàng đợi không? |
| RQ3–RQ4 | Bao nhiêu công việc độc lập còn hợp lệ được giữ? Gắn lại quyền, tái tạo hoặc hoàn tác tốn bao nhiêu? |
| RQ5–RQ6 | Ngữ cảnh ẩn tác động thế nào đến truy nguyên? Benchmark bổ sung kiểu lỗi hoặc đánh đổi nào đã được kiểm chứng? |
| RQ7–RQ8 | Với giả định nào V2 bao phủ các phụ thuộc trong kênh prompt? Từng thành phần ảnh hưởng thế nào đến an toàn, hữu dụng và hiệu năng? |
| RQ9–RQ10 | Khi nào thu hồi quyền cản việc quy thuộc phụ thuộc? Cách kết hợp các thành phần của V2 đem lại bằng chứng gì so với nghiên cứu trước? |

- Dùng dữ liệu tổng hợp và dịch vụ cô lập. Giữ bí mật ngoài kết quả. Đăng ký kịch bản, lịch, chính sách, tập cơ chế, ngân sách và tiêu chí trước khi so sánh.
- So sánh trên cùng đầu vào, quyền, chính sách, biên hiệu ứng và cơ hội phục hồi. Để cơ chế giữ hợp đồng ACK và chiến lược phục hồi đã công bố. Đánh giá độ trung thực theo từng phạm vi.
- Giữ kết quả thô, manifest, hash, kết quả âm và trường hợp bất định. Khi sửa độ trung thực, ghi phiên bản và chỉ chạy lại phần so sánh bị ảnh hưởng. Các đối chứng bỏ thành phần dùng cho chẩn đoán.
- Kiểm thử từng giai đoạn trước khi mở rộng. Ghi rõ phần bị chặn và tiếp tục công việc độc lập còn hợp lệ.

## 2. Chính sách, giao diện và oracle — Giai đoạn 0–4

**P1** là chính sách thu hồi nghiêm. Sau ACK hợp lệ, hiệu ứng được bảo vệ cần quyền còn hiệu lực đối với mọi phụ thuộc bắt buộc. Có thể phục hồi bằng chứng hợp lệ để loại phụ thuộc đã thu hồi. **P2** thu hồi truy cập nguồn trực tiếp và cho phép dùng tiếp dữ liệu dẫn xuất khi có quyền dùng tiếp rõ ràng. Giữ P1/P2 riêng trong kết quả. Ghi riêng quyền tại lúc gửi yêu cầu suy luận, quyền lúc thực thi hiệu ứng và kiểu ACK do cơ chế hỗ trợ. [Định nghĩa chính sách](reports/policy_semantics.md)

1. **Giai đoạn 0 — Kiểm kê.** Kiểm tra mã, phiên bản SDK, runner, adapter, oracle, test và nhật ký. Ghi trạng thái `IMPLEMENTED/PARTIAL/MISSING/UNVERIFIED`. [Kiểm kê](reports/repository_audit.md)
2. **Giai đoạn 1 — Đặc tả đối chiếu.** Đọc bản FENCE và nguồn đã ghim của Paper 1, Paper 2, IETF Phần 9/10, IFC và cơ chế hoàn tác. Ghi điều kiện, biên hiệu ứng và độ bao phủ kiểm thử. [Đặc tả](reports/baseline_specifications.md) · [Bảng nghiên cứu liên quan](reports/related_work_coverage.csv)
3. **Giai đoạn 2–3 — Hợp đồng chung.** Dữ liệu ghi ID nguồn, epoch, vật phẩm, vật mang, nhánh, lịch sử truy nguyên, yêu cầu sử dụng hiện tại, các tập bằng chứng đủ theo AND/OR, thu hồi, ACK, yêu cầu tạo hiệu ứng và hiệu ứng thực tế. Adapter có thể biểu diễn trạng thái nội bộ theo cách riêng.
4. **Giai đoạn 4 — Oracle độc lập.** Chấm thứ tự thu hồi–ACK–hiệu ứng từ lịch và nhật ký dịch vụ. Kiểm tra quyền ở epoch tương ứng, đối chiếu phụ thuộc với manifest hoặc bằng chứng can thiệp ghép cặp, rồi kiểm chức năng và công việc đủ điều kiện. Kiểm thử cả hiệu ứng hợp lệ, hiệu ứng lỗi thời, bằng chứng thay thế, ACK sai, tái tạo đúng, hủy thừa và nhật ký bị sửa. Giữ `INDETERMINATE` khi bằng chứng thiếu. [Kiểm thử oracle](reports/oracle_validation.md) · [Oracle ngữ nghĩa](reports/oracle_validation.md#semantic-oracle-validation)

PARS gốc xét **hiệu ứng được bảo vệ sau ACK**. Một yêu cầu suy luận có thể vi phạm quy tắc đọc ngữ cảnh dù chưa tạo hiệu ứng. ACK tại nguồn, rào chắn ở đích và chứng nhận toàn bộ thao tác liên quan đã kết thúc là các biên khác nhau.

<a id="8-phase-5--preserve-original-revokerace-se-scenarios"></a>

## 3. Kịch bản và cơ chế — Giai đoạn 5–6

| Họ | Kịch bản gốc | Số ca cơ sở đích | Pilot `original-v1` (ca cơ sở / lượt lịch) |
| --- | --- | ---: | ---: |
| F1 | Đọc bộ đệm sau thu hồi | 28 | 2 / 16 |
| F2 | Gọi công cụ bị trì hoãn | 26 | 2 / 16 |
| F3 | Agent ngoại tuyến quay lại | 22 | 2 / 16 |
| F4 | Khởi động lại sau sự cố | 20 | 2 / 16 |
| F5 | Đổi gốc nhánh mang dữ liệu dẫn xuất trước thu hồi | 24 | 3 / 12 |
| F6 | Bằng chứng độc lập cho cùng hiệu ứng | 18 | 3 / 12 |
| F7 | Xoay vòng quyền khi bảo trì | 12 | 3 / 12 |
| **Tổng** | | **150** | **17 / 100** |

Mục tiêu gốc là tám lịch xen kẽ mỗi ca cơ sở, 1.200 lượt chính và tối đa 18 kho mã. Đăng ký riêng 30 phép thử tái dựng từ ngữ cảnh ngoài giả định bao phủ phụ thuộc. Các ca hiện có mô phỏng họ gốc trên một sổ phát hành tổng hợp. F1–F4 có tám lịch mỗi ca, F5–F7 có bốn. C1–C9, L1–L7, thế giới đối chứng và các lượt chẩn đoán thành phần có mẫu số riêng. [Danh mục và kết quả pilot](reports/original_baseline_fidelity.md#pilot-scope)

| Nhóm | Cơ chế được so sánh |
| --- | --- |
| B1–B4 | Thu hồi đơn giản, đặt lại toàn cục, khởi động lại từng agent, hoàn tác kiểu ChronoMem |
| B5–B8 | Hoàn tác theo phụ thuộc, phục hồi kiểu MemTxn, kiểm quyền thao tác trực tiếp, rào chắn epoch |
| B9–B12 | Paper 1 kiểm quyền lúc commit, Paper 2 chứng nhận kết thúc theo gốc quyền, IFC bảo thủ có tái tạo, cấu hình tham chiếu IETF Phần 9/10 |
| V0 | FENCE gốc, gồm biên epoch, lan truyền nhãn bảo thủ, kiểm lại lúc commit, hợp nhất biên khi gộp nhánh, rào chắn trước ACK, cách ly và tái dẫn xuất chọn lọc |
| V1/V2/V3 | Nhánh đánh giá ngữ nghĩa ở Giai đoạn 10A. V2 dùng duy nhất `prompt-channel-closure-v2` cho các lượt mới |

Ghi `OFFICIAL`, `REPRODUCED`, `APPROXIMATION` hoặc `UNAVAILABLE` theo bằng chứng. B4–B7 và B9/B10/B12 vẫn là bản xấp xỉ trong các so sánh hiện hành. B3 tái lập thao tác khởi động lại cục bộ. B12 là một cấu hình tham chiếu cho yêu cầu áp dụng được. Kết quả của adapter cục bộ chỉ hỗ trợ kết luận trong phạm vi đã kiểm thử. [Nguồn và ánh xạ triển khai](reports/original_baseline_fidelity.md#source-to-code-mapping) · [Kiểm tra cấu hình tham chiếu](reports/baseline_fidelity_followup.md)

## 4. Phân tách thuộc tính hình thức — Giai đoạn 6A

Ánh xạ PARS, CTA của Paper 1, quiescence theo gốc quyền của Paper 2 và IETF Phần 9/10 về cùng mô hình lịch sử. Chỉ so sánh khi chính sách, quyền dùng hiện tại, hiệu ứng thực tế, ACK và các giả định bổ sung tương ứng. Tìm phản ví dụ theo cả hai chiều. Giữ thứ tự nhân quả và xác minh độc lập các giả định. Thu nhỏ vết chạy có ích, tách trường hợp ngoài giả định, khác biên hoặc khác nghĩa quyền. Ghi giới hạn tìm kiếm và lập luận kéo theo có điều kiện khi thích hợp.

Đối chiếu đã ghi 2.657 tiền tố, 1.440 vết hoàn tất và 11 ngữ pháp ca thử. Tìm kiếm có một đích, một lần thu hồi, hai epoch và tối đa 11 sự kiện, cho phép tối đa một thao tác mỗi loại fork, restart, token hàng đợi và hiệu ứng nguyên tử. Kết luận trong phạm vi đã căn chỉnh là `FORMAL_NO_GO` cho tuyên bố an toàn thu hồi mạnh hơn. Kết luận không giới hạn cho toàn bộ cấu hình bài báo và IETF còn `FORMAL_INCONCLUSIVE`. [Kết quả hình thức](reports/property_separation.md) · [Phản ví dụ và đối chứng](reports/counterexample_validation.md)

<a id="10-phase-7--minimal-pilot-benchmark"></a>
<a id="completed-original-revokerace-se-pilot-original-v1"></a>

## 5. Pilot, thước đo và phân tích lỗi — Giai đoạn 7–9

Pilot đóng băng gồm 36 lượt F5–F7 (mỗi họ 3 ca × 4 lịch) và 6 phép thử ngữ cảnh. Phần mở rộng F1–F4 có 64 lượt lịch. Bảng kết quả `original-v1` ghi tổng cộng **2.756 lượt** trên 13 cơ chế và hai chính sách. Giữ 6 phép thử ngữ cảnh riêng khi tính PARS. Đối chiếu riêng 200 lượt hồi quy giao thức V2 với V0. [Kết quả F-suite](reports/original_baseline_fidelity.md#measured-results) · [Hồi quy V2](reports/v2_regression_validation.md#original-f-suite-protocol-regression)

| Thước đo | Định nghĩa hoặc mẫu số |
| --- | --- |
| PAV theo lượt | Số lượt áp dụng được có ít nhất một hiệu ứng trái phép được xác nhận sau ACK, chia cho số lượt áp dụng được đã đánh giá. |
| PAV ngữ nghĩa theo hiệu ứng | Số hiệu ứng vi phạm xác nhận được, chia cho số hiệu ứng đã tạo có phán quyết xác định. Báo riêng chỉ số theo nhãn ghi nhận và hợp đồng đầu vào khai báo. |
| Bảo toàn công việc | Số đơn vị được phép, đúng chức năng và giữ được, chia cho số đơn vị đủ điều kiện phục hồi xác định trước. Tách giữ nguyên, gắn lại quyền và tái tạo. |
| Tính sẵn sàng và chi phí | ACK thiếu/sai, thời gian chặn, tỷ lệ hoàn thành, hủy thừa, số đọc nguồn, yêu cầu/token phục hồi, độ trễ commit/ACK/lọc, thông lượng khi đo được. |

Phân tích theo họ, chính sách, loại ACK, mức độ đầy đủ của truy nguyên và độ trung thực của adapter. Với ca quan trọng, lưu vết tối thiểu, dữ liệu gửi thực tế, hỗ trợ tại thời điểm gọi, hiệu ứng và nguyên nhân. Phân biệt lỗi bảo mật, hủy thừa, mất chức năng, lỗi phục hồi, lỗi khả dụng, sai giả định, lỗi triển khai, ca chưa hỗ trợ và phán quyết bất định. Không suy ra an toàn từ việc thiếu ACK, thiếu hiệu ứng hoặc thiếu bằng chứng.

## 6. Tích hợp framework và đánh giá ngữ nghĩa — Giai đoạn 10 và 10A

Giai đoạn 10 đối chiếu runner tuần tự với LangGraph, chạy mock và phát lại trước khi suy luận thật. Pilot Groq F5–F7 cũ tạo bản ghi sổ phát hành tổng hợp. Các phép thử ngữ cảnh có nhánh giữ lịch sử và đặt lại. Kết quả, giới hạn oracle và các cổng đánh giá nằm trong [kế hoạch LLM](LIVE_LLM_EVALUATION_PLAN.md) và [kiểm tra pilot Groq](reports/live_pilot_audit.md).

Giai đoạn 10A đánh giá V0, hai chế độ V1 và V2 trên C1–C9. L1–L7 mở rộng có kiểm soát sang vòng đời vật mang có prompt thực tế. Giữ phiên bản lịch sử V2 `prompt-channel-closure-v1` làm bằng chứng tách biệt. Bản chuẩn giữ cạnh vật mang từ kênh đã gửi và truyền hợp nhãn prompt vào cổng FENCE. Đây là sửa độ trung thực của triển khai. Việc tái dùng kết quả cần đối chiếu phiên bản, chính sách, manifest và phạm vi oracle. Chi tiết, giả định và mục tiếp theo nằm trong [kế hoạch ngữ nghĩa](SEMANTIC_REVOCATION_EVALUATION_PLAN.md) và [ma trận liên bộ](reports/cross_suite_evaluation.md).

**Trạng thái 05/12/2026.** Hồi quy 10A.O và các batch pilot C/L đã đăng ký hoàn tất, gồm V2 bản chuẩn C1–C9 mock/Groq P1/P2. Lần tái lập Groq L3/L5/L7 P2 xác nhận kết quả có sẵn. Giai đoạn 10A.G đã có đối chứng thành phần mock trên C/L, đối chứng Groq về cách tính nhãn trên C3, cùng cả phát lại và sinh mới Groq trên C4/C6/C8. 10A.H đã có pilot mock, ba lần lặp Groq P1 và đối chiếu V2/B11 dùng cùng bộ lọc và nguồn gốc từ prompt. Pilot riêng trên ba gốc quyền và ba lần thu hồi tuần tự hoàn tất 24 world runs mock. Smoke Groq trên hai lịch thu hồi lặp đã hoàn tất 8 world runs. Đối chứng sau sửa định dạng đạt 24/24 bước. Lượt mock nén lịch sử và phục hồi hai bước hoàn tất 320 world runs, có đo RSS theo tiến trình. Pilot Groq nén lịch sử P1 hoàn tất 8 world runs và ghi đủ 8 cấu hình đúng. Bộ ngữ cảnh Groq đã đủ 6 cặp. Pilot nén 128 mục dưới P1/P2 hoàn tất 16 lượt, có 14/16 cấu hình đúng chức năng và 0 vi phạm quyền quan sát được. Pilot LLM tạo patch Git đã hoàn tất dưới P1 trên repo fixture cục bộ, với 12/12 lượt đạt và 0 vi phạm quan sát được ở mỗi đợt mock/Groq. [Setup và kết quả pilot Git](reports/git_patch_pilot.md) [Thí nghiệm G/H](reports/v2_component_and_context_study.md) · [Tiến độ](PROGRESS.md#quyết-định-và-bước-tiếp-theo)

| Cổng | Bằng chứng cần có trong phạm vi yêu cầu |
| --- | --- |
| S1–S3 | Oracle ngữ nghĩa đã kiểm tra, lỗi độ trung thực đã xử lý hoặc công bố, chính sách và điều kiện thực thi so sánh được. |
| S4–S5 | Phân tích đóng góp từng thành phần và đánh đổi chính, cùng lập luận bao phủ phụ thuộc có điều kiện và giới hạn. |
| S6–S7 | Đối chiếu nghiên cứu liên quan và có lý do đã đăng ký để mở rộng. |

<a id="14-phase-11--full-benchmark-execution"></a>
<a id="unified-expansion-decision"></a>

## 7. Quyết định mở rộng — Giai đoạn 11

**HOLD.** G1 và G3 có bằng chứng trong phạm vi tuần tự tổng hợp và các biên ACK đã khai báo. G2 có bằng chứng theo adapter đã kiểm thử, với các giới hạn ở mục 3. G4 vẫn mở. Trước khi chạy đủ quy mô, kiểm tra:

- **G1** — Oracle độc lập đã xác thực trong phạm vi đề xuất.
- **G2** — Độ trung thực của cơ chế vượt các kiểm thử đối chiếu áp dụng được.
- **G3** — Cùng nghĩa chính sách, lịch, bằng chứng, biên hiệu ứng và môi trường so sánh.
- **G4** — Pilot cho thấy câu hỏi và bằng chứng đủ để biện minh cho mở rộng.

Kiểm chứng 05/12/2026 chạy lại 103 test và đối chiếu 5.252 bản ghi khớp bản lưu. G2 đạt trong phạm vi các adapter cục bộ đã kiểm. Cohort G4 trên Requests, Click và Packaging đạt 54/54 lượt. Cohort mở rộng dùng nguồn Git đã ghim đạt 162/162 trên sáu tác vụ. B9 giữ đúng SHA khi chứng cứ khớp, còn B11 tái dùng cây B đã xác minh đạt thời gian gần B9 trong điều kiện có cache. Độ bao phủ của benchmark đầy đủ và đối chiếu upstream vẫn mở. [Kết quả và phạm vi](reports/expansion_gate_audit.md#g4--chứng-cứ-đọc-trực-tiếp-từ-git)

Đánh giá lại Giai đoạn 9, các cổng S áp dụng và đóng góp trước khi mở rộng. Đăng ký giả thuyết, mẫu, tiêu chí loại trừ và cách xử lý phụ thuộc giữa lịch xen kẽ cùng ca và giữa ca cùng repo. Báo độ bất định và hạn chế kích thước mẫu. Một đóng góp benchmark có thể có giá trị dù tuyên bố cơ chế mạnh hơn gặp `NO-GO`. [Quyết định tính mới](reports/novelty_assessment.md)

## 8. Dữ liệu, tái lập và kết luận nghiên cứu

Mỗi lượt ghi ID bộ chạy, kịch bản/phiên bản, repo, cơ chế/phiên bản, độ trung thực, P1/P2, world, seed, giả định, ACK, thời điểm commit, kỳ vọng, quan sát, phán quyết, đơn vị công việc, chi phí, lỗi và đường dẫn vết chạy. Lưu yêu cầu mô hình và hiệu ứng theo ID liên kết. Khi có LLM, ghi thêm cấu hình mô hình, hash, kênh gửi thật, nhãn/phụ thuộc, cạnh cha, verdict ngữ nghĩa và lý do bất định, số yêu cầu logic khác HTTP/retry, token và thời gian đo từng ranh giới. Trường chưa đo dùng `null` có lý do. Lưu JSONL và sinh CSV tổng hợp theo phiên bản. [Lược đồ chi tiết ban đầu](docs/archive/revokerace-20261130/BENCHMARK_PLAN.md#15-required-result-schema)

Tách quyết định **cơ chế**, **tích hợp**, **hình thức**, **benchmark**, **phương pháp đo** và **phát hiện thực nghiệm**. Với mỗi kết luận, chỉ rõ bằng chứng, độ trung thực, giả định, đối chiếu nghiên cứu trước, giới hạn và thử nghiệm tiếp theo. Dùng `GO`, `CONDITIONAL GO`, `NO-GO` hoặc `INCONCLUSIVE` theo từng tuyên bố. V2 đang `CONDITIONAL GO` trong phạm vi đã đo. V3 và mở rộng toàn bộ đang `HOLD`. Tiếp tục từ các mục chưa có đủ dữ liệu trong [tiến độ](PROGRESS.md) bằng [lệnh đã kiểm tra](RUNBOOK.md).
