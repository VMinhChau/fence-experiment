# Ngữ nghĩa chính sách thu hồi

**P1** yêu cầu quyền hiện hành. Sau lần cắt quyền tại nguồn, epoch đã bị thu hồi không thể cấp quyền ghi nếu thao tác còn bắt buộc dùng epoch đó. Chứng cứ độc lập đã xác minh cho đúng hiệu ứng chỉ thay được căn cứ cũ trong những ca đã đăng ký cách thay thế như vậy. Phụ thuộc bắt buộc vẫn phải được kiểm, kể cả khi nhãn của nó bị xóa. Khi tái tạo, hệ thống đọc lại đầu vào còn quyền rồi sinh ra ứng viên mới. Các lần đọc lịch sử vẫn có mặt trong vết kiểm toán.

**P2** chỉ thu hồi truy cập trực tiếp khi ca thử cấp quyền rõ ràng để tiếp tục dùng kết quả đã tạo. Quyền dùng tiếp giới hạn theo tác vụ tổng hợp, người nhận và mục đích. Tham chiếu trực tiếp có epoch cũ vẫn bị từ chối. Trong các ca còn lại, P2 kiểm quyền hiện hành ở nguồn như P1. Mã chính sách độc lập với tên Paper 1 và Paper 2. Kết quả hai chính sách được báo riêng.

Sự kiện `request` có thẩm quyền ghi nhận ý định thu hồi. Sự kiện `cut` tại gốc thu hồi A@0 hoặc D@0 trong pilot. Sau đó, hệ thống dựng rào tại đích ghi tuần tự và adapter có thể phát ACK theo phạm vi tương ứng. Hiệu ứng tuyến tính hóa khi ghi thêm vào sổ đáng tin, trong cùng bước lập lịch với lần kiểm quyền cuối. Không thể xen một sự kiện khác giữa lần kiểm và lần ghi. Báo riêng ACK tại nguồn, ACK tại đích và ACK quiescence tổng hợp của Paper 2. Tỷ lệ vi phạm sau ACK (PAV) dựa trên ACK hợp lệ quan sát được. ACK thiếu hoặc sai được tính vào chỉ số khả dụng. Đối chứng xác định tách hiệu ứng lỗi thời trước và sau ACK.

Cấu hình kiểm thử để ngoài phạm vi bảo lưu có hạn, hiệu ứng không thể đảo ngược, sử dụng thông tin xác thực ở dịch vụ ngoài và kho phân tán. Đặc tả CEDAR-01 v1 là một phạm vi độc lập.
