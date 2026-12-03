# Kết quả benchmark provenance cấp claim

Benchmark chạy 5 fixture với 6 lần thử xuất bản claim cũ và 2 lần thử xuất bản candidate được tính lại. Ground truth yêu cầu chặn 4 claim cũ đã mất quyền và giữ nguyên 2 claim cũ vẫn độc lập. [Đặc tả fixture](../claim_provenance_benchmark.md) · [Kết quả và trace JSON](../../experiments/claim_provenance/results/claim_provenance.json)

## Kết quả quan sát

| Phương pháp | Claim mất quyền vẫn lọt | Claim hợp lệ bị chặn | Candidate tính lại được chấp nhận |
| --- | ---: | ---: | ---: |
| `artifact_union` — gắn toàn bộ nguồn đã đọc cho mỗi claim | 0/4 | 2/2 | 2/2 |
| `declared_or_union` — dùng metadata khai báo khi có, nếu thiếu thì dùng toàn bộ nguồn đã đọc | 1/4 | 2/2 | 2/2 |
| `trusted_claim_reads` — đối chứng ghi nguồn ở từng phép dựng claim | 0/4 | 0/2 | 2/2 |

- **CP-01/Y và CP-04.** Hai baseline đều chặn claim chỉ dùng C vì log đọc của artifact chứa A. Đối chứng giữ đúng hai candidate cũ này.
- **CP-02.** `declared_or_union` cho xuất bản nội dung có nguồn A đã mất quyền. Nó kiểm tra metadata chỉ khai B. Oracle kiểm tra ground truth A và B, rồi phát hiện A đã bị thu hồi.
- **CP-03 và CP-05.** Cả ba phương pháp chấp nhận hai bản tính lại do harness cung cấp. CP-03 giữ nguyên câu chữ với bằng chứng C mới. CP-05 đổi điểm từ 90 thành 87,5 sau khi C mất quyền.

## Phạm vi kết quả

Hai baseline nhận cùng claim, log đọc và metadata. Đối chứng có thêm log đọc của từng phép dựng xác định. Harness ghi log qua hàm truy cập điểm evidence. Oracle lấy actual lineage và nội dung kỳ vọng từ nhãn cố định, rồi đối chiếu với sự kiện ACK. Việc so với nhãn cũng kiểm tra log của đối chứng trước khi tổng hợp số liệu. [Phép dựng](../../experiments/claim_provenance/fixtures.py) · [Oracle](../../experiments/claim_provenance/oracle.py)

Harness lên lịch sẵn hai lần tính lại và cho cả ba phương pháp kiểm tra cùng candidate mới. Tỉ lệ 2/2 đo việc chấp nhận đúng hai candidate đó. Khả năng tự chọn claim cần tính lại và tự dựng candidate mới nằm ngoài phép đo này.

Trong fixture xác định, việc ghi luồng đọc ở cấp claim đủ để phân biệt CP-03 với CP-04 và giữ claim độc lập. Với LLM tự tổng hợp, câu hỏi còn mở là làm sao biết nguồn nào thực sự ảnh hưởng đến một claim khi các nguồn cùng đi vào một lần gọi mô hình. Mô phỏng hiện chỉ đánh giá các phép dựng có đường đọc quan sát được.

## Chạy lại

Từ thư mục gốc repo, chạy bằng Python 3 và thư viện chuẩn.

```sh
python3 -m experiments.claim_provenance
```

Runner ghi `experiments/claim_provenance/results/claim_provenance.json`. Dùng `--output PATH` để lưu một bản riêng.
