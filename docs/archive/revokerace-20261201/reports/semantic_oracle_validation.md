# Kiểm chứng bộ chấm ngữ nghĩa độc lập

Bộ chấm dựng lại từng thông điệp gửi mô hình từ biên nhận nguồn và đồ thị theo thời gian của vật phẩm đã sinh cùng các bí danh. Nó kiểm byte yêu cầu và phản hồi theo nhật ký mô hình, rồi xác minh byte đã ghi đúng với ứng viên đã chuẩn bị. Runner mở lại SQLite ở chế độ chỉ đọc để đối chiếu độc lập các sự kiện hiệu ứng. Bộ chấm dùng cùng logic cho mọi biến thể.

- **Bằng chứng có phụ thuộc.** Cả mã định tuyến và thời hạn lưu giữ phải thay đổi theo can thiệp lên A, trong khi B giữ nguyên và hai đồ thị prompt có cùng cấu trúc kênh. Nếu thiếu bằng chứng đó, đầu ra giống nhau vẫn để lại nguồn nhìn thấy được trong tập phụ thuộc có thể có. Muốn xác nhận độc lập, nguồn phải vắng mặt trong tập kênh và nguồn của prompt đã kiểm.
- **Kiểm chức năng.** Phân tích JSON do mô hình sinh và đưa vào dịch vụ báo cáo tổng hợp. Kiểm định tuyến, chu kỳ hằng ngày, giá trị tuổi tại ranh giới và giới hạn 20 dòng. Tác vụ có bốn trường khai báo và yêu cầu do ca thử quy định. Phạm vi kết quả là giao diện này. Bản vá phần mềm bất kỳ và hành vi nghiệp vụ độc lập nằm ngoài bộ kiểm.
- **Đối chứng.** Mock có hai ca dương C4/C6 và một ca âm sạch C7. Trong đợt Groq đã lưu, cặp C4 thay đổi theo yêu cầu A. C6 trả B trong cả hai thế giới dù bản nháp từ A vẫn hiện diện, nên giữ phán quyết bất định. Nhật ký HTTP không đủ để dựng lại đầu ra trước đó và trạng thái nhà cung cấp không quan sát được.
- **Tái lập.** Cả chín dòng chấm V0/P1 mock lưu trữ được tái lập chính xác bằng runner so sánh. Chấm lại đợt chạy thật 18 lượt theo thế giới và đợt chạy thử bốn lượt cũng khớp các dòng đã lưu. Kiểm vết so sánh đối chiếu được 296 hiệu ứng theo thế giới đã lưu bền trong cả 22 tệp SQLite.

[Mã bộ chấm](../../../../experiments/semantic_revocation/oracle.py) · [Chỉ mục dữ liệu mock và chạy thật](../../../../reports/semantic_revocation_evaluation.md)
