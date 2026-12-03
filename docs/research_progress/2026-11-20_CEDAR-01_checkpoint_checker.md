# CEDAR-01 · Kiểm chứng độc lập benchmark hai policy

**Kết quả.** Checker độc lập xác nhận **8/8 lượt chạy và 3 lần ghi**, đồng thời phát hiện **12/12 trace đối chứng có lỗi**. Với chính tập đối chứng đó, chỉ chấm verdict bỏ sót 6 ca và chỉ chấm payload đã ghi bỏ sót 4 ca. Ca đổi candidate B thành A trong ledger, giữ nguyên effect bytes và verdict, qua được cả hai cách chấm rút gọn. [Kết quả theo từng ca](../../experiments/cedar01/results/cedar01_checkpoint_contracts_checker.json)

## Thiết kế checker

Checker chạy offline từ JSON của phép thử LangGraph. Nó tự dựng approval envelope và digest từ business rule và fixture đã đăng ký, đối chiếu receipt tại biên đọc, và kiểm tra toàn bộ thứ tự CUT/ACK, rebind và attempt. Policy xác định verdict và expected ledger. Ledger phải khớp đồng thời candidate ID, effect ID, bytes và số thứ tự sự kiện. Checker cũng đòi đủ hai policy cho từng ca. Nó cho cùng kết quả khi loại mọi summary và oracle do runner xuất. [Checker Python chuẩn](../../experiments/cedar01/checkpoint_contracts_checker.py) · [Trace gốc](../../experiments/cedar01/results/cedar01_checkpoint_contracts.json)

Các ca đối chứng sửa từng bản sao của trace đã lưu. Chúng gồm chấp nhận nguồn gốc đã thu hồi, chấp nhận witness hiện hành đã thu hồi, chấp nhận khi thiếu rebind, từ chối candidate độc lập, tráo candidate cùng bytes, thiếu write, lặp write, thừa attempt, đổi thứ tự ACK, đổi đích, đổi lineage và đổi policy chấm. Với đổi đích và đổi lineage, bản sao còn cập nhật digest tương ứng để thử kiểm tra ngữ nghĩa. Phép kiểm tra bổ sung phát hiện việc thay một nhánh trong cặp bằng bản sao của nhánh còn lại. Đây là kết quả trên các biến thể trace giả lập được thiết kế trước khi chạy checker. [Danh sách đối chứng có thể chạy](../../experiments/cedar01/checkpoint_contracts_controls.py)

| Phép chấm | Phát hiện trong 12 trace đối chứng |
| --- | ---: |
| Verdict của attempt | 6/12 |
| Bytes trong effect ledger | 8/12 |
| Checker đầy đủ | 12/12 |

Ca thêm attempt sau một write hợp lệ cho thấy oracle trong runner trước đây có thể trả kết quả từ attempt đầu tiên. Runner giờ kiểm tra có đúng một attempt và attempt đó là sự kiện cuối của ca này. Checker riêng vẫn kiểm tra toàn bộ trace từ file và có thể dùng mà không cần LangGraph, CONTINUITY hoặc model API.

## Phần đóng góp

Tập ca, trace và checker tạo thành một artifact có oracle riêng cho hai policy. Ví dụ cùng bytes cho thấy một benchmark sau thu hồi có thể đếm nhầm **giữ effect hợp lệ** thành **giữ candidate độc lập** nếu bỏ qua identity. Việc dùng checker độc lập và trace đối chứng đã có tiền lệ trong P2. Phần kiểm chứng ở đây tập trung vào policy lần đọc gốc và đối chiếu cả identity lẫn effect sau khi resume qua LangGraph. Tập lỗi nhỏ và giả lập. Kết quả đo độ nhạy của checker trên chính tập đó. Nó chưa đánh giá khả năng xác thực telemetry của nhà cung cấp hoặc tính mới của một cơ chế thu hồi. [P2, §8.3](https://arxiv.org/html/2609.21284v1#S8.SS3) · [Thiết kế hai policy](2026-11-20_CEDAR-01_checkpoint_contracts.md)

## Tái lập

Từ thư mục gốc repo, dùng Python 3 và trace đã lưu.

```sh
python3 -m experiments.cedar01.checkpoint_contracts_checker
python3 -m experiments.cedar01.checkpoint_contracts_controls
```

Cả hai nhận đường dẫn trace thay cho file mặc định. Checker trả exit code 0 nếu toàn bộ cặp đạt, 1 nếu có lỗi đối chiếu và 2 nếu file sai định dạng hoặc không đọc được. Runner LangGraph để tạo trace mới được mô tả trong [báo cáo hai policy](2026-11-20_CEDAR-01_checkpoint_contracts.md#tái-lập).
