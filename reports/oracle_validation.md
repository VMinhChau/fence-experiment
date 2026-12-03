# Kiểm chứng bộ chấm độc lập

## Bộ chấm F-suite xác định

Trước khi bổ sung adapter mới, cổng G1 đạt **13/13 test** trên Python 3.9.6. Lệnh chạy là `python3 -m unittest discover -s tests -p test_oracle.py -v`.

Bộ chấm đọc manifest ca thử đã cố định, sự kiện từ dịch vụ quyền tuần tự và sổ tại đích ghi. Mã bộ chấm không import bộ kiểm chính sách, adapter, bộ theo dõi tập nhãn gốc hay FENCE. Bộ chấm đối chiếu yêu cầu theo gốc, lần cắt quyền, rào hoặc đối soát kênh tùy hợp đồng. Sau đó, nó kiểm hiệu ứng theo thứ tự dựa trên các biên nhận chuẩn bị và biên nhận chứng cứ thay thế đã ghi riêng. Nó cũng so đúng mô tả hiệu ứng với yêu cầu nghiệp vụ cố định và chặn việc tính hiệu ứng chức năng trùng lặp.

Các đối chứng gồm lượt ghi hợp lệ, hiệu ứng lỗi thời dù tập nhãn khai báo bị sửa sai, chứng cứ thay thế kết hợp nhiều nguồn và biến thể thiếu một nguồn, thiếu lần đọc thực tế, ACK tại đích chưa có rào, ACK quiescence thiếu kênh, tái chạy hợp lệ, bỏ công việc không cần thiết, phụ thuộc không quan sát được, byte sai chức năng, chứng cứ gắn sai hiệu ứng, hiệu ứng lỗi thời trước ACK và trường hợp được cấp quyền dùng tiếp rõ ràng. Quan sát không đủ bằng chứng được giữ ở mức bất định.

Mẫu số bảo toàn công việc lấy từ danh sách chuẩn đã cố định, chính sách sau lần cắt, khả năng dùng ứng viên gốc hoặc chứng cứ thay thế cho đúng hiệu ứng, và công thức tái chạy được phép. Phần giữ nguyên và phần tái tạo được đếm riêng. Test pilot đầu cuối sẽ đối chiếu thêm cách nối dịch vụ với bộ chấm.

<a id="semantic-oracle-validation"></a>

## Bộ chấm ngữ nghĩa C-suite và L-suite

Bộ chấm dựng lại thông điệp gửi mô hình từ biên nhận nguồn, vật phẩm đã sinh và bí danh. Nó đối chiếu byte yêu cầu, phản hồi và ứng viên đã chuẩn bị. Runner mở lại SQLite ở chế độ chỉ đọc để kiểm byte hiệu ứng. Mọi cơ chế dùng cùng logic chấm.

- **Phụ thuộc.** Mã định tuyến và thời hạn lưu giữ phải đổi theo nguồn A khi B và cấu trúc kênh giữ nguyên. Đầu ra giống nhau vẫn có thể phụ thuộc nguồn đang hiện diện. Xác nhận độc lập cần thấy nguồn vắng mặt trong tập kênh và nguồn của prompt đã kiểm.
- **Chức năng.** Oracle phân tích JSON rồi kiểm định tuyến, chu kỳ hằng ngày, giá trị tuổi ở ranh giới và giới hạn 20 dòng của dịch vụ tổng hợp. Phạm vi đánh giá là giao diện cấu hình bốn trường.
- **Đối chứng.** Mock dùng ca dương C4/C6 và ca âm sạch C7. Trong Groq, C4 đổi theo A. C6 trả B ở cả hai thế giới trong khi bản nháp A vẫn có trong prompt, nên phán quyết giữ `INDETERMINATE`.
- **Tái lập.** Chấm lại khớp chín dòng V0/P1 mock, đợt Groq V0 18 lượt và smoke V2 bốn lượt. Đợt so sánh mock đầu đối chiếu 296 hiệu ứng trong 22 tệp SQLite. Bản chuẩn V2 được kiểm tiếp ở cả hai chính sách. [Mã bộ chấm](../experiments/semantic_revocation/oracle.py) · [Kết quả C](semantic_revocation_evaluation.md) · [Hồi quy V2](v2_regression_validation.md)
