# Tiến độ RevokeRace-SE

Cập nhật 01/12/2026. Trang này ghi trạng thái và việc còn mở. [Bảng kết quả](reports/benchmark_results_summary.md) · [Ma trận bằng chứng](reports/scenario_mechanism_coverage.csv) · [Runbook](RUNBOOK.md)

## Đã xác minh

| Hạng mục | Trạng thái và bằng chứng |
| --- | --- |
| Giai đoạn 0–8 | Đã kiểm kê repo, chuẩn hóa P1/P2, kiểm oracle độc lập và chạy pilot xác định. `original-v1` có 100 lượt lịch chính và 6 phép thử riêng trên B1–B12/V0 dưới hai chính sách, tổng 2.756 lượt. [Pilot](reports/original_baseline_fidelity.md) |
| Giai đoạn 6A | 1.440 vết hoàn tất, 2.657 tiền tố. Không tìm thấy phân tách thuận hợp lệ trong phạm vi đã căn chỉnh. Kết luận không giới hạn còn bất định. [Phân tích hình thức](reports/property_separation.md) |
| LangGraph và pilot Groq cũ | 192 lượt theo lịch và 8 cơ chế trên 8 ca F5–F7 P1, với kiểm tra phát lại ngoại tuyến. Kết quả dùng sổ phát hành tổng hợp, khác các thử nghiệm ngữ nghĩa C/L. Đánh giá một số probe lịch sử mô hình riêng. [Kiểm tra pilot](reports/live_pilot_audit.md) |
| C1–C9 lịch sử | Live P1/P2 cho 16 cơ chế/chế độ, gồm 10 đợt B3–B7 bổ sung và V1 Enforcement. V0/B11 cho cùng mẫu kết quả ở các ca đã đo. V1 không thay đổi tập nhãn thực thi trong lần so sánh live bổ sung. [Kết quả C-suite](reports/semantic_revocation_evaluation.md) · [B3–B7](reports/v2_regression_validation.md#c1c9-live-supplement) |
| Chuẩn hóa V2 | C/L dùng chung `PromptChannelFence` phiên bản `prompt-channel-closure-v2`. 99 test qua. 200 lượt giao thức trên F khớp V0 và giữ nguyên hash nguồn/đầu vào. C mock P1/P2 có 36 lượt và trùng chỉ số lịch sử. C2 ghi thêm cạnh vật mang. [Hồi quy](reports/v2_regression_validation.md) |
| C1–C9 V2 chuẩn trên Groq | P1/P2 đều hoàn tất. Mỗi chính sách có 18 lượt, 9 ACK chính, 30 phản hồi, 0 lỗi cuối và 643 token phục hồi. Có 0/5 vi phạm ngữ nghĩa ở P1 và 0/6 ở P2. Phán quyết và phản hồi khớp bản lịch sử. [Đối chiếu V2](reports/v2_regression_validation.md#canonical-v2-on-c1c9) |
| Vòng đời L1–L7 | Mock và Groq P1/P2 đã xác minh cho 14 cơ chế. Hai bộ Groq có tổng 56 batch và 392 lượt. Lần tái lập V2 P2 trên L3/L5/L7 khớp bộ đã xác minh, có 0/3 vi phạm và giữ 3/3 công việc với 426 token phục hồi. [Bằng chứng Groq](reports/v2_regression_validation.md#verified-groq-live-results) |

## Quyết định và bước tiếp theo

- **V1 NO-GO** cho cải thiện chính sách theo phép thử hiện hành. **V2 CONDITIONAL GO** cho kênh prompt và đích cục bộ đã đo. V2 lọc dữ liệu hết quyền và có chung kết quả bảo vệ, bảo toàn và phục hồi với V0/B11 trên L. Các adapter có bằng chứng độc lập cho cùng hiệu ứng giảm phục hồi ở L6. [Đánh giá tính mới](reports/novelty_assessment.md)

**Các batch của pilot hiện hành đã đủ.** Hồi quy 10A.O đã có bằng chứng cho F/C/L trong phạm vi đăng ký. Các mục còn mở thuộc phần mở rộng và xác nhận tuyên bố nghiên cứu.

| Hạng mục theo kế hoạch | Trạng thái |
| --- | --- |
| 10A.G · Đối chứng thành phần V2 | Chưa có kết quả chạy bộ tách riêng tính nhãn từ prompt, lọc trước suy luận, phục hồi cô lập và kiểm quyền lúc commit. |
| 10A.H · An toàn, hữu dụng và hiệu năng | Có chỉ số cục bộ ở pilot. Chưa có bộ thay đổi độ dài ngữ cảnh, tỷ lệ mục trộn nguồn, độ sâu phụ thuộc hoặc thu hồi lặp. Chưa đo CPU, RAM và thông lượng có kiểm soát. |
| Pilot LLM tạo/sửa patch Git riêng | Chưa thấy bộ kết quả RevokeRace có patch thực từ LLM và oracle chức năng độc lập. Pilot F dùng sổ phát hành tổng hợp; C/L dùng cấu hình có cấu trúc và đích SQLite. [Kế hoạch LLM](LIVE_LLM_EVALUATION_PLAN.md) |
| Ngữ cảnh | Đã chạy 6 phép thử xác định của mục tiêu 30. Pilot Groq đăng ký 4 cặp và đã đủ 4; `CTX-LLM-05/06` thuộc phần mở rộng chưa có quan sát Groq. [Pilot ngữ cảnh](reports/live_pilot_audit.md#4-phép-thử-giữ-ngữ-cảnh) |
| Giai đoạn 9 / 10A.K · Tổng hợp giới hạn và đóng góp | Đã có phân tích pilot, kết quả âm và đánh giá tính mới sơ bộ. Kết luận về từng thành phần và tính mới tích hợp ở phạm vi rộng hơn còn phụ thuộc 10A.G/H, đối chiếu nguồn và độ trung thực. |
| Giai đoạn 11 · Benchmark đầy đủ | **HOLD.** Pilot có 17/150 ca cơ sở, 100/1.200 lượt lịch chính và 6/30 phép thử CTX riêng. G2 chỉ có bằng chứng trong phạm vi adapter, trong khi G4 và các điều kiện mở rộng liên quan vẫn mở. **V3 HOLD.** [Cổng mở rộng](BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution) |

<a id="paced-groq-live-pilot-and-release-prompt-audit"></a>

Phân tích lịch sử về cách giãn nhịp gọi Groq và prompt sổ phát hành nằm trong [kiểm tra pilot](reports/live_pilot_audit.md#local-live-evaluation-readiness).

## Kiểm tra hồ sơ pilot · 01/12/2026

Tái lập 2.756 lượt F gốc và phát lại 192 lượt Groq F bằng journal đã lưu. Chấm lại 1.004 phán quyết C/L được trích trong ma trận, tính lại chỉ số của 180 batch liên quan, và đối chiếu các bảng phán quyết cùng chỉ số chính với dữ liệu. Với L7 mock, dùng batch có sự kiện cấp A1. 99 test benchmark và 12 test CEDAR đều đạt. [Kết quả F gốc](reports/original_baseline_fidelity.md#reproduction) · [Phát lại F/Groq](reports/live_pilot_audit.md) · [Ma trận dữ liệu](reports/scenario_mechanism_coverage.csv)

Hồ sơ ở phạm vi báo cáo tiến độ, gồm thiết kế, kết quả pilot và việc còn mở. Thứ tự đọc là [README](README.md), [bảng kết quả](reports/benchmark_results_summary.md) và [đánh giá tính mới](reports/novelty_assessment.md). [Runbook](RUNBOOK.md) dùng để tái lập các phép thử.

## Tài liệu lịch sử

Đã gộp các ghi chú về đăng ký pilot, độ trung thực, oracle, giao thức C-suite và các batch Groq đầu vào báo cáo chính. Gói hồ sơ pilot lưu bản trước khi gộp, dữ liệu chạy đầy đủ và các đối chứng lịch sử. [Lệnh tái lập](RUNBOOK.md#deterministic-pilot-reproduction) · [Lịch sử thử Apple Foundation Models](reports/benchmark_followup.md#5-lần-thử-ngữ-cảnh-apple)
