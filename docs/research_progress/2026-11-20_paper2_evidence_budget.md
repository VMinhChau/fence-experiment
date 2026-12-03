# Paper 2 · Số lần tra lineage để so hai policy

**Kết quả.** Trên 32 cặp CEDAR-01 với action CONTINUITY, cần **8 lượt tra liveness** để xác định chính xác chênh lệch retention giữa hai policy. Khi che liên kết giữa witness hiện hành và biên nhận gốc, chấm đúng từng lượt cần 16 lần tra. Khi giữ liên kết đó, chấm từng lượt cũng chỉ cần **8 lần tra**. Hai phép chiếu cho thấy lợi ích đến từ bằng chứng còn thiếu và mục tiêu chấm đã chọn. [Số liệu theo ngân sách](../../experiments/cedar01/results/cedar01_checkpoint_evidence_budget.json)

## Điều kiện và cận chặt

Ta xét cùng điều kiện giữ candidate theo lineage gốc ở cả hai nhánh. Bằng chứng commit, ACK, đúng effect, đúng candidate và witness hiện hành đã được kiểm chứng. Chỉ còn giá trị `u` chưa biết, cho biết những lần đọc gốc còn quyền ở cut đã ghi hay không. Khi hai nhánh có cùng candidate, biên nhận gốc đã xác minh và thứ tự CUT/ACK, một lần tra liveness cho biết `u` ở cả hai. Benchmark giữ từng workload và lịch thu hồi trong một phạm vi xác minh riêng.

Nếu `a` và `b` là hai điều kiện giữ candidate sau khi bỏ kiểm tra lineage gốc, cặp đóng góp `(a − b)u` vào chênh lệch. Một đơn vị có trọng số `w = a − b`. Khi `u` còn thiếu và cả hai giá trị vẫn phù hợp với bằng chứng, độ rộng khoảng chênh lệch do đơn vị đó gây ra là `|w|`. Đọc đơn vị làm mất phần rộng này ở cả hai kết quả có thể trả về. Với mỗi lần tra cùng giá và mỗi `u` chưa tra có thể thay đổi độc lập trong mô hình quan sát, chọn các `|w|` lớn nhất giảm độ rộng tối đa theo ngân sách. Muốn biết chênh lệch chính xác, phải đọc mọi đơn vị có `w ≠ 0`. Bỏ một đơn vị như vậy để lại hai completion cho hai chênh lệch khác nhau. Checker duyệt mọi tập truy vấn và Boolean completion trên **3.125** bài toán con gồm bốn trọng số nguyên có dấu. [Phép tính cận ghép cặp](2026-11-20_paper2_preservation_bounds.md) · [Mã kiểm chứng](../../experiments/cedar01/checkpoint_evidence_budget.py)

## Kiểm tra trên trace lưu sẵn

Mỗi hàng trong bảng đếm số đơn vị liveness cần mở từ archive. Một biên nhận được chứng minh là dùng chung giữa hai nhánh chỉ tạo một đơn vị ở cả hai cách chấm. Các số đo đến từ replay offline với chi phí đơn vị, không phải thời gian hoặc số page I/O của sink.

| Cohort | Liên kết giữa witness hiện hành và biên nhận gốc | Tra để chấm từng lượt | Tra để biết chính xác chênh lệch |
| --- | --- | ---: | ---: |
| Release local, 4 cặp | Che liên kết | 2 | 1 |
| Release local, 4 cặp | Giữ liên kết | 1 | 1 |
| Action CONTINUITY, 32 cặp | Che liên kết | 16 | 8 |
| Action CONTINUITY, 32 cặp | Giữ liên kết | 8 | 8 |

Trong phép chiếu che liên kết, tám cặp B có kết quả giống nhau dù biết hay chưa biết lineage, nên chỉ cần đọc tám cặp A để biết chênh lệch. Với ngân sách bốn lần tra, độ rộng còn lại là 4 khi chọn theo trọng số và kỳ vọng là 6 khi mở ngẫu nhiên đồng đều trên danh sách đã khử trùng lặp. Trong phép chiếu giữ liên kết, witness B dùng đúng biên nhận gốc và đã được chấm còn quyền. Nhờ đó, có thể xác nhận 16 lượt giữ candidate của B trước khi tra thêm lịch sử. Cả hai phép chiếu cho chênh lệch 0 sau khi mở đủ bằng chứng.

Kết quả bổ sung cho Paper 2 một cận chi phí có thể kiểm chứng và một đối chứng mạnh hơn tận dụng bằng chứng sẵn có. Khoản giảm 16 xuống 8 chỉ thuộc phép chiếu che liên kết. Phân tích áp dụng cho phép chấm offline, với dữ liệu từ fixture đã xác minh và chi phí đơn vị. Cách kiểm tra quyền tại commit được đánh giá bằng các phép thử sink riêng. [Lịch và kết quả thực thi](2026-11-20_CEDAR-01_checkpoint_contracts.md)

## Tái lập

```sh
python3 -m experiments.cedar01.checkpoint_evidence_budget
```

Chương trình dùng Python chuẩn và tự kiểm tra hai cohort qua checker độc lập trước khi tính ngân sách.
