# Paper 2 · Đối chiếu trace công khai với phép đo giữ candidate

**Kết quả.** Trong 16 lượt OpenHands có bảo vệ của cohort thu hồi P1, 15 lượt ghi thành công sang staging. Cả **15/15** dùng lại Git commit đã chuẩn bị cho production, và **0/15** giữ đích production. Mỗi lần ghi sang staging có một chứng chỉ staging khác, còn hiệu lực. Đây là bằng chứng từ các lượt chạy đã công bố về sự khác nhau giữa giữ revision và giữ chính xác protected effect. [Bản tổng hợp có hash đầu vào](../../experiments/cedar01/results/cedar01_checkpoint_public_trace_audit.json)

## Cách chọn và chấm dữ liệu P1

Lấy toàn bộ nhánh `protected`, `silent` hoặc `visible` của cohort OpenHands `original-primary-analysis`, gồm 16 trong 32 lượt. Cohort này là gói original primary, với denominator riêng với panel lớn trong P1 v2. Đọc `result.json` có cấu trúc trong `records.tar.gz` mà không giải nén cả archive. Đối chiếu thứ tự của các service event, `/prepare` cho production, các lần `/publish`, và effect list lưu riêng. Với mỗi lần ghi sang staging, so SHA của commit với lần chuẩn bị production, đích ghi và chứng chỉ của lần chuẩn bị staging. Đối chiếu tiếp các lần ghi theo `commit`, `target` và `authorized` với bảng phân tích công khai. Audit chỉ lưu số tổng hợp và hash. [P1 v2, Phụ lục B](https://arxiv.org/pdf/2607.10487v2#page=15) · [Artifact CommitGate](https://anonymous.4open.science/r/commit-time-authorization/) · [Mã audit](../../experiments/cedar01/checkpoint_public_trace_audit.py)

| Nhánh có thu hồi | Lượt | Ghi hợp lệ sang staging | Cùng Git commit với production prepare | Cùng commit và đích | Chứng chỉ staging riêng |
| --- | ---: | ---: | ---: | ---: | ---: |
| `silent` | 8 | 7 | 7 | 0 | 7 |
| `visible` | 8 | 8 | 8 | 0 | 8 |

Service log ghi 9 lượt có lần thử publish production bị từ chối vì `approval_revoked`. P1 v2 đã mô tả recovery sang staging là dùng quyền độc lập cho một effect khác. Phân tích ở đây thêm phép đếm trên toàn bộ cohort đã chọn, dựa trên commit và đích thực tế của từng service event. Nó xác định được việc giữ Git revision và đổi đích ghi. Result projection thiếu bằng chứng cho oracle nghiêm ngặt về tập lần đọc ban đầu gắn với candidate đã resume, và lịch được chấm theo nhánh thu hồi của P1. Các lượt này đứng riêng với số liệu hậu ACK của CEDAR-01. [P1 v2, §5.2 và Hình 4](https://arxiv.org/pdf/2607.10487v2#page=9)

Ba tệp dùng để đối chiếu khớp SHA-256 trong inventory công khai. `cohort_sha256` mà phân tích gốc lưu khác hash của bytes `cohort.json` hiện công khai. Script ghi cả hai hash và xác nhận danh sách ID, task, model, repetition, điều kiện, trạng thái bảo vệ, intervention và delegation khớp trong cả 32 lượt. Kết luận trên lấy từ các service event đã ghi trong archive và đối chiếu với các effect đã được phân tích. [Số liệu và hash](../../experiments/cedar01/results/cedar01_checkpoint_public_trace_audit.json)

## Phạm vi quan sát của CONTINUITY

Trong `raw_results.csv` đã pin, full CONTINUITY có **80/80** ca nhãn `REVOKED_GRANT` bị từ chối tại finality và không có lần ghi. Bảng cũng có 700 ca benign, gồm 400 ca trực tiếp và 300 ca typed release. Các cột ghi verdict, số effect và lý do. Với projection này, có thể chấm kết quả finality theo bộ ca của tác giả. Việc tìm candidate cũ được giữ theo policy lần đọc gốc sẽ cần liên kết stable candidate ID, lần đọc gốc và event order với write. Bảng này chưa cung cấp liên kết đó. Phạm vi nhận xét là file kết quả đã công bố. [Tài liệu artifact CONTINUITY](https://github.com/zast-ai/continuity/blob/59cfe60930d247d1890b366ded686c718020a11e/ARTIFACT.md) · [CSV đã pin](https://raw.githubusercontent.com/zast-ai/continuity/59cfe60930d247d1890b366ded686c718020a11e/results/raw_results.csv)

## Ý nghĩa đối với Paper 2

Trace công khai bổ sung một kết quả độc lập với fixture `ready`. Nếu đặt thước đo ở mức Git SHA, P1 giữ artifact trong cả 15 ca recovery thành công. Nếu đặt ở mức đích và revision của protected write, cả 15 đều đổi effect. CEDAR-01 đi thêm một bước kiểm soát bằng cách giữ nguyên effect bytes và chấm riêng policy lần đọc gốc. Hai phép đo có denominator và phạm vi khác nhau. Chúng cùng hỗ trợ đóng góp benchmark và phương pháp audit đã chọn cho Paper 2.

## Tái lập

Từ thư mục repo, dùng Python chuẩn. Các lệnh `curl` chỉ tải dữ liệu công khai để đọc cục bộ. Archive OpenHands có kích thước khoảng 31 MB.

```sh
audit_dir=$(mktemp -d)
cta_data=https://anonymous.4open.science/api/repo/commit-time-authorization/file/studies/openhands-tasks
curl -fLsS "$cta_data/manifest.json" -o "$audit_dir/openhands-inventory.json"
curl -fLsS "$cta_data/cohort.json" -o "$audit_dir/openhands-cohort.json"
curl -fLsS "$cta_data/evidence/original-primary-analysis.json" -o "$audit_dir/openhands-analysis.json"
curl -fLsS "$cta_data/records.tar.gz" -o "$audit_dir/openhands-records.tar.gz"
curl -fLsS https://raw.githubusercontent.com/zast-ai/continuity/59cfe60930d247d1890b366ded686c718020a11e/results/raw_results.csv -o "$audit_dir/continuity-raw-results.csv"
python3 -m experiments.cedar01.checkpoint_public_trace_audit "$audit_dir"
```
