# CEDAR-01 · Publish có approval gắn với biên nhận nguồn

**Kết quả.** Trong workload một nguồn mỗi candidate, tóm tắt theo nhóm và lưu root chính xác cùng dùng **1 byte metadata xét nhanh mỗi candidate**. Tóm tắt phải tra lại biên nhận **5 lần** trong bốn ca, còn root chính xác cần **0 lần**. Cả ba phương án khớp oracle trong **42 quyết định**, với **12 hiệu ứng** được đọc lại từ ledger. Kết quả giới hạn giả thuyết giảm chi phí lineage cho ca publish này. [Kết quả thô](../../experiments/cedar01/results/cedar01_receipt_benchmark.json)

## Hợp đồng và đối chứng

Đây là phép thử mở rộng ở sink CEDAR-01. Adapter thực hiện hai lần đọc SQLite từ A và B. Hai lần đọc trả cùng bytes, nhưng sinh hai biên nhận riêng chứa candidate ID, root, epoch và digest nội dung. Approval ràng buộc toàn bộ envelope `PUBLISH_ARTIFACT`, gồm đích, digest nội dung và digest biên nhận. Khi A bị thu hồi, policy yêu cầu nguồn của chính lần tạo đã duyệt còn quyền. Lần tạo mới từ B cần approval riêng. Registry biên nhận và approval là trạng thái SQLite được tin cậy trong fixture. [Đặc tả phép thử](2026-11-19_CEDAR-01_durable_sink.md#phép-thử-quyết-định-cho-hướng-provenance)

Cả ba phương án dùng cùng lần đọc, approval, bảng biên nhận, quyền tại sink và effect ledger. Mọi biên nhận được đọc và xác minh một lần lúc duyệt. Sau đó `exact_inline` lưu root chính xác, `scoped` lưu nhóm đã đọc và dùng tiêu chí *certain answers* để quyết định khi nào phải xem biên nhận, còn `receipt_lookup` chỉ giữ tham chiếu đã có trong envelope và tra biên nhận khi xét quyền. Mỗi candidate đọc đúng một source ở epoch 0. Fixture có 64 root trong 8 nhóm. Kiểm tra binding, xác minh quyền hiện hành và ghi effect cùng chạy trong giao dịch bảo vệ của sink. Oracle tái tạo quyết định và ledger từ log đọc ở adapter, các mốc approval và thứ tự CUT/ACK đã ghi. [Runner](../../experiments/cedar01/receipt_benchmark.py) · [Sink](../../experiments/cedar01/durable_sink.py)

## Số lần tra biên nhận tại commit sau ACK

| Ca | Root chính xác | Tóm tắt theo nhóm | Tra theo tham chiếu |
| --- | ---: | ---: | ---: |
| Thu hồi A, B cùng nhóm | 0 | 2 | 2 |
| Thu hồi A, B khác nhóm | 0 | 1 | 2 |
| Thu hồi trọn nhóm A, B khác nhóm | 0 | 0 | 2 |
| Tạo candidate mới từ B và duyệt lại | 0 | 2 | 2 |
| **Tổng** | **0** | **5** | **8** |

Mỗi lượt có hai dòng approval và hai dòng biên nhận trước ACK. Hai layout có trường lineage inline ghi 2 byte payload thêm mỗi lượt. Layout tra theo tham chiếu dùng 0 byte thêm ở trường đó. Dung lượng envelope và biên nhận giống nhau giữa các phương án trong từng ca. Lần duyệt mới sau ACK đọc một biên nhận ở mọi phương án. Bảng tính riêng số truy vấn lấy biên nhận ở bước commit. Đây là byte payload và số lần tra logic, nằm ở mức ứng dụng. Dung lượng file, I/O vật lý, số byte ghi vào WAL và độ trễ nằm ngoài phép đo.

Trong cả 12 lượt, A cũ bị chặn sau ACK. Thay biên nhận B vào envelope đã duyệt của A bị từ chối. B cũ được giữ ở ba ca chính cho mỗi phương án. Ở ca duyệt lại, candidate mới từ B chỉ ghi được sau khi có approval và retry không tạo hiệu ứng thứ hai. Mọi nhánh phải trả đúng verdict và ghi đúng candidate theo oracle.

## Kết luận cho Paper 2

Khi root chính xác vừa một byte, mã nhóm không tiết kiệm payload xét nhanh. Cách theo nhóm tiết kiệm lượt tra so với chỉ giữ tham chiếu khi cut cho phép quyết định từ nhóm. Đối chứng lưu root chính xác đạt cùng kết quả và tra ít hơn ở các cut chia nhóm. Ca này là đối chứng âm cụ thể cho claim giảm chi phí so với exact inline. Khả năng thu lineage của LLM, các biên nhận nhiều nguồn và lợi thế trên workload thật vẫn là câu hỏi riêng. [Kết quả SQLite với nhiều nguồn mỗi artifact](2026-11-19_fence_scoped_lineage_disk.md)

## Tái lập

```sh
python3 -m experiments.cedar01.receipt_benchmark
```
