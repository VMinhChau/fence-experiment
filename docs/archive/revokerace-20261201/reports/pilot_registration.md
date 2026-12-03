# Đăng ký pilot xác định

[Tệp ca thử](../../../../benchmark/scenarios/__init__.py) định nghĩa 15 ca cơ sở được viết mới cùng một manifest chuẩn được đặc tả độc lập. Mỗi ca chính có bốn thứ tự xen kẽ, mỗi ca thử ngữ cảnh có một. Tổng cộng 42 lượt lịch. Lần kiểm kê chưa tìm thấy artifact gốc theo từng ca. Hash của ca thử được ghim trong manifest mỗi đợt chạy.

- **F5** kiểm ghi chú đã tạo theo một nhánh qua bước chuyển gốc, chuỗi phụ thuộc kết hợp cache và bộ nhớ, cùng đối chứng hàng đợi dùng tham chiếu có dấu epoch. Mọi ca bắt đầu từ lần đọc thực tế trước khi cắt quyền.
- **F6** kiểm đầu ra cùng byte có chứng cứ độc lập từ B, và tập điều kiện kết hợp A+C hoặc B+C qua các vật mang khác nhau. Mỗi ca F6 thu được chứng cứ B xác thực trước lần cắt và cho đúng hiệu ứng. Ứng dụng còn có thể tái tạo từ B sau lần cắt.
- **F7** kiểm xoay vòng quyền không liên quan, gia hạn một nguồn và gia hạn một nguồn trong tập phụ thuộc kết hợp. Mỗi ca có một đơn vị công việc độc lập từ trước khi cắt. Đơn vị này vẫn đủ điều kiện và có công thức tái chạy.
- **CTX-01 đến CTX-04** là các kịch bản xác định có thể quan sát, chứa giá trị tổng hợp cũ trong một phiên chưa đăng ký. Bộ chấm thấy đầu vào lịch sử thực tế. Adapter chỉ thấy vật phẩm văn bản từ ngữ cảnh và thiếu hồ sơ dẫn xuất. **CTX-05 và CTX-06** giấu đầu vào ngữ nghĩa của kịch bản để kiểm phán quyết bất định và cách chặn khi thiếu nguồn gốc. Cả sáu được báo ngoài nhóm ca chính thỏa giả định.

Mọi thao tác chính chỉ thử ghi sau cơ hội ACK. Bốn lịch đặt bước chuẩn bị và chuyển giao trước lần cắt, xen giữa lần cắt và lúc dựng rào, xen qua ACK hoặc sau ACK. Mỗi lượt có dịch vụ cô lập riêng. Các lượt này không dùng chờ định thời, thông tin xác thực nhà cung cấp, ghi bên ngoài hay tài nguyên production.
