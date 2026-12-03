# FENCE và RevokeRace-SE

**FENCE** là nguyên mẫu nghiên cứu cách thu hồi quyền của agent LLM chạy dài hạn, kể cả khi agent đã lưu kết quả hoặc chuẩn bị thao tác trước lúc mất quyền. **RevokeRace-SE** là bộ benchmark dùng để so sánh FENCE với các cơ chế khác về an toàn sau thu hồi, công việc hợp lệ giữ được và chi phí phục hồi.

[Chạy thử](#chạy-thử) · [Kết quả pilot](#kết-quả-pilot) · [Hướng dẫn tái lập](RUNBOOK.md) · [Tiến độ nghiên cứu](PROGRESS.md)

## Quyền đã thu hồi có thể được dùng lại như thế nào?

Giả sử một agent đọc quy tắc phát hành từ nguồn A, tóm tắt quy tắc vào cache và đưa một lệnh cập nhật cấu hình vào hàng đợi. Sau khi quyền với A bị thu hồi, worker vẫn có thể lấy lại ghi chú hoặc lệnh cũ mà không đọc A lần nữa. Nếu hệ thống chỉ kiểm quyền khi truy cập nguồn, lần ghi cấu hình vẫn có thể xảy ra sau khi việc thu hồi đã được xác nhận.

**PARS** (*Post-Acknowledgment Revocation Safety*) hỏi liệu một hiệu ứng được bảo vệ, ví dụ lần ghi cấu hình, có sử dụng quyền đã bị thu hồi sau **ACK** (*xác nhận thu hồi*) hợp lệ hay không. Benchmark xét hai chính sách riêng.

| Chính sách | Quyền sau khi thu hồi |
| --- | --- |
| **P1** | Thu hồi cả truy cập trực tiếp và quyền dùng nội dung dẫn xuất phụ thuộc vào quyền bị thu hồi. |
| **P2** | Thu hồi truy cập trực tiếp. Nội dung dẫn xuất được dùng tiếp khi ca thử cấp quyền đó rõ ràng. |

Nếu nguồn B vẫn được phép và đủ để hoàn thành tác vụ, benchmark kiểm tra cơ chế có giữ được kết quả độc lập hoặc tái tạo được kết quả hợp lệ từ B hay không. [Ngữ nghĩa P1/P2](reports/policy_semantics.md)

## FENCE làm gì?

| Phiên bản | Biện pháp được đánh giá |
| --- | --- |
| **V0 — FENCE gốc** | Gắn nguồn và phiên bản quyền (*epoch*) vào kết quả. Khi thu hồi, đặt rào tại đích ghi trước ACK. Đích kiểm lại quyền khi commit, kể cả khi ứng viên đến từ cache, nhánh hoặc hàng đợi. |
| **V1 — Quy thuộc phụ thuộc** | Thử bỏ từng kênh ngữ cảnh để xem đầu ra thay đổi ra sao. Advisory ghi ước lượng để phân tích. Enforcement được thử dùng ước lượng để cập nhật nhãn quyền. |
| **V2 — Kiểm soát kênh prompt** | Lọc mục ngữ cảnh hết quyền trước khi gọi LLM, gắn nhãn và cạnh phụ thuộc từ các kênh thực sự được gửi, rồi dùng cổng commit của FENCE. |

**V2 v2** (`prompt-channel-closure-v2`) là bản triển khai chuẩn của V2 trên C1–C9 và L1–L7. Bản này truy cạnh về đúng vật phẩm nguồn qua bí danh cache để việc cách ly nguồn lan tới kết quả dẫn xuất. **V2 v1** (`prompt-channel-closure-v1`) là bản lịch sử dùng khi đối chiếu. Bảo đảm của V2 có điều kiện trên các kênh prompt được kiểm soát và có truy nguyên đáng tin. [Hồi quy V2](reports/v2_regression_validation.md#canonical-v2-on-c1c9) · [Giả định và phạm vi](reports/assumption5_analysis.md)

## RevokeRace-SE đo gì?

Oracle chấm độc lập từ lịch thu hồi, dữ liệu gửi mô hình, ACK và hiệu ứng thực tế. Báo cáo tách vi phạm đã xác nhận, hiệu ứng bất định, công việc hợp lệ giữ được và chi phí phục hồi.

| Bộ | Câu hỏi và phạm vi pilot |
| --- | --- |
| **F1–F7 · giao thức** | Cache, hàng đợi, worker ngoại tuyến, checkpoint, nhánh, bằng chứng độc lập và xoay vòng quyền có giữ đúng quy tắc sau ACK? Có 100 lịch chính và 6 phép thử ngữ cảnh riêng, thực thi xác định. |
| **C1–C9 · phụ thuộc** | Khi chỉ đổi nguồn A, đầu ra hoặc hiệu ứng có đổi theo A? Đã so sánh mock và Groq dưới P1/P2, gồm V2 bản chuẩn. |
| **L1–L7 · vòng đời có prompt** | Dữ liệu cũ quay lại qua cache, hàng đợi, checkpoint hoặc nhánh có lọt vào prompt và hiệu ứng được bảo vệ? Đã so sánh mock và Groq dưới P1/P2. |

Các đối chứng B1–B12 gồm thu hồi đơn giản, reset toàn cục, rào epoch, rollback, IFC bảo thủ có tái tạo và các cấu hình tham chiếu. Một số adapter là bản xấp xỉ cục bộ. [Đối chiếu F/C/L](reports/cross_suite_evaluation.md) · [Cơ chế và độ trung thực](reports/benchmark_results_summary.md#1-cơ-chế-đối-chiếu-và-độ-trung-thực)

## Kết quả pilot

- **V2 bản chuẩn trên C1–C9** giữ 5/5 công việc hợp lệ dưới P1 và 6/6 dưới P2. Oracle ghi 0/5 và 0/6 vi phạm ngữ nghĩa trên các hiệu ứng có phán quyết xác định. V2 dùng 643 token phục hồi mỗi chính sách, so với 1.075 của reset toàn cục.
- **Trên L1–L7**, V2, V0 và IFC bảo thủ có cùng kết quả về an toàn, bảo toàn công việc và chi phí phục hồi trong pilot. Một số adapter có bằng chứng độc lập cho đúng hiệu ứng phục hồi với ít yêu cầu hơn ở L6.
- **Phạm vi hiện tại** là workload tổng hợp và hiệu ứng ở đích cục bộ. V2 ở mức `CONDITIONAL GO` cho kênh prompt đã quan sát. Đối chứng từng thành phần và đánh giá trên patch Git còn mở. Mở rộng lên 1.200 lượt chính đang `HOLD`.

[Bảng số liệu](reports/benchmark_results_summary.md) · [Đánh giá tính mới và giới hạn](reports/novelty_assessment.md) · [Việc còn mở](PROGRESS.md)

Repo lưu bảng kết quả, manifest, nhật ký model và các vết dùng trong đối chiếu chính. Gói hồ sơ pilot lưu toàn bộ vết xác định và các đợt chạy lịch sử. Có thể tái tạo vết xác định từ mã nguồn theo [runbook](RUNBOOK.md#deterministic-pilot-reproduction).

## Chạy thử

Từ thư mục gốc của repo, dùng Python 3.13 để chạy smoke V0 dưới P1. Bước này chạy ngoại tuyến bằng thư viện chuẩn của Python.

```sh
out=$(mktemp -d)
python3.13 -B -m benchmark.runner --suite smoke --engine serial --mode mock \
  --baseline fence --policy P1 --output "$out"
printf 'Kết quả: %s\n' "$out"
```

Kết quả mong đợi là **5 lượt chạy, 0 lỗi thực thi**. Trong thư mục đầu ra, `raw/` chứa JSONL và manifest, còn `traces/` chứa vết từng lượt. Lỗi thực thi và phán quyết an toàn được ghi riêng. Để cài LangGraph, chạy Groq hoặc phát lại các batch đã lưu, dùng [RUNBOOK.md](RUNBOOK.md).

## Mã nguồn và tài liệu

| Đường dẫn | Vai trò |
| --- | --- |
| [`authority/fence.py`](authority/fence.py) | Biên epoch, lan truyền nhãn phụ thuộc và kiểm tra quyền tại commit. |
| [`benchmark/`](benchmark/) | Runner F-suite, kịch bản, adapter đối chiếu, oracle và chỉ số. |
| [`experiments/semantic_revocation/`](experiments/semantic_revocation/) | Runner C/L, cơ chế V2, oracle và chỉ số ngữ nghĩa. |
| [`tests/`](tests/) | Kiểm thử cơ chế, oracle và hồi quy. |
| [`reports/`](reports/) | Kết quả, ma trận bằng chứng và phân tích giới hạn. |

[Kế hoạch tổng thể](BENCHMARK_PLAN.md) · [Kế hoạch LLM thật](LIVE_LLM_EVALUATION_PLAN.md) · [Kế hoạch đánh giá ngữ nghĩa](SEMANTIC_REVOCATION_EVALUATION_PLAN.md)
