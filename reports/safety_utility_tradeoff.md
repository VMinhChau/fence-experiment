# Đánh đổi giữa an toàn, công việc giữ được và chi phí phục hồi

Mẫu số an toàn ngữ nghĩa là hiệu ứng đã tạo có phán quyết xác định. Bảo toàn tính giữ nguyên, gắn lại quyền hoặc tái tạo công việc đúng chức năng và hợp lệ. Yêu cầu và token phục hồi tính trên thế giới chính. Các bảng từng cơ chế nằm trong [tổng hợp F/C/L](benchmark_results_summary.md).

| Đối chiếu | Kết quả đã đo |
| --- | --- |
| V0 và B11 | Cả hai hợp nhãn từ cùng đồ thị đầu vào và tái tạo từ cùng dữ liệu. Trùng kết quả F/P1 live ở 39/39 đơn vị, 990 token phục hồi. Trùng cả hiệu ứng hợp lệ ở các cấu hình C/L đã đối chiếu. |
| V1 và V0 | Mock thêm 11 yêu cầu mỗi chính sách trên thế giới chính. Ước lượng V1 có precision 5/6, recall 5/5 trên 16 cặp gốc–vật phẩm có phán quyết xác định và 6 cặp chưa biết trong phần được xét. Có một dương tính giả, không có âm tính giả trên phần xác định. Tập con thực hiện được phép bỏ kênh chưa đủ để suy ra cải thiện chung. Live hai chế độ V1 vẫn trùng quyết định với V0. |
| V2 và reset trên C1–C9 | P1 cả hai giữ 5/5. V2 giữ nguyên 2/tái tạo 3, reset tái tạo cả 5. P2 V2 giữ 6/6, reset giữ 5/6 do bỏ C1. Chi phí live là 3/643 so với 5/1.075 yêu cầu/token mỗi chính sách. PAV theo nhãn của V2 P1 là 0/9, chỉ số đầu vào khai báo 1/9 do C3. |
| Gắn lại ở C5/F6/L6 | Các cấu hình tham chiếu có thể dùng bằng chứng B đã cấp cho đúng hiệu ứng, giữ byte gốc, trong khi V0/V2 cần tái tạo. Đổi nguồn A ở đối chứng C5 phá vỡ khớp chính xác. Trong Groq L6, B5/B9/B10/B12 tiết kiệm 1 yêu cầu và 215 token mỗi chính sách so với V2. |
| Vòng đời L3/L5/L7 | V0/V2/B11 cùng giữ 3/3 với 2 yêu cầu và 426 token mỗi chính sách. Reset cũng giữ 3/3 nhưng dùng 3 yêu cầu và 637 token. B1/B7/B8 tạo hiệu ứng trái quyền ở L3/L5 dù đúng chức năng. |

Trong mock C1–C9, số yêu cầu ở thế giới chính mỗi chính sách là 12 cho B1/B8, 15 cho V2/B9/B10/B12, 16 cho V0/B11, 17 cho B2 và 27 cho mỗi chế độ V1. Mock dùng phản hồi kịch bản nên không đo biến thiên đầu ra và token thực. Groq dùng một mô hình, tác vụ tổng hợp và các adapter giới hạn. B10 có hợp đồng một đích ở bộ này. Tách thời gian đợi Groq khỏi thời gian cơ chế. Chi phí chuẩn bị bằng chứng, tải phân tán và tỷ lệ giữ thông tin hợp lệ trong ngữ cảnh trộn nhiều nguồn chưa được đo đầy đủ. [Giao thức và chỉ số C](semantic_revocation_evaluation.md#registered-scope) · [Chỉ số L](v2_regression_validation.md#verified-groq-live-results) · [Độ trung thực và F6](baseline_fidelity_followup.md)
