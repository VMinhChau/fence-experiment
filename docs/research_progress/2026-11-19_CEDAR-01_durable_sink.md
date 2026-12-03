# CEDAR-01 · Kiểm tra tại sink SQLite

**Kết quả.** Hai cách lưu lineage đều chặn D1 đã mất quyền ở sink. Lineage theo claim giữ được candidate D2 đã tạo trước thu hồi. Lineage cấp lô khôi phục được cùng hiệu ứng D2 bằng candidate mới và thêm một lần đọc C. Kết quả dựa trên 5 lượt chạy, 20 quyết định trong journal và 8 hiệu ứng được đọc lại từ database. Oracle ghi nhận 0 lần chấp nhận sai. [Trace và ledger](../../experiments/cedar01/results/cedar01_durable_sink.json)

## Phép thử

Thí nghiệm giữ bài toán release R1 của CEDAR-01. D1 cũ đọc A/B/C. D1 tính lại đọc B/C. D2 cũ đọc riêng C, cùng lô với D1 cũ. Cả hai phương án dùng cùng effect envelope, ứng dụng, lịch và sink. `claim_exact` ghi support từ các bản ghi mà claim thực sự lấy qua API đọc. `whole_batch` dùng hợp support của cả lô cho candidate cũ. Khi cách thứ hai chặn D2, nó được phép tính lại riêng D2 từ C sạch rồi gửi candidate mới. [Đặc tả CEDAR-01 v1](../CEDAR-01_specification.md) · [Runner](../../experiments/cedar01/durable_experiment.py)

Sink so chính xác ID hiệu ứng, loại thao tác, đích, giá trị và danh sách bằng chứng. `BEGIN IMMEDIATE` đặt việc kiểm tra epoch và ghi ledger vào cùng giao dịch ghi với quyết định chấp nhận. Thu hồi cũng lấy khóa ghi đó, cập nhật trạng thái quyền và ghi CUT/ACK. Lời gọi thu hồi trả ACK sau khi giao dịch barrier commit. Hai luồng dùng kết nối riêng, với checkpoint qua `Event`. Oracle đọc lại ledger qua kết nối mới và dựng điều kiện nghiệp vụ từ audit tại biên đọc dữ liệu, thứ tự CUT/ACK đã lưu và nội dung hiệu ứng. Nó kiểm tra coverage của support được khai và đối chiếu từng dòng của ledger. [Sink](../../experiments/cedar01/durable_sink.py) · [Oracle](../../experiments/cedar01/durable_oracle.py)

## Kết quả theo thứ tự thực thi

| Lịch | Lineage theo claim | Lineage cấp lô, có replay |
| --- | --- | --- |
| B bị thu hồi trước commit | D1 tính lại bị chặn. Ledger chỉ có `effect_D2` từ `D2_old`. | D1 tính lại bị chặn. Ledger chỉ có `effect_D2` từ `D2_replay`. |
| Commit trước khi thu hồi B | Ledger có `effect_D1` từ `D1_new` và `effect_D2` từ `D2_old`. | Ledger có `effect_D1` từ `D1_new` và `effect_D2` từ `D2_replay`. |

Trong lịch thu hồi trước, audit xác nhận D1 đọc B trước ACK và đọc C sau ACK. Trong lịch commit trước, worker dừng sau kiểm tra quyền và trước ghi ledger, khi vẫn giữ khóa ghi. Lần gọi thu hồi có thời gian chờ bằng 0 gặp lỗi SQLite busy. Lần gọi lại thành công sau khi `D1_new` đã commit. Cả bốn lượt có thu hồi đều từ chối D1 cũ sau ACK của A. Sau ACK của A và B, lần xét lại với C trả thiếu bằng chứng.

Lượt đối chứng giữ nguyên quyền. Sink từ chối support unknown và hai thay đổi sau khi cấp candidate, gồm đích và danh sách evidence. Một trigger thử nghiệm buộc lệnh INSERT vào ledger thất bại. Sau rollback, cả ledger và journal giữ trạng thái ngay trước lần ghi thử. Khi bỏ trigger, lần chạy lại ghi được D1. Gửi lại D2 đã chấp nhận trả `duplicate` và ledger vẫn chỉ có một hiệu ứng D2.

## Ý nghĩa đối với Paper 2

Phép thử Foundry trước đó nhắm vào quyền đọc artifact. Thí nghiệm này trực tiếp quan sát protected write ở sink, nội dung đã ghi và thứ tự so với ACK. Lợi ích đo được là **giữ nguyên candidate độc lập và bớt một lần đọc phục hồi** trong mỗi lịch thu hồi, với cùng khả năng ghi hiệu ứng hợp lệ khi phương án cấp lô được replay. Đối chứng đã khôi phục D2 với đúng envelope; kết luận ưu tiên chỉ áp dụng cho identity của candidate và lượng đọc phục hồi trong fixture này.

Atomic commit, fencing và preservation với provenance đầy đủ thuộc phạm vi prior work. Thí nghiệm xác nhận chúng trong một slice CEDAR-01 có SQLite và provenance do adapter xác định. Phạm vi gồm một sink local, dữ liệu giả, authority epoch ban đầu và adapter đọc được tin cậy. Quyền cấp lại, hạ tầng phân tán, xử lý crash tiến trình, toàn bộ ma trận CEDAR-01 v1 và lineage nội bộ của LLM vẫn cần kiểm chứng riêng. [Đối chiếu prior work](../literature_comparison.md)

## Phép thử quyết định cho hướng provenance

Phép thử này đã chạy trên sink SQLite với 42 quyết định khớp oracle. [Kết quả và mã chạy](2026-11-20_CEDAR-01_receipt_bound_publish.md)

Chọn một thao tác publish thử có approval ràng buộc với lần tạo gốc. Dùng hai lần tạo A và B cho cùng bytes, với biên nhận nguồn khác nhau. Thu hồi quyền của A khi cả hai candidate còn pending. Ca chính đòi chặn candidate gắn A, giữ candidate độc lập gắn B, và từ chối thay biên nhận B vào candidate của A đã được duyệt. Ca đối chứng cho phép candidate mới từ B nếu được duyệt lại. Có thể chạy trên sink local với dữ liệu thử. GitHub immutable releases là một ví dụ thực tế về attestations ràng buộc release với commit và assets. Chính sách thu hồi khi còn pending là giả định riêng của phép thử. SLSA mô tả độ đầy đủ của `resolvedDependencies` là best effort, nên oracle cần log của adapter độc lập. [GitHub immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases) · [SLSA Build requirements](https://slsa.dev/spec/v1.2/build-requirements)

So cơ chế cần đánh giá với đối chứng có ràng buộc exact effect và được đọc cùng biên nhận nguồn tin cậy. Hai phương án dùng cùng policy, dữ liệu, lịch và sink. Đo số candidate cũ được giữ, số chấp nhận sai, lượng metadata phải ghi trước ACK và số lần đọc lại để kiểm chứng sau ACK. Biên nhận thuộc effect làm cho việc thay biên nhận trở thành thay effect. Đối chứng mạnh dự kiến xử lý được quyết định đó. Giá trị cần tìm là một lợi thế đo được về chi phí thu hoặc xác minh provenance ở cùng mức đúng đắn. Nếu chi phí tương đương, nên giữ kết quả dưới dạng benchmark về giới hạn sử dụng lineage. [Exact rebind trên pilot đã có](2026-11-19_fence_preservation_contracts.md)

## Tái lập

```sh
python3 -m experiments.cedar01.durable_experiment
python3 -m unittest discover -s experiments/cedar01/tests -v
```
