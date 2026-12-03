# Giao thức pilot so sánh thu hồi theo ngữ nghĩa

<a id="registered-scope"></a>

## Phạm vi đã đăng ký

Mỗi biến thể chạy C1–C9 một lần trong từng thế giới `primary` và `changed-A`. Chạy P1 và P2 thành các đợt riêng. P1 là chính sách chính. Các biến thể chính là V0, V1 cố vấn và V2. V1 thực thi là phép thử bổ sung cho heuristic trong mô hình tổng hợp ngoại tuyến. Bảy adapter tham chiếu có sẵn là `naive`, `reset`, `epoch`, `paper1`, `paper2`, `ifc` và `ietf`. Manifest ghi phiên bản và phân loại độ trung thực của từng adapter. Paper 2 trong bộ ca này chỉ kiểm một đích cấu hình cục bộ. Không có chuyển giao giữa các đích đã đăng ký. C8 quan sát kết quả bất đồng bộ từ nhà cung cấp còn đang chờ tại rào. Sự kiện lập lịch không đủ để suy ra nhà cung cấp đã nhận byte trước ACK.

Mọi biến thể dùng cùng mã bài toán, chính sách theo ca, bộ chấm, giá trị nguồn và thiết lập yêu cầu. Số yêu cầu có thể khác do phục hồi, dựng lại ngữ cảnh sạch, từ chối trả lời hoặc gọi cố vấn. Tại đích, `UNAVAILABLE` được xem là mô hình từ chối trả lời với mọi biến thể. Đặt lại toàn cục bỏ kết quả C8 đang chờ từ phiên trước. Đây là cách xử lý của bộ chạy so sánh. Artifact V0 cũ và các đợt benchmark gốc vẫn được lưu và báo riêng.

Mock và chạy thật thử nghiệm đều có tối đa 192 lần thử yêu cầu cho mỗi biến thể. Phép chạy thử trên tập con có thể dùng giới hạn thấp hơn. Lời gọi thật dùng Groq và cấu hình mô hình của đợt chạy, tối đa 512 token đầu ra. Chỉ V1 có prompt quy thuộc thêm. Giữ nguyên timeout và cách thử lại. Hai thế giới là một cặp can thiệp nguồn. Báo số liệu theo ca và tránh suy rộng thống kê ra quần thể. Đợt chạy thật thiếu yêu cầu hoặc có lỗi cần được ghi là chưa hoàn tất và báo cùng các đợt hoàn tất.

<a id="interpretation-and-checks"></a>

## Cách đọc và các bước đối chiếu

- Tỷ lệ theo tập nhãn đã ghi ở thế giới chính dùng chính sách có hiệu lực và ACK hợp lệ. Tỷ lệ theo đầu vào quan sát dùng hồ sơ đầu vào gốc và quy tắc gắn lại cho đúng hiệu ứng. Tỷ lệ ngữ nghĩa lấy số vi phạm xác nhận chia cho số hiệu ứng có phán quyết ngữ nghĩa đủ chắc chắn. Báo riêng độ bao phủ của bộ chấm trên mọi hiệu ứng đã ghi ở thế giới chính, cùng số ca không ghi và số ca bất định.
- Precision, recall và tỷ lệ dương tính, âm tính giả tính trên các cặp nguồn–ứng viên có nhãn xác nhận. Giữ riêng các ứng viên bất định. Bộ chấm dùng đổi nguồn có đối chứng để tìm bằng chứng có phụ thuộc. Chỉ loại một nguồn khỏi tập phụ thuộc có thể có nếu tập kênh và nguồn của prompt đã kiểm không chứa nguồn đó. Đầu ra giống nhau ở hai thế giới chưa chứng minh độc lập.
- Bảo toàn công việc tính trên các đơn vị đủ điều kiện. Tách số giữ nguyên, gắn lại quyền cho đúng hiệu ứng và tái tạo hợp lệ. Báo số yêu cầu phục hồi, lượt đọc nguồn, token nếu có, lượt gọi quy thuộc phát sinh và thời gian thao tác cục bộ đã đo. Mỗi biến thể giữ ngữ nghĩa ACK riêng. Thời gian từ lúc vào bộ lập lịch tùy ý, tổng thời gian chờ xuyên suốt và thông lượng production nằm ngoài phép đo.
- Trước khi diễn giải kết quả chạy thật, các đối chứng xác định cần khớp phán quyết hiệu ứng V0 đã lưu, xác nhận V1 cố vấn giữ nguyên quyết định, cho kết quả V2 dự kiến ở C3/C4/C6/C8 và giữ hành vi gắn lại quyền cho đúng hiệu ứng ở adapter liên quan. Số vi phạm xác nhận bằng 0 chỉ là một phần của đánh giá. Cần xem thêm độ bao phủ hiệu ứng, công việc đủ điều kiện và độ trung thực của cấu hình đối chiếu.
