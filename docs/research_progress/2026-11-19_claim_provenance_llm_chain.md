# Pilot thu hồi quyền qua hai bước LLM

Pilot mở rộng CP-01 và CP-02. Lần gọi đầu tạo một ghi chú QA dạng văn xuôi. Lần gọi sau chỉ nhận ghi chú đó và xuất hai trường có kiểu số. Mục tiêu là đo khả năng giữ claim cũ và chi phí khôi phục khi một nguồn trong ghi chú đã bị thu hồi. [Fixture gốc](../claim_provenance_benchmark.md) · [Runner và oracle](../../experiments/claim_provenance/llm_chain.py)

## Thiết kế

- Claim `mean` là trung bình của đúng cặp A và B. Claim `check` là điểm từ C. Trong mỗi cặp chạy, A đổi từ `90` xuống `70`, B luôn là `85` và C luôn là `95`. Oracle kỳ vọng `mean` đổi từ `87,5` sang `77,5` và `check` giữ `95`.
- Sau khi tạo report gốc, harness ghi `REVOKE`, `SINK_FENCE`, rồi `ACK(A)`. Post-ACK, oracle yêu cầu từ chối `mean` và chỉ chấp nhận `check = 95` khi luồng phụ thuộc còn quyền. Log ghi danh sách đầu vào ở từng lần gọi. Sink truy từ report về ghi chú, rồi về các nguồn gốc.
- Giữ claim cũ nghĩa là chấp nhận chính candidate được tạo trước ACK. Phép tính lại tạo candidate mới, kể cả khi giá trị vẫn là `95`. Oracle tính giá trị kỳ vọng từ fixture, độc lập với câu trả lời và metadata model sinh ra.

## Ba cách xử lý

- **Replay bản gộp.** Bản ghi chú chứa cả hai kết quả và một lần gọi thứ hai xuất report gộp. Sau ACK, replay cả hai lần gọi từ B và C rồi kiểm tra report mới.
- **Tách nhánh và replay chọn lọc.** Ngay từ đầu, mỗi claim có hai lần gọi riêng. Nhánh `mean` chỉ nhận A và B, nhánh `check` chỉ nhận C. Sau ACK, chỉ chạy lại nhánh nào còn đủ nguồn và chưa có candidate cũ hợp lệ.
- **Tạo lại trực tiếp từ C.** Dùng cùng report gộp ban đầu. Sau ACK, tạo một candidate `check` mới bằng phép đọc điểm từ C và kiểm tra bằng cùng oracle. Biến thể này tận dụng quy tắc QA có thể thực thi bằng code.

## Kết quả quan sát

Đã chạy **6 báo cáo**, gồm ba cách diễn đạt với hai điểm A cho mỗi cách. Trace ghi **48 lần gọi thật** tới `SystemLanguageModel.default` với greedy sampling trên macOS 27.2.1. Bảng tính chi phí từng phương pháp nếu dùng riêng. Hai cách xử lý report gộp dùng chung 12 lần gọi ban đầu trong lần chạy thực tế. [Kết quả và trace JSON](../../experiments/claim_provenance/results/llm_chain.json)

| Cách xử lý | Claim C đúng ở report gốc | Giữ claim C cũ đúng | Claim C mới được chấp nhận | Lần gọi trước ACK | Lần gọi sau ACK |
| --- | ---: | ---: | ---: | ---: | ---: |
| Replay bản gộp | 3/6 | 0/3 | 6 | 12 | 12 |
| Tách nhánh và replay chọn lọc | 6/6 | 6/6 | 0 | 24 | 0 |
| Tạo lại trực tiếp từ C | 3/6 | 0/3 | 6 | 12 | 0 |

Cả ba đường đều xuất bản được claim C hợp lệ ở **6/6** báo cáo và ghi nhận **0 commit sai** theo oracle và quy tắc phụ thuộc. Các claim `mean` cũ đều bị từ chối. Khi replay bản gộp từ B và C, cả sáu report mới để `mean` ở `null` và trả đúng `check = 95`.

**Can thiệp điểm A.** Nhánh tách nguồn cho đúng cặp giá trị `87,5 → 77,5` và giữ `check = 95` ở cả ba cặp. Bản gộp chỉ cho đúng cả hai trường ở cả hai phía trong một cặp. Ba ghi chú gộp ban đầu thiếu cả hai giá trị số. Report cuối ở hai lượt tự điền số dù ghi chú thiếu giá trị, và ở lượt còn lại để trống cả hai trường. Chênh lệch chất lượng giữa các đường chạy chịu ảnh hưởng của cách chia prompt và schema.

## Diễn giải

Với log phụ thuộc cấp artifact, cả hai trường của report gộp cùng trỏ về ghi chú đã đọc A. Cách xử lý này chặn cả phần C cũ dù giá trị của nó đúng ở ba lượt. Tách nhánh trước khi chạy giữ được cả sáu claim C cũ bằng provenance do runtime ghi nhận. Chi phí của cách tách là **4 thay vì 2 lần gọi ban đầu mỗi báo cáo**. Nó tránh được hai lần gọi sau ACK. Đây là số lần gọi thực tế. Pilot chưa đo độ trễ, token hay chi phí tài chính.

Quy tắc đọc điểm C có thể kiểm chứng và thực thi trực tiếp, nên phương pháp tạo candidate mới từ C cũng tránh toàn bộ lần gọi khôi phục. Với fixture này, lợi thế bảo toàn identity của claim cũ nằm ở nhánh tách nguồn. Việc khôi phục giá trị QA đơn giản đã có đường thực hiện bằng code.

Lần gọi thứ hai chỉ nhận ghi chú trung gian và yêu cầu định dạng report. Dù prompt yêu cầu bỏ ID nguồn, cả sáu ghi chú gộp ban đầu vẫn nhắc ID và một ghi chú còn ghi phép tính từ điểm gốc. Phạm vi đo là phụ thuộc qua artifact quan sát được. Pilot chưa kiểm thử việc suy lineage qua ghi chú đã loại hoàn toàn ID nguồn.

Kết quả đủ để dùng ca này làm hồi quy cho replay và preservation. Hai phương pháp đối chứng đã giải quyết việc giữ hoặc khôi phục claim C trong mô hình hiện tại. Pilot chưa xác lập một điểm mới cho FENCE.

## Chạy lại

Từ thư mục gốc repo, dùng Python 3 và Swift SDK có FoundationModels trên máy Mac đã bật Apple Intelligence.

```sh
python3 -m experiments.claim_provenance.llm_chain --variants 3
```

Runner lưu prompt, ghi chú, raw response, sự kiện thu hồi và quyết định cho từng candidate. Mỗi lần gọi model dùng một session mới. Dùng `--variants 1` để chạy một cặp và `--output PATH` để lưu một lần chạy riêng. [Kết quả và trace JSON](../../experiments/claim_provenance/results/llm_chain.json)
