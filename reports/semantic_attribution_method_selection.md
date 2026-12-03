# Chọn phương pháp quy thuộc phụ thuộc ngữ nghĩa

| Phương pháp | Đại lượng ước lượng | Mức phù hợp với pilot |
| --- | --- | --- |
| ContextCite | Xác định đoạn ngữ cảnh ảnh hưởng đến một kết quả đã cho. Phương pháp học mô hình thay thế thưa từ các tập con ngữ cảnh bị che và xác suất có điều kiện của câu trả lời. | Phù hợp với câu hỏi và đơn vị ngữ cảnh. Giao diện tương thích Groq không cung cấp log-probability. So sánh các đầu ra chạy lại dùng cách chấm khác và chưa tái lập được ước lượng công bố. [Bài báo](https://arxiv.org/pdf/2409.00729) · [Giao diện Groq](https://console.groq.com/docs/openai) |
| Permissive IFC for LLMs | Dùng ngưỡng tương đồng để quyết định có thể bỏ nhãn của một đầu vào hay không. | Hữu ích khi đối chiếu cách nới lỏng nhãn bảo thủ. Ngưỡng phụ thuộc tác vụ và ví dụ, có thể bỏ sót phụ thuộc trên mẫu hữu hạn. [Bài báo](https://arxiv.org/pdf/2410.03055) |
| NeuroTaint | Giữ nguồn gốc phụ thuộc qua nhiều bước agent và theo dõi lan truyền bắc cầu qua đồ thị nguồn gốc dữ liệu và luồng điều khiển. | Liên quan đến độ bao phủ nguồn gốc và kênh bị thiếu. V1 quan sát một vết prompt cục bộ hẹp hơn. Pilot chưa tái lập framework này. [Bài báo](https://arxiv.org/pdf/2604.23374) |
| GIF | Chặn trên ảnh hưởng hình học cục bộ bằng biểu diễn bên trong mô hình và ma trận Jacobian. | API sinh văn bản từ xa không cung cấp biểu diễn hay gradient. Đánh giá GIF dựa trên tóm tắt công khai. Vẫn cần kiểm toàn văn và triển khai. [Tóm tắt](https://arxiv.org/abs/2606.23277) |

V1 lấy cảm hứng từ ContextCite và thử bỏ đầu vào theo cách hộp đen. Mỗi yêu cầu thử bỏ một kênh nhìn thấy được, với điều kiện ngữ cảnh gốc vẫn còn quyền. V1 so sánh đầu ra đã phân tích và giữ riêng tập nhãn quyền gốc với ước lượng. So tập kênh và nguồn có thể phát hiện dấu hiệu thiếu nguồn ngay cả khi không thể chạy phép thử bỏ kênh. Đầu ra thay đổi là bằng chứng theo heuristic. Đầu ra giống nhau vẫn có thể bỏ sót phụ thuộc do mô hình có tính ngẫu nhiên, nhiều kênh chứa cùng dữ liệu hoặc cách can thiệp. Khi lần theo các nguồn bắc cầu, phương pháp dựa trên nguồn gốc của những kênh đã ghi rõ. Kênh chưa ghi sẽ không xuất hiện trong phép kiểm.

Chế độ cố vấn chỉ ghi ước lượng. Biến thể thực thi trong mô phỏng dùng ước lượng tại cùng cổng FENCE và được đánh giá riêng. Cả hai chưa xác lập Giả định 5 cho một lời gọi hay toàn lần chạy. C4 và C6 giúp kiểm khoảng trống nguồn gốc. Phép chẩn đoán có thể báo thiếu nguồn, trong khi việc gọi mô hình thêm bằng ngữ cảnh chứa vật phẩm A đã thu hồi lại không được phép.

[Runner](../experiments/semantic_revocation/runner.py) · [Chi phí và kết quả đo được](safety_utility_tradeoff.md)
