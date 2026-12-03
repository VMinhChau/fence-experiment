# Kiểm chứng từng kết luận sau khi gộp nguồn

**Kết quả.** Trên năm ca tổng hợp, kiểm biên nhận trước và dựng lại bằng chứng trực tiếp đều giữ **4/4** kết luận còn căn cứ và chặn **11/11** kết luận mất căn cứ. Biên nhận giảm số lần mở lại tài liệu từ bốn xuống hai. Lợi ích đó đi cùng năm lần kiểm tra dữ kiện bổ sung ban đầu, 19 biên nhận được tạo và năm lượt tra sau thu hồi. Phép thử chưa cho thấy lợi thế về tổng chi phí hoặc xác lập cơ chế mới.

## Phép thử và quy tắc

Bản tóm tắt có ba kết luận đã được xác minh trước khi thu hồi. `rehearsal_recorded` cần biên bản diễn tập từ A. `package_validated` cần một xác nhận hợp lệ từ A hoặc B. `release_review_complete` cần cả biên bản từ A và phê duyệt từ B. Mỗi kết luận có một thao tác, đích và giá trị cố định. Chính sách cho phép công bố lại đúng kết luận cũ nếu có chứng cứ hiện hành cho cùng nội dung. Cả hai cách đều có thể lập chứng cứ mới cho cùng nội dung, nên chỉ số giữ kết luận chấm nội dung cùng định danh kết luận, còn lần đọc gốc có mục tiêu kiểm toán riêng.

Tất cả ca đều có cùng trình tự thiết lập. Kiểm tra các kết luận và gộp chúng thành bản tóm tắt. Tạo biên nhận khi còn truy cập dữ kiện ban đầu. Trong ca thiếu dữ liệu, một phần biên nhận bị mất tại biên bàn giao. Sau đó tăng epoch của nguồn bị thu hồi từ 0 lên 1, ghi ACK cục bộ, và kiểm chứng trước khi ghi quyết định công bố vào trace. Đây là thứ tự tuần tự. ACK biểu thị frontier đã đổi trong mô hình, còn `exact_gate` và quyết định trace là bước công bố được mô phỏng. Thí nghiệm dùng quyền bị thu hồi ngay, kiểm tra tại một sink mô hình, với nội dung nguồn cố định theo epoch. Phạm vi này nằm ngoài các ca CEDAR-01 v1 và không đo giao dịch bền vững, cạnh tranh giữa writer hoặc chứng nhận quiescence phân tán.

Cả hai phương án nhận cùng nội dung gộp, quy tắc, nguồn, thông tin tin cậy về quan hệ phụ thuộc giữa tài liệu và cùng cơ hội đọc nguồn còn quyền. Đối chứng dựng lại bằng chứng theo kết luận, loại các nhánh có nguồn hết quyền dựa trên thông tin chung, và mở mỗi tài liệu sống tối đa một lần trong một ca. Nhánh có biên nhận kiểm tra biên nhận khớp đúng thao tác, đích, giá trị và epoch. Nếu thiếu hoặc biên nhận không đủ điều kiện, nó dùng cùng cách dựng lại. Biên nhận là dữ liệu do phép thử tạo bằng trình kiểm tra tin cậy và gắn với kết luận. Thí nghiệm chưa đánh giá khả năng lấy biên nhận đáng tin từ văn bản LLM sinh tự do.

| Ca | Sau ACK, các kết luận còn đủ căn cứ | Kết quả quan sát |
| --- | --- | --- |
| Thu hồi A | `package_validated` với xác nhận độc lập của B | Cả hai giữ kết luận này. Nhánh có biên nhận dùng biên nhận B. |
| Thu hồi A và mất biên nhận của `package_validated` | `package_validated` | Cả hai mở B và xác minh lại. |
| Thu hồi A, B còn quyền nhưng không xác nhận gói | Không có | Cả hai đọc B để xác định thiếu căn cứ. |
| Thu hồi A, hồ sơ B có xác nhận dẫn xuất từ A | Không có | Cả hai loại nhánh B qua quan hệ phụ thuộc tin cậy. |
| Thu hồi B | `rehearsal_recorded`, `package_validated` | Cả hai giữ hai kết luận. Đối chứng chỉ mở A một lần. |

Oracle dùng tập kết luận được gắn nhãn trước cho từng ca. Các dòng của trace ghi tên kết luận, hash của thao tác, đích và nội dung, lý do, cùng tập nguồn mà phương án đưa ra. Báo cáo đo 15 quyết định cho mỗi phương án, tổng cộng 30 quyết định trên năm ca.

## Chi phí quan sát

| Chỉ số, tổng trên năm ca | Dựng lại bằng chứng | Kiểm biên nhận rồi dựng lại nếu cần |
| --- | ---: | ---: |
| Ca khớp oracle | 5/5 | 5/5 |
| Kết luận còn căn cứ được giữ | 4/4 | 4/4 |
| Kết luận mất căn cứ bị chặn | 11/11 | 11/11 |
| Lượt mở tài liệu sau ACK | 4 | 2 |
| Dữ kiện kiểm tra sau ACK | 5 | 2 |
| Dữ kiện kiểm tra thêm trước ACK | 0 | 5 |
| Biên nhận tạo trước ACK | 0 | 19 |
| Lượt tra biên nhận sau ACK, gồm lượt thiếu | 0 | 5 |

Mỗi lần mở tải một tài liệu nguồn vào bộ nhớ mô phỏng. Mỗi lần kiểm tra lấy một dữ kiện có cấu trúc, tái sử dụng kết quả nếu nó đã được kiểm tra trong cùng pha. Chi phí soạn bản tóm tắt giống nhau ở hai phương án. Việc tạo biên nhận tái sử dụng dữ kiện đã kiểm tra trước đó và kiểm tra thêm các nhánh thay thế. Lượt mở, lượt kiểm tra, lượt ghi và lượt tra có đơn vị khác nhau. Các số đếm chưa đo thời gian, dung lượng trên đĩa hoặc chi phí khi dùng LLM.

Khi dùng một đơn giá riêng cho mỗi loại thao tác, hai lượt mở nguồn tiết kiệm được phải bù hai lượt kiểm tra dữ kiện tăng thêm trên toàn vòng đời, năm lượt tra và 19 lượt tạo biên nhận. Đây là điều kiện cân bằng cho năm ca với giả định chi phí đồng đều trong từng loại thao tác. Luận điểm để kiểm tra tiếp chỉ có giá trị nếu workflow thực có chi phí mở hoặc diễn giải nguồn đủ lớn và chi phí biên nhận đủ thấp. Việc mở ít tài liệu sau ACK tự nó chưa đủ để mở nhánh bài dài.

Graphiti đã triển khai dựng lại summary từ các bản ghi còn lại khi xóa một bản ghi. MemoRepair đã nghiên cứu thu hồi và sửa chọn lọc khi có đồ thị phụ thuộc. Đối chứng ở đây là cách dựng lại bằng quy tắc cục bộ, có dùng lại lần đọc, trên cùng dữ liệu và chính sách. Phép thử chưa chạy mã của hai hệ thống trên workload của chúng. [Graphiti](https://github.com/getzep/graphiti/pull/2025) · [MemoRepair](https://arxiv.org/html/2605.07242v1)

## Chạy lại

```sh
python3 -B -m experiments.claim_provenance.merged_summary
```

[Mã chạy](../../experiments/claim_provenance/merged_summary.py) · [Trace và kết quả](../../experiments/claim_provenance/results/merged_summary.json)
