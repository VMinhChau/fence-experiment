# CEDAR-01 · Kiểm định hai policy trên workload CONTINUITY

**Kết quả.** Oracle độc lập xác nhận **64/64 quyết định và 24 lần ghi** trên tám ca hợp lệ của CONTINUITY, với sáu action khác nhau về bytes. Hai policy khác quyết định ở **8/32 cặp**, đều là ca A cũ nhận bằng chứng hiện hành của B sau ACK. Checker còn phát hiện **8/8 lần tráo candidate** khi payload và verdict giữ nguyên. [Trace và ca đối chứng](../../experiments/cedar01/results/cedar01_checkpoint_transfer.json)

## Chọn và cố định workload

Dùng `core.py` và `experiment.py` từ commit `59cfe60930d247d1890b366ded686c718020a11e`. Trước khi chạy, lấy seed đầu tiên đã đăng ký của hai họ `benign` và `benign_external` ở mỗi domain `workspace`, `finance`, `devops` và `multiagent`. Đây là tám ca giả lập do nhóm CONTINUITY thiết kế, gồm `email.send`, `payment.transfer`, `deploy.release` và `agent.delegate`. Hai họ trong `finance` và `multiagent` có cùng action bytes với các đường xác minh khác nhau. Mỗi ca đi qua verifier và simulated finality nguyên gốc thành công trước khi được ghi vào manifest tham chiếu riêng. Manifest giữ toàn bộ action sau chuẩn hóa đích, gồm operation, resource, destination, parameters và tool manifest. [Mã CONTINUITY đã pin](https://github.com/zast-ai/continuity/tree/59cfe60930d247d1890b366ded686c718020a11e) · [Manifest](../../experiments/cedar01/fixtures/continuity_benign_actions.json)

Phần bổ sung của CEDAR-01 tạo hai lần đọc cùng action trên hai root A/B, giữ receipt gốc ngoài effect, và áp bốn lịch checkpoint/cut/rebind của benchmark trước. Adapter ràng buộc receipt vào context đã ký và dùng upstream để xác minh lại mỗi permit. Runner kiểm tra bytes của action upstream và action đã duyệt khớp nhau. Toàn bộ thao tác được đánh giá qua world giả lập và ledger SQLite local. Hai root, lịch thu hồi và chính sách yêu cầu lần đọc gốc là fixture của CEDAR-01. [Runner](../../experiments/cedar01/checkpoint_transfer.py) · [Thiết kế ghép cặp](2026-11-20_CEDAR-01_checkpoint_contracts.md)

## Kết quả ghép cặp

| Lịch trên mỗi workload | `current_effect` | `original_read` |
| --- | --- | --- |
| A cũ, B cung cấp bằng chứng hiện hành | Giữ A ở 8/8 ca | Chặn A ở 8/8 ca |
| B cũ, B vẫn còn quyền | Giữ B ở 8/8 ca | Giữ B ở 8/8 ca |
| B mất quyền sau rebind | Chặn ở 8/8 ca | Chặn ở 8/8 ca |
| A cũ, giữ witness A | Chặn ở 8/8 ca | Chặn ở 8/8 ca |

Mỗi cặp dùng cùng source receipt, bytes của action, checkpoint protocol, native finality và lịch thu hồi. Sự khác nhau ở tám cặp thuộc lịch đầu đo tác động của điều kiện lần đọc gốc. Tỷ lệ 8/32 đến từ thiết kế bốn lịch cho mỗi workload. Nó mô tả tập ca này. Mỗi lần ghi được kiểm cả candidate ID, action bytes và thứ tự. Không lượt nào phải đọc lại action từ nguồn trong lúc resume.

Checker offline lấy dữ liệu tham chiếu từ manifest riêng. Trên mỗi workload, đổi ledger từ `old-b` thành `old-a` và giữ mọi byte khác. Checker bắt đúng lỗi identity trong cả tám bản sao. Cách chỉ nhìn verdict và cách chỉ nhìn bytes trong payload đều cho qua cả tám bản sao. Các bản sao dùng để đánh giá checker sau khi chạy, tách khỏi 64 lượt thực thi.

## Phần đóng góp

Kết quả mở rộng artifact kiểm định hậu ACK từ ca `ready` sang các action do một công trình khác định nghĩa, trên cả input trực tiếp và input cần typed release. Nó cho thấy phép đo giữ đúng candidate có thể kiểm chứng riêng trên nhiều dạng effect với cùng oracle và cùng lịch. Nguồn độc lập ở đây cung cấp action và quy tắc xác minh upstream. Thử nghiệm bổ sung vẫn là một lần chạy kiểm soát trên dữ liệu giả và một sink local. Tính mới của cơ chế FENCE và khả năng khái quát sang các workload thu hồi thực tế vẫn cần bằng chứng.

## Tái lập

Dùng môi trường Python 3.12 và `core.py` theo [hướng dẫn LangGraph](2026-11-20_CEDAR-01_langgraph_checkpoint.md#tái-lập), rồi chạy từ repo.

```sh
/tmp/fence-checkpoint-venv/bin/python -m pip install numpy==2.3.5 pandas==2.2.3
curl -fLsS https://raw.githubusercontent.com/zast-ai/continuity/59cfe60930d247d1890b366ded686c718020a11e/src/continuity/experiment.py -o /tmp/fence-continuity-experiment.py
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false /tmp/fence-checkpoint-venv/bin/python -m experiments.cedar01.checkpoint_transfer --continuity-core /tmp/fence-continuity-core.py --continuity-experiment /tmp/fence-continuity-experiment.py
python3 -m experiments.cedar01.checkpoint_contracts_checker experiments/cedar01/results/cedar01_checkpoint_transfer.json --reference experiments/cedar01/fixtures/continuity_benign_actions.json
```

Runner xác minh hash của cả hai file upstream. Checker offline chỉ dùng Python chuẩn và từ chối tập thiếu ca hoặc lặp một nhánh trong cặp. Nó đối chiếu trực tiếp với manifest đã cố định thay vì verdict do runner tự báo.
