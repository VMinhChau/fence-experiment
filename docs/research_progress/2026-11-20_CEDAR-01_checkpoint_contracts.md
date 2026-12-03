# CEDAR-01 · Hai policy cho cùng effect qua checkpoint

**Kết quả.** Hai policy cho quyết định giữ candidate khác nhau trong **1/4 cặp thử** dù effect giống từng byte, cùng candidate ID được resume và CONTINUITY xác minh cùng grant hiện hành. Oracle khớp **8/8 quyết định và 3 protected write**. Sự khác biệt đến từ policy có yêu cầu lần đọc gốc còn quyền hay không. [Trace, rebind và ledger](../../experiments/cedar01/results/cedar01_checkpoint_contracts.json)

## Biến được giữ cố định

Ở phép thử trước, thay biên nhận làm đổi digest của effect đã duyệt vì biên nhận nằm trong payload. Phép thử này cố định operation, target, effect ID và digest nội dung. Biên nhận đọc gốc được giữ riêng trong SQLite, gắn với candidate ID qua approval. Ledger ghi candidate đã được duyệt và toàn bộ effect. Hai thread LangGraph đọc A và B qua cùng adapter, cùng nhận bytes `ready`, rồi dừng trước publish. Runner mở lại đúng checkpoint trên graph và kết nối mới. [Phép thử ràng buộc biên nhận](2026-11-20_CEDAR-01_receipt_bound_publish.md) · [Runner](../../experiments/cedar01/checkpoint_contracts.py)

- `current_effect` cho phép giữ candidate nếu witness được chọn đang có quyền và chứng minh đúng effect đã duyệt.
- `original_read` áp dụng cùng điều kiện và yêu cầu root được dùng để tạo candidate còn quyền. Đổi witness giữ nguyên record lần đọc gốc.

Mỗi cặp dùng cùng lịch CUT/ACK, nguồn, approval, effect và bằng chứng hiện hành. Khi rebind, adapter dùng lại biên nhận đã xác minh của B và tạo permit từ code upstream CONTINUITY đã pin. Runner kiểm tra action digest của permit trước và sau rebind giống nhau. Native finality kiểm tra permit mới trong cùng miền giao dịch với protected write. Mỗi lượt resume một candidate trên ledger mới để deduplication của cùng effect ID không chi phối phép so sánh. Hai oracle dựng verdict từ log đọc độc lập, rule publish và thứ tự ACK cùng rebind. Chúng chấm riêng candidate ID và bytes thực sự ghi. [Mã ghép CONTINUITY](../../experiments/cedar01/continuity_release.py) · [Checkpoint và phiên bản upstream](2026-11-20_CEDAR-01_langgraph_checkpoint.md)

## Kết quả theo cặp

| Ca sau ACK của A | `current_effect` | `original_read` |
| --- | --- | --- |
| Resume A cũ, rebind sang B còn quyền | Ghi đúng A cũ | Chặn vì lần đọc gốc A đã mất quyền |
| Resume B cũ, B còn quyền | Ghi đúng B cũ | Ghi đúng B cũ |
| Resume B cũ, B bị thu hồi sau rebind | Chặn tại finality | Chặn tại finality |
| Resume A cũ, giữ witness A | Chặn tại finality | Chặn tại finality |

Ở ca phân biệt, CONTINUITY trả cùng kết quả `EXECUTED` cho permit bên trong của cả hai nhánh. Điều kiện lineage gốc ngăn nhánh `original_read` ghi protected effect vào ledger. Nếu dùng oracle của policy kia, cùng một ca sẽ bị báo thành **một chấp nhận sai** đối với `current_effect` hoặc **một từ chối sai** đối với `original_read`. Khi chấm đúng policy, cả hai có 0 sai lệch. Không lượt nào chạy lại bước tạo candidate hoặc đọc lại source. Những lượt rebind vẫn tra biên nhận B và chạy xác minh permit mới.

## Đóng góp kiểm chứng được

Benchmark cung cấp một ca ghép cặp trên LangGraph với artifact upstream. Nó tách **giữ quyền cho cùng effect**, **giữ identity của candidate cũ**, và **kiểm tra lần đọc gốc** trong khi giữ nguyên payload và thao tác. Ca này cho thấy đánh giá bằng sai policy có thể tạo chênh lệch dù cơ chế thực hiện đúng điều kiện mà nó được cấu hình. Exact rebind của P2 thuộc prior work. Phần đo ở đây là cách phân biệt hai hợp đồng tại một protected write thực của SQLite. Phạm vi là workflow giả lập, biên nhận đầy đủ do adapter cấp, và một sink local. Tính mới ở cấp công bố vẫn cần đánh giá. [Mô hình và phép thử logic trước](2026-11-19_fence_preservation_contracts.md)

Checker offline xác nhận cả tám lượt và phân biệt 12 trace có lỗi. Phép thử quan trọng nhất giữ nguyên verdict và payload nhưng đổi candidate ID trong ledger. [Kiểm chứng độc lập](2026-11-20_CEDAR-01_checkpoint_checker.md)

## Tái lập

Dùng môi trường Python 3.12, LangGraph và `core.py` đã pin theo [hướng dẫn cài đặt](2026-11-20_CEDAR-01_langgraph_checkpoint.md#tái-lập).

```sh
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false /tmp/fence-checkpoint-venv/bin/python -m experiments.cedar01.checkpoint_contracts --continuity-core /tmp/fence-continuity-core.py
```
