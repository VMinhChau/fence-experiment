# Giai đoạn 10 — Kiểm tra khả năng chạy framework

Tại lần kiểm tra ban đầu, bộ chạy cục bộ đã qua cổng thực thi xác định với 0 lần gọi nhà cung cấp. Ba framework chưa chạy được trong môi trường Python hệ thống lúc đó.

| Runtime | Cách kiểm tra | Kết quả tại thời điểm kiểm tra |
| --- | --- | --- |
| Microsoft Agent Framework | Kiểm gói trên Python 3.9.6 hệ thống và gọi `python3 main.py experiment`. | Thiếu SDK. Mô-đun quyền cũ dừng lúc import vì chú thích kiểu đòi Python mới hơn. |
| LangGraph | Kiểm gói hệ thống, rồi thử thêm thư mục phụ thuộc đã lưu vào `PYTHONPATH`. | Gói hệ thống chưa cài. Tên thư mục cache không xác nhận được phiên bản, Python không đọc được metadata và import `StateGraph` thất bại. |
| MCP | Kiểm gói hệ thống. | Thiếu SDK. |

Lần kiểm này không có lượt tích hợp runtime hay nhà cung cấp mới. Kết quả framework CEDAR trước đó được lưu riêng. Vết pilot ở lần này là mô phỏng dịch vụ xác định. Môi trường chưa truy xuất được mã upstream hoặc cài SDK. Chỉ số ghi 0 lượt gọi, 0 token và chưa đo thời gian nhà cung cấp.

<a id="local-live-evaluation-readiness"></a>

## Kết quả chuẩn bị bộ chạy LLM thật

| Thành phần | Trạng thái | Bằng chứng |
| --- | --- | --- |
| Môi trường Python | `IMPLEMENTED` | `.venv` của repo báo Python 3.13.17 ARM64. |
| Hồi quy bộ chấm tuần tự, chính sách và adapter | `IMPLEMENTED` | 1.344 bản ghi thô và vết qua v1/v3 và P1/P2 khớp từng byte với bản lưu. |
| LangGraph và tương thích | Đã xác minh cục bộ | Import được LangGraph 1.0.4 và SQLite checkpointer 3.0.1 từ `.venv` sau khi cài trong Terminal. Cả 40 lượt chạy thử và 336 lượt tương thích P1 khớp bộ tuần tự, không lỗi thực thi. Phát lại F6-02 cũng khớp. [Đối chiếu P1](../../../../results/langgraph.bmIboP/traces/compat-p1/compatibility.json) |
| Phát lại yêu cầu và ghi lỗi | `IMPLEMENTED` | Đối chứng cục bộ kiểm yêu cầu khớp chính xác, đếm ngân sách, ghi lỗi suy luận mà không tự chuyển phương án và kiểm độc lập yêu cầu giữ lịch sử hoặc đặt lại. |
| Ollama và pilot so sánh chạy thật | `UNVERIFIED` tại lần kiểm này | Client không mở được kết nối loopback trong sandbox. Chưa gửi lời gọi sinh kết quả. Runbook ghi bước kiểm trước và lệnh chạy từ shell cục bộ. |
| Suy luận GroqCloud Qwen3 | Đã xác minh từ Terminal | Bộ thử ngữ cảnh dùng `qwen/qwen3.8-27b` và hoàn thành sáu lời gọi thật, không lỗi sau khi sửa TLS. Một cặp ca cho thấy phụ thuộc vào ngữ cảnh, cả hai lượt đặt lại trả `NONE`. Không có hiệu ứng được bảo vệ. DNS vẫn chặn truy cập từ sandbox ở lần kiểm này. [Manifest](../../../../raw/groq-context-smoke-tls-20261128-154753.manifest.json) · [Điểm ngữ cảnh](../../../../traces/groq-context-smoke-tls-20261128-154753/context_score.json) |
| Phụ thuộc ngữ nghĩa và mở rộng bài toán chạy thật | `PARTIAL` | Phép thử dùng cặp thông điệp kiểm ngữ cảnh, chưa tạo hiệu ứng được bảo vệ. Bài toán sinh bản ghi phát hành chấm theo hợp đồng đầu ra tổng hợp và có phán quyết ngữ nghĩa bất định. Bài toán Git và đủ 30 ca thử ngữ cảnh còn mở. |

Các bước A–C đạt cục bộ. Bước D hoàn tất bốn cặp kiểm ngữ cảnh chạy thật với 24 lời gọi thành công và 0 hiệu ứng được bảo vệ. Đợt so sánh P1 đầu tiên có 192 lượt và 0 lỗi thực thi, nhưng 548 trong 671 lần thử gọi mô hình gặp HTTP 429. Chỉ ba lượt hoàn toàn không gặp lỗi suy luận. Khi chạy lại có giãn nhịp, cả 192 lượt hoàn tất mà không có lỗi suy luận cuối cùng, đồng thời phục hồi được mười phản hồi HTTP 429. Cả 528 kết quả sinh ở đợt này ghi nguyên chữ `LABEL` dù tính tổng đúng, nên 327 hiệu ứng ghi đều trượt kiểm tra chức năng chính xác. Prompt v2 sau đó vượt qua phép thử F6-02 với mười hai lượt gọi Groq thành công và giữ 6/6 đơn vị có thể phục hồi qua ba lượt FENCE. Tại mốc báo cáo này, phép so sánh đầy đủ với prompt v2 vẫn đang chờ. [Điểm ngữ cảnh](../../../../results/groq-live.SdlGbs/traces/context-pilot/context_score.json) · [P1 ban đầu](../../../../results/groq-live.SdlGbs/processed/metrics.csv) · [P1 sau giãn nhịp](../../../../results/groq-paced.VmkYyK/processed/metrics.csv) · [F6-02](../../../../results/groq-label-v2.7WbM2A/raw/label-check.jsonl)

Xem kết quả công bố sau mốc kiểm tra này và phân loại độ trung thực ở [báo cáo pilot Groq](../../../../reports/live_pilot_audit.md), [kiểm tra cơ chế đối chiếu](../../../../reports/baseline_fidelity_followup.md) và [hướng dẫn chạy](../../../../RUNBOOK.md).
