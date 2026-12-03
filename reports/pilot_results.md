# Pilot xác định RevokeRace-SE

Trang này ghi pilot tám adapter ban đầu. Báo cáo `original-v1` sau đó bao phủ B1–B8, FENCE và B9–B12 trên cả bảy họ kịch bản, tách P1/P2 và phép thử tái dựng. [Kết quả mở rộng](original_baseline_fidelity.md)

Pilot chạy **42 lượt lịch × 8 adapter cục bộ × 2 chính sách = 672 lượt thực thi**. Cả 672 lượt có ACK hợp lệ theo hợp đồng đã khai báo của từng cơ chế. Không ghi nhận lỗi thực thi hay lỗi chức năng. Bộ chạy thử tách riêng gồm 40 lượt. Lần chạy lại độc lập tái tạo đúng từng byte của 672 bản ghi và 672 vết JSON riêng.

<a id="pilot-registration"></a>

## Đăng ký ca và lịch

[Tệp ca thử](../benchmark/scenarios/__init__.py) định nghĩa 15 ca cơ sở tổng hợp và manifest chuẩn độc lập. F5–F7 có chín ca chính, mỗi ca chạy bốn lịch. Sáu phép thử CTX chạy một lịch mỗi ca và được báo riêng. F5 theo nhánh qua bộ nhớ, cache và hàng đợi. F6 có các tập chứng cứ A+C và B+C cùng lựa chọn tái tạo từ nguồn hiện hành. F7 thử xoay vòng, gia hạn nguồn và giữ công việc độc lập. CTX-01–04 cung cấp đầu vào lịch sử cho oracle; CTX-05/06 giấu bằng chứng phụ thuộc để kiểm phán quyết bất định.

Các lịch đặt bước chuẩn bị và chuyển giao trước lần cắt, giữa cắt và rào, qua ACK hoặc sau ACK. Mỗi lượt có dịch vụ xác định cô lập, và thao tác ghi chính bắt đầu sau cơ hội ACK. Manifest ghi hash ca đã chạy. [Manifest P1](../results/raw/strict-v1.manifest.json) · [Manifest P2](../results/raw/access-v1.manifest.json)

<a id="main-cohort"></a>

## Các ca chính

Mỗi ô vi phạm sau ACK có mẫu số 36 lượt lịch chính. P1 nghiêm ngặt có 60 đơn vị công việc đủ điều kiện. P2 chỉ thu hồi truy cập có 64 đơn vị với quyền dùng tiếp được cấp rõ ràng. Mỗi đơn vị tính cả thứ tự xen kẽ của ca. **Giữ nguyên** nghĩa là ứng viên gốc ghi hiệu ứng hợp lệ và đúng chức năng. **Tái tạo** nghĩa là bộ chấm độc lập xác nhận ứng viên mới còn quyền và thỏa cùng yêu cầu chức năng.

| Cơ chế | P1 · Vi phạm | P1 · Giữ nguyên + tái tạo / đủ điều kiện | P1 · Lượt đọc lại | P2 · Vi phạm | P2 · Giữ nguyên + tái tạo / đủ điều kiện | P2 · Lượt đọc lại |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Thu hồi đơn giản | 32/36 | 40 + 0 / 60 | 0 | 24/36 | 48 + 0 / 64 | 0 |
| Rào chắn epoch | 28/36 | 40 + 0 / 60 | 0 | 20/36 | 48 + 0 / 64 | 0 |
| Đặt lại toàn cục | 0/36 | 0 + 60 / 60 | 72 | 0/36 | 0 + 60 / 64 | 72 |
| Paper 1 · cấu hình cục bộ | 0/36 | 52 + 8 / 60 | 12 | 0/36 | 60 + 4 / 64 | 8 |
| Paper 2 · cấu hình cục bộ | 0/36 | 52 + 8 / 60 | 12 | 0/36 | 60 + 4 / 64 | 8 |
| IFC bảo thủ và tái tạo có quyền | 0/36 | 40 + 20 / 60 | 32 | 0/36 | 48 + 16 / 64 | 28 |
| Phần 9/10 · cấu hình cục bộ | 0/36 | 52 + 8 / 60 | 12 | 0/36 | 60 + 4 / 64 | 8 |
| FENCE | 0/36 | 40 + 20 / 60 | 32 | 0/36 | 48 + 16 / 64 | 28 |

- **F5.** Với P1, thu hồi đơn giản cho qua cả 12 hiệu ứng mục tiêu đã lỗi thời. Rào chắn cổ điển chặn bốn ca còn dấu epoch và cho qua tám ca chỉ còn nội dung đã tạo. FENCE, IFC và các adapter đối chiếu theo phạm vi chặn cả 12 hiệu ứng và giữ cả 12 đơn vị độc lập. [Vết FENCE](../results/traces/strict-v1/P1-F5-01-0-fence.json) · [Vết rào epoch](../results/traces/strict-v1/P1-F5-01-0-epoch.json)
- **F6.** Trong cả 12 lượt F6 theo P1, adapter Paper 1, Paper 2 và cấu hình theo bản thảo dùng chứng cứ thay thế đã đăng ký cho đúng hiệu ứng để giữ nguyên mục tiêu. FENCE và IFC tạo lại từ cùng nguồn thay thế còn quyền. Cả năm đạt cùng chức năng cuối. Các adapter gắn lại quyền giữ thêm 12 vật phẩm gốc và đọc lại ít hơn 20 lượt. Mọi adapter có cùng chứng cứ thu được trước lần cắt. Số lần đọc lại đo phần công việc phục hồi của pilot. [Vết gắn lại quyền](../results/traces/strict-v1/P1-F6-02-0-paper2.json) · [Vết tái dẫn xuất](../results/traces/strict-v1/P1-F6-02-0-fence.json)
- **F7 và độ nhạy theo chính sách.** Dưới P2, FENCE giữ nội dung cũ trong F7-02 ở mọi ca có quyền dùng tiếp đúng phạm vi. F7-03 vẫn cần tái chạy từ A@1 và C@0. Trong bốn lượt F5-02 theo P2, đặt lại toàn cục bỏ dữ liệu cũ còn được phép và thiếu công thức phục hồi hợp lệ cho dữ liệu đó. Phần còn lại được tái tạo. [Dùng tiếp](../results/traces/access-v1/P2-F7-02-0-fence.json) · [Tính lại sau xoay vòng](../results/traces/access-v1/P2-F7-03-0-fence.json) · [Bỏ thừa vì đặt lại](../results/traces/access-v1/P2-F5-02-0-reset.json)

<a id="in-context-stress-cohort"></a>

## Các ca thử ngữ cảnh

Mỗi adapter chạy bốn ca sao chép giá trị tổng hợp chỉ từ ngữ cảnh có nhãn độc lập và hai ca không quan sát được phụ thuộc, dưới mỗi chính sách. Bảy adapter, gồm FENCE và IFC, ghi hiệu ứng không được phép ở cả bốn ca có nhãn dưới cả hai chính sách. Phía kiểm toán thấy phụ thuộc của kịch bản, còn các cấu hình cơ chế không thấy. Bốn vi phạm này **nằm ngoài giả định đủ tập nhãn quyền**. Đặt lại toàn cục xóa phiên mô phỏng và không ghi hiệu ứng ở cả bốn ca. Mọi adapter chặn hai ứng viên thiếu nguồn gốc và bộ chấm giữ phán quyết phụ thuộc ở mức **bất định**. Không có quan sát từ mô hình thật ở bộ ca này. [Vết thấy ngữ cảnh](../results/traces/strict-v1/P1-CTX-01-3-fence.json) · [Vết không thấy phụ thuộc](../results/traces/strict-v1/P1-CTX-05-3-fence.json)

<a id="scope-and-reproducibility"></a>

## Phạm vi và tái lập

- Số liệu mang tính mô tả. Có chín mẫu ca chính, mỗi mẫu chạy bốn thứ tự xen kẽ có phụ thuộc. Pilot dùng một bài toán sổ phát hành tổng hợp, một tiến trình, một kênh chuyển giao theo giai đoạn và một đích ghi tuần tự. Độ trễ ACK tính theo nhịp lịch, chưa đo thời gian thực.
- Các thứ tự xen kẽ di chuyển bước chuẩn bị và chuyển giao quanh lần cắt, rào tại đích và ACK. Mọi lượt ghi chính chỉ bắt đầu sau cơ hội ACK. Bộ chấm còn kiểm đối chứng ghi lỗi thời trước ACK và bằng chứng ACK thiếu hoặc sai. Pilot chưa đo sự cố thật, cập nhật bù từ xa, chi phí triển khai, thông lượng hay thời gian bị phân vùng. Số lượt gọi mô hình và token đều bằng 0.
- B9, B10 và B12 là bản xấp xỉ cục bộ theo phạm vi đã khai báo. [Độ trung thực của pilot ban đầu](baseline_fidelity_followup.md#initial-local-profiles)

[Lệnh tái lập](../RUNBOOK.md#deterministic-pilot-reproduction) · [JSONL P1](../results/raw/strict-v1.jsonl) · [JSONL P2](../results/raw/access-v1.jsonl) · [Chỉ số](../results/processed/metrics.csv) · [Số lỗi](../results/processed/failures.csv) · [Vết lỗi](../results/processed/failure_witnesses.json)
