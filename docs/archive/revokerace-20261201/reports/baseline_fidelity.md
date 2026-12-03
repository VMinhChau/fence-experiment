# Độ trung thực của các cơ chế đối chiếu trong pilot ban đầu

Trước pilot, bộ kiểm thử cục bộ đạt **12 test đối chiếu cơ chế** và **13 test bộ chấm độc lập** trên Python 3.9.6. Lệnh chạy là `python3 -B -m unittest discover -s tests -v`. Các test kiểm tra từng quy tắc trong [đặc tả nguồn](../../../../reports/baseline_specifications.md).

| Cơ chế | Độ trung thực | Hành vi đã kiểm chứng cục bộ | Giới hạn |
| --- | --- | --- | --- |
| B1 · Thu hồi đơn giản | `REPRODUCED` | Sau khi cắt quyền tại nguồn, bản nháp đã tạo vẫn có thể ghi nếu thao tác không gọi lại nguồn. | Đối chứng âm cục bộ. |
| B2 · Đặt lại toàn cục | `REPRODUCED` | Bỏ công việc cũ và cho phép tái chạy từ dữ liệu còn quyền. | Mô phỏng tuần tự. |
| B8 · Rào chắn epoch cổ điển | `REPRODUCED` | Từ chối tham chiếu có dấu epoch đã hết hiệu lực. Nội dung thông thường không mang dấu vẫn được cho qua. | Đối chứng âm cục bộ. |
| FENCE | `REPRODUCED` | Hợp tập nhãn, cập nhật biên epoch, lấy max khi gộp nhánh, dựng rào ở đích, cách ly và tái chạy. | Thuật toán gốc trong pilot tuần tự. Chưa xác minh lưu bền khi triển khai, rào nhiều tiến trình ghi hay phân vùng mạng. Quyền dùng tiếp trong P2 là phần mở rộng chính sách của adapter. |
| B9 · Paper 1 v2 | `APPROXIMATION` | Kiểm nguyên bộ chứng cứ năm phần. Từ chối khi thiếu phần, quyền đã hết hiệu lực hoặc chứng cứ gắn sai hiệu ứng. Ứng dụng có thể tạo ứng viên mới đủ căn cứ. | Mô hình hóa các phần chứng cứ bằng giá trị boolean đáng tin và epoch nguồn. Chưa xác minh mã hay thực nghiệm gốc. Pilot không chạy bảo lưu có hạn của v2. |
| B10 · Paper 2 v1 | `APPROXIMATION` | Cắt quyền, dựng rào cục bộ, đối soát đúng tập token đã đăng ký, kiểm các phụ thuộc bắt buộc, tập chứng cứ đủ tối tiểu hiện hành và gắn lại quyền cho đúng hiệu ứng. | Một kênh tổng hợp chỉ chuyển nội dung, không tự tạo hiệu ứng. Chưa xác minh việc kết hợp chứng cứ từ các nhà cung cấp, chữ ký, chứng nhận triển khai thật hay runner gốc. |
| B11 · IFC bảo thủ và tái tạo | `REPRODUCED` | Kế thừa tất cả nhãn đầu vào quan sát được, kể cả đầu vào điều khiển mô hình hóa dưới dạng lần đọc. Cho phép tạo lại từ đầu vào còn quyền. | Khớp định nghĩa đối chứng tổ hợp cục bộ. CaMeL và REVISE là công trình liên quan. |
| B12 · Internet-Draft Phần 9/10 | `APPROXIMATION` | Yêu cầu rào đúng phạm vi, chứng cứ hiện hành cho đúng hiệu ứng và khớp người nhận, mục đích, thao tác, thế hệ tài nguyên thực tế. | Cấu hình tham chiếu cho tiết lộ cục bộ. Chưa xác minh tuân thủ toàn bộ bản thảo, quản lý thông tin xác thực, chống phát lại, duy trì trạng thái sau sự cố hay kiểm điều kiện suy luận. |

**G2 đạt trong phạm vi các hành vi cục bộ đã kiểm.** Độ trung thực với triển khai gốc của B9, B10 và B12 vẫn là việc cần xác minh. Kết quả trên adapter chỉ dùng để kết luận về phiên bản đã chạy. Tất cả adapter nhận cùng quan sát runtime đáng tin, cùng đầu vào đủ điều kiện tái chạy và cùng chứng cứ thay thế đã có từ trước cho đúng hiệu ứng. B1 và B8 chủ động bỏ qua bước tái chạy theo ngữ nghĩa. [Đặc tả nguồn](../../../../reports/baseline_specifications.md)

Đợt kiểm tra tiếp theo bổ sung kiểm từng loại chứng cứ của ứng viên, đối soát trạng thái cuối của kênh và tính mức sử dụng theo phạm vi. Phân loại và số liệu của pilot ban đầu được lưu riêng. [Báo cáo tiếp nối](../../../../reports/baseline_fidelity_followup.md)
