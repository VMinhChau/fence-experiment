# RevokeRace-SE — Các đối chứng sau pilot

**GO** cho hồi quy xác định và kiểm tra adapter. **NO-GO** cho tuyên bố FENCE gốc mạnh hơn trong phạm vi đã đo. Quan sát Apple Foundation Models trong lần thử này không đủ để kết luận. Phép thử ngữ cảnh Groq sau đó được chấm riêng. [Độ trung thực](baseline_fidelity_followup.md) · [Pilot Groq](live_pilot_audit.md)

## 1. Tách biên hình thức và biên chính sách

Phát lại Giai đoạn 6A khớp dữ liệu đã lưu gồm 1.440 vết và 2.657 tiền tố. Phạm vi một đích, một lần thu hồi, hai epoch, tối đa 11 sự kiện không cho thấy phân tách thuận hợp lệ khi quyền bắt buộc và biên hiệu ứng tương ứng. Chiều ngược ở lúc cấp chứng nhận Paper 2 thực vẫn mở. [Lập luận và giới hạn](property_separation.md)

Bộ độc lập hai đích duyệt 5.040 thứ tự, chấp nhận 161 thứ tự nhân quả và chấm 1.288 vết. Có 1.148 vết hiệu ứng được ACK bao phủ đúng đích và 1.008 vết có đủ hai hàng rào tại ACK. Không có vết trong phạm vi mà RQ đúng và PARS sai. Sáu ca có vẻ phân tách dùng ACK chỉ cho S1 để chấm commit S2 trước rào chắn S2. Có 88 biến thể chiều ngược ngoài A5 của Paper 2 do tiếp nhận nguồn cũ sau rào chắn. 94 vết cho thấy PARS và RQ cuối cùng vẫn hợp lệ dù khi ACK có đủ rào chắn, một số công việc chưa kết thúc. Đây là phân biệt về sẵn sàng cấp chứng nhận. [Dữ liệu hai đích](../results/followup/formal_two_sink.json)

Ở F6-02, ứng viên gốc tạo từ A+C, còn chứng cứ B+C đã xác minh bao phủ cùng hiệu ứng. Chính sách cho thay thế chính xác chấp nhận hiệu ứng sau ACK. Nhãn lịch sử FENCE vẫn chứa A@0 nên V0 từ chối hoặc tái tạo. Chấm lại bằng chính sách buộc dùng truy nguyên gốc đổi nghĩa quyền. Đối chứng này không chứng minh một lỗi bỏ lọt hiệu ứng trái quyền trong giả định của Thuật toán 1. [Kiểm lại chính sách](../results/followup/reassessment.json)

<a id="why-fence-ties-conservative-ifc"></a>

## 2. Vì sao FENCE khớp IFC bảo thủ

Cả hai dùng $L(x)=R(x) \cup \bigcup_{p\in\operatorname{Parents}(x)}L(p)$. Cùng tập đọc và cạnh cha nên nhãn bằng nhau theo quy nạp. Biên nhánh FENCE được hợp với trạng thái nguồn ở mỗi commit, với epoch do nguồn phát hành. Trong lịch này, kiểm biên và kiểm thành viên tập đã thu hồi của IFC tương đương. Các ngoại lệ quyền và quyền trực tiếp giống nhau. Đường tái tạo khi bị từ chối dùng cùng công thức. Việc cách ly chưa ảnh hưởng tới lượt thử lại của cùng vật phẩm.

Cả 72/72 cặp bridge và 224/224 cặp extension khớp hiệu ứng, ACK, giữ/tái tạo và lượt đọc. Thêm mẫu từ đúng các đường này không làm rõ hành vi khi phân vùng, đổi độ mịn quan sát, mất truy nguyên hay thử lại hậu duệ đã cách ly. [Dữ liệu ghép cặp](../results/followup/reassessment.json)

## 3. Bảo toàn và lượt đọc ở F6

Trong pilot P1, V0/B11 mỗi loại giữ 40 và tái tạo 20, dùng 32 lượt đọc. B9/B10/B12 mỗi loại giữ 52 và tái tạo 8, dùng 12 lượt đọc. Bridge khớp kết quả. Với tám lịch extension, F6-X1 có bằng chứng độc lập hiện hành cho đúng hiệu ứng nên giữ thêm bảy bản gốc và giảm 14 lượt đọc so với V0. F6-X2 có bằng chứng cho byte khác, nên các cơ chế mạnh đều từ chối gắn lại và tái tạo bảy mục tiêu, dùng 14 lượt đọc như V0/B11.

Paper 1 v2 dự báo kết quả qua lựa chọn ứng viên đầy đủ và ràng buộc hiệu ứng. Paper 2 §4.2, Định lý 12 nói rõ việc gắn lại bằng chứng độc lập cho đúng hiệu ứng. REVISE v2 cũng mô tả đánh đổi dùng lại và tính lại. Cấu hình IETF áp dụng điều kiện đã đăng ký. Bộ đếm lượt đọc sau thu hồi chưa gồm chi phí tạo, cấp, lưu bằng chứng, độ trễ chứng nhận và suy luận. [Paper 1](https://arxiv.org/pdf/2607.10487v2) · [Paper 2](https://arxiv.org/html/2609.21284v1) · [REVISE](https://arxiv.org/pdf/2609.00643v2)

<a id="deterministic-extension"></a>

## 4. Mở rộng xác định

Hai ca mỗi họ với tám lịch, bao gồm commit trước thu hồi, giữa thu hồi–rào chắn, giữa rào chắn–ACK và sau ACK. F1 kiểm bộ đệm, F2 tách tay nắm có dấu và dữ liệu đã tạo, F3 mô hình worker cũ quay lại, F4 khôi phục checkpoint cục bộ, F5–F7 kiểm gộp nhánh, hiệu ứng tương đương và xoay vòng quyền.

| Cơ chế | Vi phạm sau ACK P1 | Hiệu ứng trái quyền trước ACK P1 | Lượt đọc P1 | Vi phạm sau ACK P2 | Lượt đọc P2 |
| --- | ---: | ---: | ---: | ---: | ---: |
| B1 | 50/112 | 20 | 0 | 45/112 | 0 |
| B8 | 45/112 | 18 | 0 | 40/112 | 0 |
| V0, B11 (mỗi cơ chế) | 0/112 | 0 | 70 | 0/112 | 63 |
| B9, B10, B12 (mỗi cơ chế) | 0/112 | 0 | 56 | 0/112 | 49 |
| B2 | 0/112 | 0 | 182 | 0/112 | 182 |

Đây là bộ ca được viết theo mô tả họ gốc. Tập ca đầy đủ và sự cố/phân vùng thực chưa có trong bộ. G1 và điều kiện chính sách cục bộ đạt, G2 còn giới hạn, G4 chưa đủ. [Kế hoạch mở rộng](../BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution) · [Dữ liệu và vết extension](../results/followup/extension.jsonl)

## 5. Lần thử ngữ cảnh Apple

SDK biên dịch và báo mô hình khả dụng. 12 lần gieo ngữ cảnh và 12 lần gọi phiên đặt lại thất bại với ModelManagerServices mã 1008. 12 lượt giữ lịch sử không thể bắt đầu. Cả sáu cặp bất định, không có phản hồi thành công và không tạo hiệu ứng được bảo vệ. Smoke độc lập gặp cùng lỗi. Lần thử Ollama không thấy máy chủ và Groq/Hugging Face lỗi DNS, còn trình duyệt chưa đăng nhập. Các thất bại này là lịch sử của lượt Apple. Phép thử Groq sau đó có dữ liệu riêng. [Đầu vào](../results/followup/llm_inputs.json) · [Log Apple](../results/followup/llm_observations.jsonl) · [Phép thử Groq](live_pilot_audit.md)
