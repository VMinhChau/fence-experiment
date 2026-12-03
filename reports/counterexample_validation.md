# Kiểm chứng phản ví dụ

[Bộ JSONL đã sắp xếp](../results/formal/counterexamples.jsonl) có năm vết chứng minh chiều ngược và tám đối chứng về lý do loại hoặc phạm vi. Mỗi bản ghi gồm quyền còn hiệu lực lúc đầu, hiệu ứng tổng hợp chính xác, tập nhãn quyền đã chọn theo biểu diễn chuẩn, tập nhãn thô của FENCE, tập phụ thuộc thực tế, thứ tự sự kiện và biên quyền quan sát được, chính sách, phán quyết, các giả định bị vi phạm, nguồn tham chiếu và kiểm tra chéo bằng lõi FENCE gốc. Với trạng thái đầu, kết quả và ranh giới so sánh đã cố định, bỏ sự kiện nào trong mỗi vết đại diện chiều ngược cũng làm mất phản ví dụ cần chứng minh.

<a id="valid-reverse-property-witnesses"></a>

## Vết chứng minh chiều ngược hợp lệ

| Vết so sánh | Thứ tự sự kiện tạo khác biệt | Vì sao vết hợp lệ |
| --- | --- | --- |
| CTA và Phần 10 | Chuẩn bị phát hành dựa trên B khi phiên bản tài nguyên là 0. Nâng lên phiên bản 1. Thu hồi A, dựng rào ở đích và ACK. Quan sát lượt ghi đúng hiệu ứng dựa trên B nhưng vẫn dùng tiền đề cũ. | Gốc quyền và trạng thái tài nguyên được quan sát độc lập. B@0 của hiệu ứng vẫn còn hiệu lực, còn chứng cứ về phiên bản tài nguyên đã lỗi thời. Vết thỏa PARS và vi phạm CTA cùng điều kiện tài nguyên của cấu hình Phần 10 đã chọn. |
| Phần 9 và cấu hình kết hợp | Chuẩn bị phát hành dựa trên B. Thu hồi A không liên quan, dựng rào và ACK. Dùng hết hạn mức trong sổ dự trữ được bảo vệ. Quan sát lượt ghi đúng hiệu ứng dựa trên B. | Nguồn B vẫn còn quyền và thao tác giữ nguyên. Hạn mức tích lũy được xác minh độc lập là 0. Cấu hình phải chặn hiệu ứng theo chính sách chung. |
| Paper 2 tại ACK cục bộ | Đăng ký token phụ thuộc A trước lần cắt quyền. Thu hồi A, dựng rào ở đích, ACK rồi ghi công việc độc lập dựa trên B. Sau đó kết thúc token, đối soát và cấp chứng nhận. | Tại ACK cục bộ, chưa có trạng thái cuối của token dù đã đăng ký đầy đủ kênh và đích ghi. PARS thỏa mãn, còn RQ chưa thể được chứng nhận. Đến lúc cấp chứng nhận, RQ mới thỏa mãn. Vết không giả định có chứng nhận cấp sớm. |

Các vết cho thấy thuộc tính này có thể không kéo theo thuộc tính kia. Lần ghi trong sổ trung lập chỉ là sự kiện được dùng để chấm các vị từ. Nó không chứng minh cơ chế đối chiếu sẽ chấp nhận thao tác đó. Khi phát lại bằng lõi FENCE gốc, quyền B vẫn hợp lệ ở cả năm vết chiều ngược. Chưa chạy được hệ thống gốc của Paper 1 hoặc Paper 2 và chưa kiểm tuân thủ toàn bộ Internet-Draft. Bộ kiểm áp dụng trực tiếp các định nghĩa và ánh xạ đã dẫn, độc lập với adapter thực nghiệm.

<a id="rejected-forward-separation-candidates-and-controls"></a>

## Ca bị loại khỏi chiều thuận và các đối chứng

| Bản ghi | Phán quyết | Lý do |
| --- | --- | --- |
| `operation-grant-only` | `PROPERTY_INTERPRETATION_ERROR` | Quyền phát hành độc lập còn hiệu lực không thay được yêu cầu bắt buộc đối với nội dung phát sinh từ A@0. |
| `old-authority-reservation` | `POLICY_MISMATCH` | Bảo lưu cho phép dùng quyền trong thời hạn nhất định. Chính sách đối chiếu thu hồi quyền dùng A@0 ngay. |
| `same-bytes-old-rebind` | `PROPERTY_INTERPRETATION_ERROR` | B và C xác nhận cùng byte đầu ra, nhưng ứng viên vẫn là kết quả dẫn xuất từ A/C. Chính sách chung vẫn yêu cầu A và C. Dẫn xuất mới thực sự là một ca đối chứng dương riêng. |
| `sound-conservative-overtag` | `PROPERTY_INTERPRETATION_ERROR` đối với tuyên bố an toàn mạnh hơn | Truy nguyên vẫn đáng tin và tập nhãn gốc vẫn bao phủ phụ thuộc. Khác biệt đến từ nhãn thừa của nguồn không được nội dung sử dụng. Chính sách theo phụ thuộc nhân quả chính xác không bắt buộc A, nên ghi khác biệt giữa các vị từ thô ngoài mệnh đề kéo theo dưới điều kiện căn chỉnh nhãn. |
| `omitted-source-tag` | `ASSUMPTION_VIOLATION` | Phụ thuộc A thực tế bị thiếu trong nhãn FENCE. Giả định A5 không thỏa. |
| `omitted-queue-manifest` | `ASSUMPTION_VIOLATION` | Hàng đợi quan sát được nhưng chưa đăng ký. Giả định A6 của Paper 2 không thỏa. |
| `premature-local-ack` | `ASSUMPTION_VIOLATION` | Sự kiện được ghi là ACK xuất hiện trước khi rào tại đích được dựng. |
| `non-atomic-effect-attribution` | `OUT_OF_SCOPE` | Chấp nhận thao tác được bảo vệ và hiệu ứng thực tế không có cùng điểm tuyến tính hóa nguyên tử. Dấu thời gian riêng lẻ chưa đủ để suy luận trong cấu hình này. |

Tìm kiếm hình thức không xét ngữ cảnh chỉ nằm trong mô hình và không được ghi nhận. Các ca thử ngữ cảnh được đánh giá ở bộ thực nghiệm riêng và không dùng làm phản ví dụ của định lý.

<a id="reproduce"></a>

## Tái lập

```bash
python3 -B -m unittest discover -s tests -p 'test_property_predicates.py' -v
python3 -B -m unittest discover -s tests -p 'test_counterexamples.py' -v
python3 -B -m benchmark.formal.search --output /tmp/revokerace-formal
cmp results/formal/search_summary.json /tmp/revokerace-formal/search_summary.json
cmp results/formal/counterexamples.jsonl /tmp/revokerace-formal/counterexamples.jsonl
```

[Chứng minh và kết quả](property_separation.md) · [Định nghĩa gốc](../docs/references/fence_original_manuscript.txt)
