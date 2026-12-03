# Paper 2 · Witness độc lập sau ACK và phạm vi tái sử dụng bằng chứng

**Kết quả.** Một witness C mới và hợp lệ cho cùng action vẫn để ngỏ quyền của nguồn đã đọc khi tạo candidate. Trên **32 cặp policy**, cả hai nhánh đều nhận cùng action và witness. **8 cặp** cho quyết định khác nhau vì nguồn gốc đã bị thu hồi. Khi tính chi phí chấm từ bằng chứng một phần, mục tiêu chênh lệch cần **8 lượt tra** và nhãn từng lượt cần **16 lượt tra** nếu mỗi lịch có phạm vi xác minh riêng. Cho phép dùng lại bằng chứng giữa các lịch cùng workload đưa cả hai về **8 lượt tra**. Trace đầy đủ đưa cả hai về **0 lượt tra bổ sung**. [Trace và phép tính ngân sách](../../experiments/cedar01/results/cedar01_checkpoint_independent_witness.json)

## Thực thi và ground truth

Dùng lại tám ca benign giả lập do CONTINUITY xây dựng, gồm sáu action body phân biệt. CEDAR-01 cung cấp các lần đọc, checkpoint LangGraph, lịch CUT/ACK và sink SQLite. A, B và C cung cấp cùng action bytes. Hai candidate `old-a` và `old-b` giữ hai biên nhận gốc phân biệt. Sau `ACK(A)`, ba lịch thực hiện lần đọc C qua adapter để cấp witness hiện hành trước khi resume. Sink ghi sự kiện đọc C vào journal cùng giao dịch tạo biên nhận. Resume nạp candidate đã lưu với cùng ID và effect đã duyệt, với số lượt chạy lại node capture bằng 0.

| Lịch sau `ACK(A)` | Current effect | Original read | Số lần ghi trên 8 cặp |
| --- | --- | --- | ---: |
| Giữ `old-a`, cấp witness từ C | Ghi | Từ chối vì A đã mất quyền | 8 |
| Giữ `old-b`, cấp witness từ C | Ghi | Ghi vì B còn quyền | 16 |
| Giữ `old-b`, cấp witness từ C rồi `ACK(C)` trước commit | Từ chối vì C đã mất quyền | Từ chối vì C đã mất quyền | 0 |
| Giữ `old-b`, dùng chính biên nhận gốc B làm witness | Ghi | Ghi | 16 |

Checker riêng xác nhận **64/64 quyết định**, **40 lần ghi bền** và **48 lần đọc witness C sau ACK**. Checker dùng manifest action cùng lịch đã đăng ký riêng để xác minh thứ tự sự kiện, biên nhận, grant trước và sau rebind, lý do quyết định và ledger. Trong 40 lần ghi, 32 thỏa điều kiện retention theo lần đọc gốc, chia đều hai nhánh. Tám lần ghi của `old-a` hợp lệ theo current-effect policy và thất bại theo tiêu chí original-read. [Runner](../../experiments/cedar01/checkpoint_independent_witness.py) · [Checker](../../experiments/cedar01/checkpoint_contracts_checker.py)

## Lượt tra phụ thuộc vào bằng chứng auditor được dùng

Trong mô hình offline, auditor có bằng chứng về commit, effect, candidate, frontier và liveness của witness hiện hành. Các liên kết đã xác minh giữa witness và lần đọc gốc đều được sử dụng khi phép chiếu giữ liên kết. Liveness gốc ngoài các liên kết đó là một câu trả lời có thể tra thêm từ archive. Thông tin gắn sẵn root gốc vào candidate, gồm payload của biên nhận và grant cũ trong trace gỡ lỗi, thuộc chế độ trace đầy đủ. Tên ca và mã root trong fixture là ground truth của checker. Phép tính theo access model chỉ sử dụng quan hệ đồng nhất đã xác minh và không dùng các tên đó để suy ra root. Số liệu đếm đơn vị tra logic, mỗi đơn vị có cùng chi phí trong mô hình.

| Phạm vi bằng chứng | Tra để chấm từng lượt | Tra để biết chính xác chênh lệch |
| --- | ---: | ---: |
| Phạm vi từng cặp, che liên kết giữa witness và biên nhận gốc | 24 | 8 |
| Phạm vi từng cặp, giữ liên kết | 16 | 8 |
| Giữ liên kết và dùng chung liveness giữa các lịch cùng workload | 8 | 8 |
| Trace đầy đủ đã có | 0 | 0 |

Trong từng lịch, biên nhận gốc B và biên nhận C khác nhau. Các cặp dùng lại chính biên nhận B tự giải được 16 nhãn. Với C, tám cặp `old-b` cần tra B nếu phải chấm từng lượt. Hai nhánh cùng ghi nên chúng triệt tiêu trong chênh lệch. Nếu cùng một workload cho phép tái sử dụng bằng chứng với cùng candidate, fingerprint biên nhận gốc và thứ tự CUT/ACK, đối chứng dùng chính B làm witness cũng giải được tám cặp B/C. Việc tái sử dụng này cần cùng ngữ cảnh thẩm quyền để diễn giải một bằng chứng liveness ở cả hai lịch. Chênh lệch retention theo lineage gốc là **0** sau khi có bằng chứng cần thiết.

Kết quả bổ sung cho Paper 2 một phép thử tái lập để phân biệt giữ effect với giữ candidate còn quyền theo lần đọc gốc, đồng thời cho thấy phép so số lượt tra phải ghi rõ phạm vi dùng lại bằng chứng. CEDAR-01 mô phỏng scope thẩm quyền tại một sink. Kết quả chưa xác lập cơ chế enforcement mới hoặc lợi ích về độ trễ, I/O và chi phí runtime.

## Tái lập

Chạy checker và phép tính offline từ thư mục gốc của repo bằng Python chuẩn.

```sh
python3 -m experiments.cedar01.checkpoint_contracts_checker \
  experiments/cedar01/results/cedar01_checkpoint_independent_witness.json \
  --reference experiments/cedar01/fixtures/continuity_benign_actions.json --independent-witness
python3 -m experiments.cedar01.checkpoint_evidence_budget \
  --independent-witness-trace experiments/cedar01/results/cedar01_checkpoint_independent_witness.json
```

Để chạy lại LangGraph, dùng Python 3.12 và hai file CONTINUITY đã pin theo [thiết lập cohort chuyển giao](2026-11-20_CEDAR-01_checkpoint_transfer.md#tái-lập).

```sh
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false /tmp/fence-checkpoint-venv/bin/python \
  -m experiments.cedar01.checkpoint_independent_witness \
  --continuity-core /tmp/fence-continuity-core.py \
  --continuity-experiment /tmp/fence-continuity-experiment.py
```
