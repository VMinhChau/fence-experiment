# Đánh giá tính mới và quyết định nghiên cứu

**NO-GO cho tuyên bố FENCE mạnh hơn dựa trên dữ liệu hiện có.** Pilot hỗ trợ hồi quy, tái lập và đo chi phí trong phạm vi đã đăng ký. Độ trung thực đầy đủ với bài báo và khái quát hóa ra hệ thống thực vẫn **INCONCLUSIVE**. V2 giữ **CONDITIONAL GO** cho kênh prompt rõ ràng và đích cục bộ. [Kết quả chuẩn hóa và vòng đời](v2_regression_validation.md) · [Kiểm tra pilot Groq F](live_pilot_audit.md)

## 1. Bằng chứng từ RevokeRace-SE gốc

| Phát hiện | Bằng chứng, phần đã biết và quyết định |
| --- | --- |
| F5, dữ liệu đã tạo vượt rào chắn chỉ kiểm tay nắm quyền | Tám lịch P1 thiếu dấu epoch tạo hiệu ứng cũ, bốn đối chứng có dấu bị chặn. V0, B11 và ba cấu hình tham chiếu chặn cả 12 hiệu ứng đích khi quan sát đầy đủ. Phù hợp với Định lý 7 của bản thảo FENCE. `NO-GO` cho kiểu lỗi mới, giữ làm đối chứng hồi quy đúng phạm vi. |
| F6, bằng chứng độc lập giảm phát lại | 12 ca ghép cặp cung cấp sẵn bằng chứng kiểm cho cùng hiệu ứng. V0/B11 tái tạo để đạt cùng công việc. Paper 2 §4.2 và Định lý 12 đã mô tả gắn lại và giữ phần độc lập. CTA v2 cũng kiểm tra bằng chứng thay thế. Chưa đo chi phí thu thập bằng chứng. `NO-GO` cho tính mới cơ chế, `INCONCLUSIVE` cho khái quát hóa chi phí. |
| F7 và quyền dùng tiếp | V0 khớp B11. Reset mất bốn công việc F5-02 được phép dưới P2. Mẫu số 60 đơn vị P1 và 64 P2 được chốt trước. FENCE §8, REVISE và Selective Replay đã xem xét giữ công việc hoặc phát lại thừa. `NO-GO` cho tuyên bố mới độc lập. |
| Ngữ cảnh thiếu truy nguyên | Bốn phép thử xác định có dữ liệu gán nhãn và can thiệp, hai phép thử mờ vẫn bất định. Reset xóa lịch sử mô phỏng. Bản thảo FENCE loại ngữ cảnh không ghi khỏi giả định chính, và IETF Phần 9 §8.14.9 xem xét tái dựng. Kết quả với LLM thật ở bài toán dấu ngữ cảnh hẹp được báo riêng. `NO-GO` cho kiểu lỗi mới, `INCONCLUSIVE` về tính tổng quát. |

G1 và G3 có bằng chứng trong phạm vi tuần tự tổng hợp. G2 chỉ đạt cho hành vi adapter đã kiểm. G4 còn mở. Phân tích hình thức cho `FORMAL_NO_GO` với tuyên bố an toàn mạnh hơn trong phạm vi biên đã căn chỉnh. [Phân tách hình thức](property_separation.md) · [Kết quả F-suite](original_baseline_fidelity.md) · [Nghiên cứu liên quan](related_work_coverage.csv)

<a id="semantic-revocation-update"></a>

## 2. Bằng chứng ngữ nghĩa và vòng đời

| Hướng | Quyết định và giới hạn |
| --- | --- |
| V0 và benchmark | `GO` cho quan sát có can thiệp trong tác vụ kiểm soát. Groq C4 xác nhận hiệu ứng phụ thuộc A dù chỉ số nhãn đã ghi không thấy vi phạm. C4 ngoài Giả định 5 và C6 vẫn bất định ở V0. |
| V1 Advisory và Enforcement | `NO-GO` cho cải thiện chính sách theo cấu hình hiện tại. Mỗi chế độ thêm 22 yêu cầu qua hai thế giới mỗi chính sách so với V0. Phán quyết và bảo toàn trùng V0. Enforcement giữ cùng tập nhãn thực thi ở 60 vật phẩm. |
| V2 lọc prompt và cô lập phục hồi | `CONDITIONAL GO` cho các kênh được ghi rõ. C1–C9 cho thấy giảm ngữ cảnh hết quyền ở C4/C6 và giữ C3. V2 tốn ít hơn reset trong C1–C9, đồng hạng V0/B11 ở L1–L7 và dùng nhiều lần phục hồi hơn các adapter có bằng chứng thay thế ở L6. Cạnh cha là sửa độ trung thực. Chưa xác lập ưu thế cơ chế tổng quát. |
| V3 và mở rộng | `HOLD`. Dữ liệu V1 chưa cho thấy lợi ích bổ sung đủ cho kết hợp. Đối chiếu nhiều workload, đối chứng thành phần và độ trung thực mở rộng vẫn cần đánh giá. |

Bằng chứng benchmark chủ yếu cho phép tái hiện sự khác biệt giữa truy nguyên lịch sử, quyền dùng tiếp, lọc trước suy luận, gắn lại đúng hiệu ứng và tái tạo. Cần đánh giá riêng các tuyên bố về cơ chế, tính mới tích hợp, bảo đảm hình thức, phương pháp đo và thực nghiệm. [C1–C9](semantic_revocation_evaluation.md) · [L1–L7](v2_regression_validation.md) · [Đánh đổi](safety_utility_tradeoff.md) · [Nguồn IFC](sound_ifc_method_selection.md)

## 3. Đối chiếu upstream tại biên prompt V2

B11 gốc kiểm quyền dựa trên nhãn ở sink rồi có thể tái tạo. V2 thêm lọc trước suy luận và gắn nhãn theo các kênh thực gửi. Khi B11 dùng cùng bộ lọc và cùng nguồn gốc, chạy lại 44 cặp mock và 18 cặp phát lại Groq cho thấy prompt, phản hồi và hiệu ứng khớp. Đối chiếu trực tiếp mã upstream FIDES khớp 576/576 cấu hình lọc và hợp nhãn khi cùng tập quyền epoch được cung cấp cho các phép kiểm. [Bằng chứng mới](sound_ifc_method_selection.md#fides-upstream-prompt-boundary)

`NO-GO` cho tuyên bố phép lọc và hợp nhãn hiện tại của V2 tự tạo ra cơ chế IFC mới. V2 giữ `CONDITIONAL GO` như cấu hình triển khai và đánh giá thu hồi trên các kênh được ghi. Kết quả cho phép quy lợi ích đã quan sát về các thành phần dùng chung với B11 có lọc. Đối chiếu toàn hệ thống upstream vẫn `HOLD` và là quyết định riêng với đánh giá tính mới V2. [Phạm vi benchmark cục bộ](expansion_gate_audit.md#phase11-local-full-scope)
