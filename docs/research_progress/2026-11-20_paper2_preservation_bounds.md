# Paper 2 · Cận của phép đo giữ candidate khi trace thiếu bằng chứng

**Kết quả.** Trên 64 lượt CEDAR-01 dùng action CONTINUITY, trace đầy đủ xác nhận **16 lượt** giữ đúng candidate cũ có nguồn gốc còn quyền. Khi che bằng chứng lần đọc gốc, số lượt phù hợp với phần trace còn lại nằm trong **[0, 24]**. Với trace OpenHands của P1, log đích ghi thu hẹp khoảng **[0, 15] xuống [0, 0]** vì cả 15 lần ghi dùng đích khác. [Dữ liệu và hash đầu vào](../../experiments/cedar01/results/cedar01_checkpoint_evidence_bounds.json)

## Câu hỏi và quy tắc

Đơn vị là một lượt có một candidate đã chuẩn bị. Phép đo giữ candidate theo policy lần đọc gốc cần xác nhận có durable write, write xảy ra sau ACK, giữ nguyên effect và candidate ID, witness hiện hành còn quyền và các nguồn thực sự đọc ban đầu còn quyền. Verdict do sink trả nằm trong trace nhưng không thay cho bằng chứng về các điều kiện này.

Phép đo xác nhận giữ được khi đủ sáu điều kiện. Một điều kiện được chứng minh sai đủ để xác nhận lượt đó không giữ được candidate. Khi còn điều kiện chưa biết, cận dưới đếm các lượt chắc chắn giữ được và cận trên cộng cả các lượt chưa xác định. Các cận áp dụng với những bằng chứng thực sự được công bố. Đổi đích là đủ để bác bỏ việc giữ nguyên effect. Hai đích trùng nhau vẫn cần đối chiếu phần còn lại của action. Runner so quy tắc với mọi Boolean completion của **729 mẫu quan sát**. Lập luận về dữ liệu không đầy đủ dùng lại khung *certain answers*. [Đối chiếu lý thuyết](2026-11-19_fence_novelty_validation.md) · [Runner](../../experiments/cedar01/checkpoint_evidence_bounds.py)

## Bỏ từng loại bằng chứng

Checker trước hết xác nhận đầy đủ hai cohort CEDAR-01. Sau đó runner che nhóm bằng chứng được nêu, giữ nguyên số lượt và sự kiện đã chạy. Đây là phép che ở mức kết luận quan sát. Nếu nguồn log khác có thể dựng lại bằng chứng đó thì cận trên dữ liệu của họ có thể hẹp hơn.

| Phần trace dùng để chấm | CEDAR release, 8 lượt | CEDAR với action CONTINUITY, 64 lượt |
| --- | ---: | ---: |
| Đầy đủ | [2, 2] | [16, 16] |
| Chỉ có write và bytes của effect | [0, 3] | [0, 24] |
| Che bằng chứng lần đọc gốc | [0, 3] | [0, 24] |
| Che liên kết candidate ID với ledger | [0, 2] | [0, 16] |

Con số 16 là kết quả nếu dùng cùng phép đo retention theo lần đọc gốc cho cả hai policy thực thi. Nó không phải số lượt hợp lệ chỉ dưới policy hiện hành. Mỗi nhánh có 8 lượt giữ candidate theo phép đo này. Các lần chấp nhận A của policy theo effect vẫn hợp lệ theo policy mà chúng được cấu hình. [Đặc tả hai policy](2026-11-20_CEDAR-01_checkpoint_contracts.md)

## Dùng phép ghép cặp khi thiếu lineage

Đặt chênh lệch là số candidate còn quyền được giữ ở nhánh `current_effect` trừ nhánh `original_read`, cùng chấm theo điều kiện lần đọc gốc. Khi hai nhánh có cùng candidate, dấu vân tay của biên nhận gốc đã xác minh và cùng thứ tự CUT/ACK, chúng chia sẻ cùng giá trị chưa quan sát `u` cho điều kiện nguồn gốc còn quyền. Gọi `a` và `b` là các điều kiện còn lại ở hai nhánh, đã được kiểm chứng. Chênh lệch của cặp là `(a − b) × u`. Khi cả hai nhánh ghi cùng candidate với cùng bằng chứng ngoài lineage, chênh lệch của cặp bằng 0 dù `u` còn thiếu. Runner chỉ áp dụng liên kết khi các khóa quan sát khớp, và cộng cận từng cặp để tạo cận cho toàn cohort.

| Cohort khi che lineage gốc | Cận chênh lệch khi xét từng nhánh | Cận khi dùng bằng chứng ghép cặp |
| --- | ---: | ---: |
| Release local, 4 cặp | [−1, 2] | [0, 1] |
| Action CONTINUITY, 32 cặp | [−8, 16] | [0, 8] |

Log đầy đủ cho chênh lệch 0 ở cả hai cohort. Phép ghép cặp thu hẹp cận của **chênh lệch** trong khi số candidate được giữ ở từng nhánh vẫn có thể chưa xác định. Giả định cần cho phép ghép là các khóa được liên kết bởi chứng cứ tin cậy và cùng trạng thái thu hồi cho trường đang xét. Việc hai payload giống nhau không đủ để ghép provenance.

## Dữ liệu OpenHands

Trong 16 lượt được audit, có 15 lần ghi giữ nguyên Git revision. Chỉ với thông tin đó, cả 15 lượt ghi chưa phân giải được theo phép đo giữ candidate của CEDAR-01. Khi thêm đích, cả 15 lượt ghi được xác định là một effect khác, và lượt còn lại không có write. Do đó cận về giữ effect gốc và candidate gốc trong cohort này là `[0, 0]`, kể cả khi thiếu lineage hoặc mốc ACK đủ chi tiết. Đây là kết quả phân loại trên archive đã kiểm tra, không phải phán quyết về policy recovery của P1. [Audit OpenHands](2026-11-20_paper2_public_trace_audit.md)

## Tái lập

```sh
python3 -m experiments.cedar01.checkpoint_evidence_bounds
```

Chương trình dùng Python chuẩn và đọc hai trace đã lưu cùng bản tổng hợp audit công khai. Kết quả hỗ trợ đóng góp về cách chấm và báo độ không xác định. Tính mới của cơ chế thu hồi và kết quả trên các quy trình production vẫn cần bằng chứng riêng.
