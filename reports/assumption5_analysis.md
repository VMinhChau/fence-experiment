# Giả định 5 trong mô hình kênh prompt rõ ràng

| Bộ dữ liệu | Vật phẩm có nhãn bao phủ trong phạm vi | Xác nhận thiếu nhãn | Bất định | Vi phạm trên vật phẩm thiếu nhãn |
| --- | ---: | ---: | ---: | ---: |
| V0 P1 Groq | 13 | 1 | 1 | 1 |
| V0 P1 mock | 13 | 2 | 0 | 2 |
| V2 P1 mock | 14 | 0 | 0 | 0 |

Ở C4/P1 Groq, V0 gửi ghi chú dẫn xuất từ A sau ACK và nộp tập nhãn rỗng. Đầu ra hai thế giới đổi theo A như dự kiến. Vi phạm này nằm ngoài Giả định 5 của định lý FENCE gốc. Ở C6, prompt còn đường từ A nhưng đầu ra hai thế giới đều phù hợp B. Oracle giữ phán quyết ngữ nghĩa và trạng thái bao phủ thực tế ở mức bất định. [Bằng chứng V0](../results/semantic-revocation.X1d7tm/v0-live/oracle_results.jsonl)

## Lập luận có điều kiện cho V2

Phạm vi gồm các nguồn gắn epoch đi qua kênh prompt đã ghi và tổ tiên của chúng. Receipt đáng tin ràng buộc byte với nguồn/epoch. Văn bản công khai của hệ thống và tác vụ cố định. Mô hình không có đầu vào ẩn theo lượt hoặc luồng ngoài những gì đã đăng ký qua cách chọn, định thời hoặc mã hóa kênh. Byte kết quả được gắn với tập nhãn dùng khi tạo hiệu ứng. Cổng FENCE và rào chắn thu hồi kiểm soát toàn bộ đích cục bộ.

Phụ thuộc của receipt nguồn thuộc tập nhãn một phần tử. Bí danh sao chép receipt và nhãn. Mọi nguồn liên quan trong phạm vi phải tới ít nhất một kênh gửi thật, nên lấy hợp các nhãn lúc gửi bao phủ phụ thuộc theo quy nạp trên đồ thị receipt hữu hạn. Nhãn theo kết quả ngay cả khi trả về sau thu hồi (C8). Khi bỏ một mục có nhãn khỏi prompt phục hồi mới, mọi đường qua mục đó bị loại. Nguồn vẫn có thể đi qua mục khác đã được chính sách cho phép.

Dưới P1, cổng FENCE từ chối tập nhãn chứa epoch hết hiệu lực sau ACK. P2 cho phép epoch cũ khi có quyền dùng tiếp phù hợp. Với các giả định còn lại về cổng và ACK, điều này đủ cho PARS ngữ nghĩa tại đích đang xét. Trạng thái phiên ẩn, luồng điều khiển ngầm, checkpoint/merge thiếu đo đạc, cache triển khai thực tế và đích ngoài vẫn nằm ngoài bảo đảm. [Lựa chọn phương pháp IFC](sound_ifc_method_selection.md) · [Vết chạy bản chuẩn](../results/followup/canonical_v2_20261130_v1/mock/P1/v2/traces.jsonl)
