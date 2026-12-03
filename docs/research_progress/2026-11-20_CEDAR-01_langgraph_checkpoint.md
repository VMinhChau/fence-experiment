# CEDAR-01 · Release sau khi resume từ checkpoint LangGraph

**Kết quả.** Trong workflow release này, CONTINUITY và exact inline đều giữ candidate độc lập qua checkpoint với **0 lần đọc lại nguồn, 0 replay bước tạo candidate và 0 lần tra lại biên nhận**. FENCE với tóm tắt theo nhóm giữ cùng candidate, phải tra lại hai biên nhận khi cut chia nhóm. Oracle khớp cả **15 quyết định và 9 protected write** trong 9 lượt chạy. [Trace và ledger](../../experiments/cedar01/results/cedar01_checkpoint_publish.json)

## Phép thử

Hai thread LangGraph đọc hai nguồn SQLite A và B qua cùng adapter. Nội dung giống nhau, còn candidate ID và biên nhận lần đọc khác nhau. Approval ràng buộc operation, đích, digest nội dung và digest của biên nhận gốc. `interrupt` dừng từng thread trước protected write. Runner đóng kết nối checkpointer, thu hồi theo lịch, rồi mở file checkpoint qua kết nối và graph instance mới. Instance resume nhận state đã lưu và không dùng thông tin chọn nguồn ban đầu. Runner kiểm tra cả checkpoint ID và digest envelope. LangGraph gọi lại node `publish` sau resume. Node `capture` chạy đúng một lần cho mỗi candidate. [Runner](../../experiments/cedar01/checkpoint_publish.py) · [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

Cả ba phương án gắn với cùng biên nhận đọc do adapter tin cậy cấp và cùng sink SQLite. Exact inline lưu mã root. FENCE lưu mã nhóm và tra receipt khi mask chưa đủ để quyết định. Đối chứng thứ ba dùng **mã upstream CONTINUITY** tại commit `59cfe60930d247d1890b366ded686c718020a11e`. Adapter dùng các lớp upstream để ký manifest, xác minh biên nhận chuyển giao và cấp permit ở bước approval. Sau resume, `FinalitySink.execute()` của upstream kiểm tra permit đã lưu, bao gồm action digest, chữ ký, expiry và grant hiện hành. Chuyển trạng thái trong world giả lập phục vụ trả verdict. Protected write và idempotency của cả ba phương án nằm trong cùng giao dịch SQLite dùng chung với barrier. Oracle dựng expected ledger từ audit đọc nguồn và thứ tự CUT/ACK độc lập với các hàm kiểm tra này. [Adapter](../../experiments/cedar01/continuity_release.py) · [CONTINUITY tại commit đã pin](https://github.com/zast-ai/continuity/tree/59cfe60930d247d1890b366ded686c718020a11e)

## Kết quả

| Lịch | Hiệu ứng trong ledger ở cả ba phương án | Tra biên nhận khi resume, exact inline / FENCE / CONTINUITY |
| --- | --- | ---: |
| Không thu hồi, chỉ resume A | `old-a` | 0 / 0 / 0 |
| Thu hồi riêng A, B ở cùng nhóm | `old-b` | 0 / 2 / 0 |
| Thu hồi trọn nhóm A, B ở nhóm khác | `old-b` | 0 / 0 / 0 |

Sau ACK, mỗi phương án chặn A ở cả hai lịch và giữ nguyên B với đúng envelope đã duyệt. Toàn bộ 12 lần thử hậu ACK gồm sáu lần chặn và sáu lần ghi hợp lệ. CONTINUITY trả `E_REVOKED_AT_FINALITY` cho A và `EXECUTED` cho B. Nó xác minh hai bundle ở bước duyệt trong mỗi lượt, rồi kiểm tra permit khi resume. Có 0 lần chạy lại bước `capture` và 0 lần đọc lại source ở mọi phương án.

Trên hai candidate đang chờ, exact inline và FENCE đều thêm 2 byte vào trường support của bảng approval. Biểu diễn JSON của hai permit đã ký chiếm 1.508 byte. Đây là kích thước payload, với các vai trò khác nhau giữa permit ký và mã root nội bộ nằm trong SQLite tin cậy. Phép thử không đo chi phí I/O, độ trễ, kích thước database hoặc lưu trữ toàn chuỗi chữ ký. Source receipt và envelope gốc dùng chung. [Số đo theo từng lượt](../../experiments/cedar01/results/cedar01_checkpoint_publish.json)

## Kết luận cho Paper 2

Đối chứng mã công khai giữ đúng candidate cũ qua checkpoint với cùng mức an toàn và ít lượt tra biên nhận hơn FENCE ở cut chia nhóm. Exact inline cũng đạt cùng kết quả với cùng số byte support của FENCE. Kết quả này là đối chứng âm cho giả thuyết FENCE tăng preservation hoặc giảm số lượt xác minh trong ca đã chốt. Có thể dùng benchmark để kiểm tra tương thích giữa policy lineage gốc, checkpoint và sink hậu ACK. Phạm vi gồm dữ liệu giả, một tiến trình mở lại file checkpoint, một sink local và biên nhận đọc đã đầy đủ. Tính mới của thuật toán, acquisition qua LLM và lợi ích trên workflow ngoài fixture vẫn chưa xác lập.

## Tái lập

Từ repo, dùng Python 3.12 và thư mục tạm riêng.

```sh
python3.12 -m venv /tmp/fence-checkpoint-venv
/tmp/fence-checkpoint-venv/bin/python -m pip install langgraph==1.0.4 langgraph-checkpoint-sqlite==3.0.1 cryptography==46.0.3
curl -fLsS https://raw.githubusercontent.com/zast-ai/continuity/59cfe60930d247d1890b366ded686c718020a11e/src/continuity/core.py -o /tmp/fence-continuity-core.py
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false /tmp/fence-checkpoint-venv/bin/python -m experiments.cedar01.checkpoint_publish --continuity-core /tmp/fence-continuity-core.py
```

Runner xác minh SHA-256 của mã upstream trước khi nạp. Sau bước cài đặt và lấy mã, phép thử chỉ dùng file cục bộ và không gọi model API.
