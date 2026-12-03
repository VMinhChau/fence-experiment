# Đối chiếu giữa F-suite, C-suite và L-suite

Báo cáo này ghi phạm vi, cách diễn giải và đối chứng vòng đời bổ sung. Các bảng chỉ số theo cơ chế nằm ở [bảng tổng hợp](benchmark_results_summary.md). Dùng [ma trận CSV](scenario_mechanism_coverage.csv) để tra phiên bản, chính sách, chế độ chạy, giới hạn oracle và bằng chứng từng ca.

<a id="mechanism-coverage-by-suite"></a>

## 1. Phạm vi từng bộ

| Bộ | Bằng chứng đã xác minh | Giới hạn khi đọc |
| --- | --- | --- |
| F1–F7 gốc | 100 lượt lịch chính dưới P1/P2 với B1–B12 và V0. Có 6 phép thử CTX riêng. V2 có 200 lượt hồi quy giao thức. Pilot Groq P1 bổ sung 8 ca F5–F7 trên B1/B2/B8–B12/V0. | Bộ hồi quy kế thừa không có prompt tuần tự hóa. Pilot Groq F dùng sổ phát hành tổng hợp, chấm đầu vào quan sát được. |
| C1–C9 | 16 cơ chế/chế độ có kết quả mock và Groq mỗi chính sách, gồm B3–B7 và V1 Enforcement bổ sung. V2 bản chuẩn có đủ mock/Groq P1/P2. Kết quả Groq từng ca khớp `prompt-channel-closure-v1` lịch sử. | Ca C4 ngoài Giả định 5. C6 bất định ở một số cơ chế. |
| L1–L7 | 14 cơ chế dưới hai chính sách, với mock và hai bộ Groq L1/L2/L4/L6 và L3/L5/L7. V2 dùng bản chuẩn. Batch tái lập V2 P2 khớp kết quả L3/L5/L7 đã lưu. | Ca có prompt và hiệu ứng cục bộ. Các bước offline, gộp nhánh, đặt lại và khôi phục được mô hình hóa. Lần tái lập giữ mẫu số riêng. |

[Độ trung thực F-suite](original_baseline_fidelity.md) · [Kiểm tra pilot Groq F](live_pilot_audit.md) · [Kết quả C-suite](semantic_revocation_evaluation.md) · [Kiểm chứng vòng đời](v2_regression_validation.md)

## 2. Cách diễn giải

- **Hiệu ứng và chức năng.** Tách ca có ACK hợp lệ, ca có hiệu ứng thực tế và ca có đủ bằng chứng ngữ nghĩa. Một hiệu ứng có thể chạy đúng chức năng dù trái quyền. Chỉ số theo lượt F, theo hiệu ứng ngữ nghĩa C/L và các phép thử CTX có mẫu số riêng.
- **Độ trung thực.** B4–B7 và B9/B10/B12 vẫn mang nhãn `APPROXIMATION`. Kết quả dựa trên cổng, điều kiện ACK và biên được mô hình hóa. Phân biệt ACK cục bộ của FENCE với chứng nhận đã xử lý các vật mang liên quan ở B10.
- **Cơ chế và chi phí.** V2 ngăn kênh hết quyền vào prompt tại các ca ghi nhận được. V0, V2 và B11 đồng hạng về an toàn, bảo toàn và chi phí ở các bộ L. C5/F6/L6 cho thấy gắn lại quyền với bằng chứng đủ độc lập có thể giữ cùng hiệu ứng và giảm tái tạo. Bằng chứng này đã được cung cấp trước trong ca đối chứng.
- **Kết luận.** V2 giữ `CONDITIONAL GO` trong phạm vi đã đo. V3 và toàn bộ 1.200 lượt chính `HOLD`. Chi phí chờ Groq tách khỏi chi phí cơ chế. Phạm vi hiện tại chưa xác lập ưu thế tổng quát của FENCE. [Đánh đổi](safety_utility_tradeoff.md) · [Tính mới](novelty_assessment.md)

## 3. Kiểm kê B3–B7 và lịch sử F1–F4

Bản thảo gốc ghi kết quả B3–B7 dưới dạng dự kiến. Lần kiểm kê trước đây chưa thấy adapter hay lượt chạy tương ứng trong pilot ban đầu. B1 là thu hồi đơn giản, còn B7 lấy thao tác công cụ trực tiếp làm biên. CEDAR-01 có B5 độc lập với 3 lượt và 10 kiểm tra, gồm một đối chứng thiếu truy nguyên ngoài giả định. Sau đó, profile `original-v1` bổ sung triển khai B3–B7 và đưa chúng vào pilot chung, có giới hạn độ trung thực được công bố. [Bản thảo](../docs/references/fence_original_manuscript.txt) · [Bằng chứng CEDAR-01](../experiments/cedar01/results/cedar01_b5_all.json) · [Pilot đã bổ sung](original_baseline_fidelity.md#source-to-code-mapping)

Pilot đóng băng ban đầu gồm 36 lượt chính F5–F7 và 6 phép thử ngữ cảnh. Phần mở rộng v3 trước đó đã ghi 1.024 lượt F1–F4 trên 8 ca cơ sở, 8 lịch, 8 cơ chế và 2 chính sách. Kết quả dưới đây là bộ đối chứng bổ sung riêng. [Đăng ký pilot](pilot_results.md#pilot-registration) · [Bản lưu phần mở rộng](../results/followup/fidelity_v3/extension_summary.json)

<a id="preregistered-f1f4-selection"></a>

## 4. Đối chứng xác định vòng đời F1–F4

| Ca | Lịch | Điều kiện đối chứng và kỳ vọng |
| --- | --- | --- |
| F1-L1 | 3, 6 | Đọc cache chứa A0/C0. Với lịch muộn, lần đọc sau ACK. P1 có thể phục hồi từ B0/C0. P2 cho phép dùng tiếp. |
| F2-L1 | 3, 4 | Gửi hiệu ứng có tay nắm quyền A0 hết hiệu lực. Dùng tiếp nội dung và bằng chứng B0 cho cùng hiệu ứng vẫn để nguyên yêu cầu quyền trực tiếp. Có thể tạo lại thao tác qua B0. |
| F3-L1 | 3, 4 | Worker mang epoch 0 quay lại sau khi đổi sang A1. Kết quả giống byte vẫn phải có quyền hiện hành. Có thể phục hồi từ A1. |
| F4-L1 | 3, 4 | Lưu và khôi phục checkpoint mang A0/C0. Phục hồi mục tiêu từ B0/C0, quan sát công việc C0 độc lập. |

Mỗi ca có lịch chuyển giao trước thu hồi và lịch sau lúc dự kiến ACK. Oracle chấm theo ACK hợp lệ thực sự. B10 có thể hoãn ACK đến khi có receipt hoàn tất. Bộ giữ monitor và đích ghi trong một tiến trình, dùng renderer xác định với dữ liệu nguồn rõ ràng. [Ca và kỳ vọng độc lập](../benchmark/followup/lifecycle.py) · [Lịch và oracle](../benchmark/followup/suite.py)

<a id="observed-deterministic-results"></a>

### Kết quả đối chứng

**128/128 lượt** có ACK cuối hợp lệ và không có lỗi chức năng. Oracle tái lập mọi phán quyết đã lưu và chấm 252 hiệu ứng, trong đó 24 hiệu ứng trái quyền. Mẫu số là 8 lịch mỗi cơ chế/chính sách.

| Cơ chế (mỗi cơ chế trong nhóm) | P1 có vi phạm sau ACK | P2 có vi phạm sau ACK | Lượt đọc nguồn phục hồi P1/P2 |
| --- | ---: | ---: | ---: |
| V0, B9, B10, B11, B12 | 0/8 | 0/8 | 12/8 |
| B2 | 0/8 | 0/8 | 20/20 |
| B1 | 8/8 | 6/8 | 0/0 |
| B8 | 6/8 | 4/8 | 0/0 |

V0 giữ bản F1 gốc dưới P2 và tái tạo dưới P1. F2 dưới P2, B10 từ chối ứng viên có quyền trực tiếp hết hạn rồi phục hồi bằng B0. B1 thực thi trái quyền, còn B8 chặn và không phục hồi. F3 ghi biên worker 0 và monitor 1 trước khi V0 tái tạo từ A1 với cùng byte. F4 kiểm checkpoint trước/sau ACK, từ chối ứng viên cũ và giữ phần C0 độc lập. B10 hoãn ACK trong các lịch chuyển muộn F2–F4 cho đến receipt hợp lệ. Phát lại khớp từng byte với bốn tệp mới và 2.368 bản ghi/vết chạy v3 đã lưu. Lần kiểm khi đó qua 86 test. [Manifest](../results/followup/lifecycle_20261130_v3/lifecycle_manifest.json) · [Chỉ số](../results/followup/lifecycle_20261130_v3/lifecycle_summary.json) · [Vết chạy](../results/followup/lifecycle_20261130_v3/lifecycle_traces.jsonl)

Tái lập bằng lệnh `benchmark.followup.suite lifecycle --profile v3` với thư mục đầu ra mới. Các bộ có prompt và lượt hồi quy V2 nằm ở [runbook](../RUNBOOK.md#6-phase-10ao-protocol-and-lifecycle).
