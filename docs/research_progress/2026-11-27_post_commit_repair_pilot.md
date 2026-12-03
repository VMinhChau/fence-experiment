# Sửa có chọn lọc sau thu hồi

**Kết quả sơ bộ.** Trên năm ca được đăng ký, dựng lại từ lịch sử và tra ngược theo trường đều cho cùng một bản phù hợp với bằng chứng ở cả năm ca. Tra ngược đọc 17 bản ghi ở pha sửa, so với 31 khi dựng lại từ đầu. Phương án tra ngược cần chuẩn bị 31 mục chỉ mục. Kết quả xác lập phép thử, các lỗi của hoàn tác thuần Git và một lợi thế khi chỉ mục đã có sẵn. Chưa xác lập lợi thế về tổng chi phí hoặc đóng góp cơ chế mới.

## Phạm vi và nhãn chuẩn

OpenStreetMap đã từng chỉnh sửa những đối tượng đã lưu trước khi phát hành dữ liệu theo giấy phép mới. Phép thử cục bộ lấy cấu trúc một đối tượng có nhiều trường từ tình huống đó. Giá trị, nguồn A/B/C, thời điểm thu hồi và nhãn chuẩn trong năm ca do thí nghiệm đặt. Hai hồ sơ lịch sử OpenStreetMap được dùng để xác nhận nhu cầu vận hành, vì những phiên bản đã ẩn khiến chúng không cung cấp đầy đủ nhãn chuẩn để đánh giá thuật toán. [Hồ sơ OpenStreetMap](2026-11-20_fence_contribution_gate.md#openstreetmap-hậu-quả-trong-một-lần-phát-hành-dữ-liệu-thật)

Quy tắc của phép thử áp dụng cho snapshot sẽ được phân phối. Sau khi A mất quyền, mỗi trường giữ lần ghi gần nhất có nguồn còn hiệu lực. Lần ghi đến sau có thể đặt lại cùng giá trị bằng nguồn độc lập. Nếu hồ sơ chỉ giới hạn nguồn vào một tập gồm cả nguồn còn quyền và nguồn mất quyền, trường được tạm bỏ khỏi snapshot. Thí nghiệm giả định mọi trường có giá trị gốc từ một nguồn luôn được phép, các lần ghi trường độc lập, và những tập nguồn có thể có trong biên nhận bị thiếu là đáng tin. Các commit lịch sử phục vụ quan sát trong repo Git tạm.

Thứ tự chung là dựng snapshot gốc, ghi thay đổi của agent, ghi chỉnh sửa hợp lệ đến sau, thu hồi A, rồi sửa bản đang được phân phối. ACK cục bộ là lúc giao dịch cập nhật ref quyền hoàn tất. Giao dịch phân phối bản sửa so cả ref quyền đã ghi nhận và HEAD của snapshot trước khi thay HEAD. Oracle đọc snapshot từ ref đã ghi và so với nhãn chuẩn đăng ký trong fixture, độc lập với hai hàm lập kế hoạch sửa.

| Ca | Kết quả theo chính sách |
| --- | --- |
| Sửa trường khác | Hoàn nguyên tên của A, giữ ghi chú cập nhật từ C |
| Commit gộp nguồn | Hoàn nguyên tên của A, giữ mặt đường từ B và ghi chú từ C |
| Xác nhận độc lập cùng giá trị | Giữ tên giống hệt do C xác nhận lại và giữ ghi chú |
| Thiếu biên nhận, nguồn thật A | Bỏ tên ở bản phân phối khi chưa có đủ bằng chứng. Hồ sơ đầy đủ sẽ xác định tên gốc hợp lệ |
| Thiếu biên nhận, nguồn thật C | Bỏ tên ở bản phân phối khi chưa có đủ bằng chứng. Hồ sơ đầy đủ sẽ xác định tên mới hợp lệ |

Hai ca thiếu biên nhận có cùng chuỗi commit, cùng HEAD, cùng ref quyền và cùng nội dung biên nhận quan sát được. Tên đang hiển thị giống nhau, còn nguồn thật và kết quả khi có đầy đủ hồ sơ khác nhau. Kiểm tra không dùng nhãn nguồn thật để lập kế hoạch. Nó đo riêng cái giá của sự thận trọng, vì một giá trị tên hợp lệ phải tạm bị bỏ khỏi một trong hai ca.

## So sánh thực nghiệm

Ba phương án bắt đầu cùng lịch sử Git và cùng thời điểm thu hồi. Git nguyên bản đảo patch của commit agent, sử dụng các file và lịch sử Git. Hai cách có kiểm tra nguồn nhận cùng tập biên nhận theo trường. Một cách quét theo thứ tự thời gian để dựng lại từ đầu, cách kia dùng chỉ mục theo trường và đọc ngược đến lần ghi có thể quyết định kết quả. Git nguyên bản cung cấp phép đối chiếu hành vi của công cụ thực tế. Dựng lại từ đầu là đối chứng áp dụng cùng chính sách về nguồn.

| Phương án | Snapshot đúng theo bằng chứng sẵn có | Giao dịch sửa đã ghi | Bản ghi duyệt ở pha sửa | Mục chỉ mục chuẩn bị |
| --- | ---: | ---: | ---: | ---: |
| `git revert` nguyên bản | 1/5 | 3/5 | — | — |
| Dựng lại từ lịch sử | 5/5 | 5/5 | 31 | 0 |
| Tra ngược theo trường | 5/5 | 5/5 | 17 | 31 |

Git xử lý đúng ca chỉnh sửa trường khác. Ở ca commit gộp, Git hoàn tác cả mặt đường vẫn hợp lệ từ B. Ở ca xác nhận cùng giá trị, xác nhận mới của C có biên nhận nhưng tạo commit với cây nội dung không đổi. Git trả tên về giá trị cũ. Hai ca thiếu biên nhận gây xung đột ở file tên và Git giữ nguyên snapshot cũ. Hai phương án có kiểm tra nguồn hoàn thành cả năm ca với cùng snapshot, giữ 6/7 lần cập nhật trường thực sự còn hợp lệ và tạm bỏ giá trị còn lại vì thiếu biên nhận. Nếu tính toàn bộ lượt chuẩn bị và đọc các mục chỉ mục theo cùng một đơn vị đếm, tra ngược có 48 lượt so với 31 lượt của dựng lại cho một đợt sửa. So sánh này chỉ đếm mục, chưa đo thời gian, dung lượng, hoặc chi phí duy trì chỉ mục trên các cập nhật mới. [Tài liệu Git revert](https://git-scm.com/docs/git-revert)

Ngoài 15 lần đánh giá phương án trên năm ca, hai kiểm tra giao dịch riêng xác nhận bản sửa cũ bị từ chối khi HEAD đổi, và một bản sửa đã làm mới theo HEAD lại bị từ chối khi quyền đổi sau đó. Lần ghi mới hơn được giữ trong cả hai kiểm tra. Đây là hai lịch cố định trên ref Git cục bộ. [Giao dịch Git update-ref](https://git-scm.com/docs/git-update-ref)

## Quyết định nghiên cứu

Phép thử cho thấy một vấn đề cụ thể với hoàn tác nguyên commit, trong đó một xác nhận độc lập có bằng chứng nhưng chưa tạo khác biệt byte. Khi hai phương án đều có biên nhận theo trường, chúng đạt cùng kết quả. Tra ngược từ lần ghi mới nhất là cách xử lý trực tiếp trong mô hình trường độc lập. REVISE đã xử lý hiệu ứng đã ghi có thể thu hồi hoặc định phiên bản, MemoRepair đã đo chi phí sửa theo quan hệ phụ thuộc, và hệ thống OpenStreetMap có mã sửa dữ liệu dựa trên lịch sử riêng. Do đó, cần đánh giá tiếp trước khi xem đây là đóng góp cho bài dài. [REVISE](https://arxiv.org/html/2609.00643v2) · [MemoRepair](https://arxiv.org/html/2605.07242v1) · [Mã sửa dữ liệu OpenStreetMap](https://github.com/openstreetmap/openstreetmap-license-change)

Mốc tiếp theo là xác thực một trong hai điều kiện. Trên dữ liệu có thể kiểm tra nhãn, một đối chứng chuyên xử lý nguồn làm mất chỉnh sửa hợp lệ mà phương pháp vẫn giữ được với cùng chính sách. Hoặc một phép đo lặp có tính chi phí cập nhật chỉ mục cho thấy tổng công phục hồi giảm. Với các luồng thực tế, cần chọn những ca có đủ lịch sử hoặc ca tham chiếu đã có nhãn để so với công cụ sửa gốc.

## Chạy lại

Từ thư mục gốc của repo, dùng Python 3.9 trở lên và Git. Kết quả ghi nhận dùng Git 2.54.0.

```sh
python3 -B -m experiments.post_commit_repair.pilot
```

[Mã chạy](../../experiments/post_commit_repair/pilot.py) · [Dữ liệu kết quả](../../experiments/post_commit_repair/results.json)
