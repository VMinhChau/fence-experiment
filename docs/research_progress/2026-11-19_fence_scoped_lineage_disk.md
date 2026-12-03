# Chi phí xét lineage trên SQLite lưu đĩa

**Kết quả chính:** Tóm tắt theo nhóm giảm độ trễ trung vị khi thu hồi trọn nhóm chiếm đủ nhiều trong workload. Tính cả archive, file của phương án này lớn hơn packed lineage. Khi thu hồi từng root, chỉ mục theo root nhanh nhất ở các cấu hình đã đo. [Runner](../../experiments/claim_provenance/scoped_lineage_disk.py) · [Dữ liệu đo chính](../../experiments/claim_provenance/results/scoped_lineage_disk.json) · [Đo ở quy mô lớn](../../experiments/claim_provenance/results/scoped_lineage_disk_large.json)

## Thiết kế so sánh

Ba file SQLite lưu cùng các tập root đã đọc, với cùng lịch cut và cùng tập ID phải chặn theo oracle. Oracle dựng tập này từ log lần đọc được ghi trong fixture, độc lập với các truy vấn được đo. Policy chặn candidate cũ khi tập đọc gốc giao với cut. [Định lý và fixture trước](2026-11-19_fence_scoped_lineage.md)

- **Tóm tắt theo nhóm** lưu mask theo khóa `(scope, id)` và giữ một bảng lineage chính xác theo `id`. Nếu mask và số root đã đọc quyết định được kết quả, query chỉ xét bảng mask. Trường hợp còn mơ hồ dùng phép join theo ID để đọc packed archive.
- **Packed exact** giữ bảng chính xác làm cả dữ liệu xét quyền và archive. Mỗi root dùng một ô 6 bit trong integer SQLite. Các phép kiểm tra giao cut chạy bằng toán tử bit native trong SQLite. Cách mã hóa này khác combinatorial rank ở pilot trước và tránh decode Python trong phép đo độ trễ.
- **Chỉ mục theo root** lưu audit edge với khóa chính `(root, id)`, nên một bảng vừa là archive vừa là chỉ mục cho cut. Benchmark đo truy vấn danh sách ID bị chặn. Phương án này không dành riêng chỉ mục thứ hai cho truy vấn audit theo ID.

Workload dùng 64 root chia thành 8 nhóm. Mỗi artifact đọc 1 hoặc 4 root. Hai quy mô có 16.384 và 131.072 artifact trong mỗi profile. Với workload pha trộn, mỗi cut thu hồi đúng 8 root. Cut trọn nhóm thu hồi 8 root cùng nhóm, còn cut rải thu hồi một root từ mỗi nhóm. Tỷ lệ cut trọn nhóm lần lượt là 0%, 25%, 50%, 60%, 75%, 90%, 95% và 100%. Có thêm workload chỉ thu hồi một root. Cùng số root giúp so hình dạng cut, còn số ID phải trả có thể khác do một phần workload có lineage tập trung theo nhóm.

Mỗi quy mô dùng cùng dữ liệu và lịch cho cả ba phương án, với thứ tự phương án được xáo trộn. Quy mô nhỏ có 120 mẫu và quy mô lớn có 40 mẫu cho mỗi phương án, hỗn hợp và chế độ connection. Đo lập kế hoạch truy vấn và trả tập ID trong cùng tiến trình, gồm cả phân loại mask theo cut. Thời gian mở connection, chuẩn bị oracle và tạo dữ liệu ở ngoài khoảng đo. Chế độ `reopened` dùng connection SQLite mới cho từng lần đo. Cache của hệ điều hành vẫn hoạt động ở cả hai chế độ. File dùng page 4 KiB và SQLite cache có cấu hình 2 MiB mỗi connection. [Lịch cut và từng mẫu thời gian](../../experiments/claim_provenance/results/scoped_lineage_disk_large.json)

## Dung lượng gồm archive và chỉ mục

Kích thước bên dưới là toàn bộ file database sau `VACUUM` và `ANALYZE`, gồm bảng, archive và cấu trúc khóa. Payload báo cáo giống nhau giữa các phương án và nằm ngoài phép đo này. Đơn vị KiB bằng 1.024 byte.

| Artifact | Root đã đọc mỗi artifact | Tóm tắt + archive | Packed exact | Chỉ mục theo root |
| ---: | ---: | ---: | ---: | ---: |
| 16.384 | 1 | 304 KiB | 156 KiB | 156 KiB |
| 16.384 | 4 | 356 KiB | 200 KiB | 588 KiB |
| 131.072 | 1 | 2.524 KiB | 1.276 KiB | 1.264 KiB |
| 131.072 | 4 | 2.932 KiB | 1.632 KiB | 5.004 KiB |

Giảm payload xét nhanh từ 3 xuống 1 byte ở pilot trước giúp giảm thông tin cần xem trước. Khi giữ archive, mask tạo thêm bảng và **tổng dung lượng cao hơn packed exact ở mọi profile đã đo**. Với bốn root mỗi artifact, file của tóm tắt vẫn nhỏ hơn dạng một hàng audit trên mỗi cặp root và artifact.

## Kết quả độ trễ và độ chính xác

Hai lượt chính so **17.280 truy vấn** với oracle. Tất cả trả đúng tập ID. Bảng dưới là một phần của profile 131.072 artifact, bốn root mỗi artifact, connection đang mở. Mỗi ô thời gian ghi p50 / p95 theo ms.

| Workload | Tóm tắt + archive | Packed exact | Chỉ mục theo root | Số candidate trung bình cần đọc archive |
| --- | ---: | ---: | ---: | ---: |
| 0% cut trọn nhóm | 31,079 / 32,476 | 11,783 / 12,001 | 13,273 / 13,626 | 131.072 |
| 50% cut trọn nhóm | 18,930 / 31,532 | 11,665 / 12,070 | 13,158 / 19,585 | 65.536 |
| 60% cut trọn nhóm | 5,983 / 31,355 | 11,608 / 12,758 | 13,132 / 19,911 | 52.428,8 |
| 90% cut trọn nhóm | 5,394 / 30,945 | 11,521 / 12,680 | 11,789 / 19,945 | 13.107,2 |
| 95% cut trọn nhóm | 4,390 / 10,258 | 11,274 / 12,673 | 10,300 / 20,076 | 6.553,6 |
| 100% cut trọn nhóm | 4,377 / 8,320 | 11,174 / 12,773 | 10,267 / 25,467 | 0 |
| Một root | 9,906 / 15,738 | 8,350 / 9,255 | 0,663 / 1,475 | 51.717 |

**Điểm đổi bên.** Trên lưới đã đo, p50 của tóm tắt vượt cả hai phương án còn lại ở 60%, sau khi thua ở 50%, trong cả hai quy mô, hai số root và hai chế độ connection. Đây là một khoảng quan sát được, chưa xác định ngưỡng chính xác giữa hai tỷ lệ. p95 nhạy hơn với những cut phải đọc audit. Ở 90% trở xuống, tóm tắt vẫn thua ở p95 trong những hỗn hợp này. Tại 95%, kết quả có khác biệt giữa các profile. Tại 100%, tóm tắt có p95 thấp nhất trong tất cả profile đã chạy. Chỉ mục theo root thắng rõ ở workload một root. [Bảng đầy đủ và query plan](../../experiments/claim_provenance/results/scoped_lineage_disk.json) · [Kết quả quy mô lớn](../../experiments/claim_provenance/results/scoped_lineage_disk_large.json)

## Kiểm tra ảnh hưởng của cách truy vấn archive

Ở cut rải, mọi mask khả dĩ đều cần lineage chi tiết. Sau hai lượt chính, mình thêm tùy chọn quét toàn bộ bảng exact nếu tất cả mask mơ hồ. Với các cut còn lại, query plan giữ nguyên. Đo lại hai profile 16.384 artifact bằng cùng lịch và cùng file layout. SQLite đổi từ join theo khóa `id` sang `SCAN` trên bảng exact cho cut rải. **12.960 truy vấn** bổ sung đều khớp oracle. Tập cut, số ID phải chặn, số record archive cần xét và kích thước file khớp lượt chính. [Trace của phương án chọn cách đọc archive](../../experiments/claim_provenance/results/scoped_lineage_disk_scan.json)

Ở profile bốn root với connection đang mở, p95 của tóm tắt giảm từ **3,843 xuống 1,771 ms** ở 0% cut trọn nhóm, và từ **3,530 xuống 1,740 ms** ở 90%. Packed exact đạt **1,610 ms** ở hỗn hợp 90% trong lượt đo này. Cut một root vẫn ưu tiên chỉ mục theo root. Như vậy, một phần đáng kể chi phí đuôi đến từ cách lấy record mơ hồ. Tiêu chí số record cần xem chính xác vẫn giữ nguyên khi đổi từ tra từng ID sang quét. Kết quả này được đo ở quy mô 16.384 và mức cache đã nêu.

## Đối chiếu với prior work

**Ariadne** ghi provenance qua instrumentation của toán tử và nghiên cứu dựng provenance theo yêu cầu, bao gồm nén và chỉ truy xuất chi tiết cần thiết. **PROVision** dùng mô tả toán tử để tái dựng lineage chi tiết theo yêu cầu trong quy trình ETL. Do đó, đánh đổi lưu trữ với truy xuất theo yêu cầu là prior work. Phần đo của FENCE xét câu hỏi hẹp hơn: khi truy vấn là một cut áp lên lineage gốc, mask nhóm và tổng số root đã đọc quyết định chính xác trường hợp nào cần lineage chi tiết; bố cục đó có lợi ở miền workload nào so với packed set và chỉ mục chính xác. Nghiên cứu này đối chiếu mục tiêu và phạm vi của hai công trình. Nó chưa chạy lại implementation hay tái lập phép đo của họ. [Ariadne, ACM TOIT](https://doi.org/10.1145/2633689) · [PROVision, Fine-Grained Provenance for Matching & ETL](https://pmc.ncbi.nlm.nih.gov/articles/PMC6783128/)

**Phạm vi claim:** SQLite trên một máy, truy vấn tuần tự, dữ liệu giả, lineage gốc được ghi chính xác, và aggregate storage tính theo file. Số candidate cần đọc archive là khối lượng logic từ predicate và query plan, không phải số page đọc vật lý. Kết quả cung cấp bằng chứng về một miền sử dụng cho bố cục theo nhóm và một đối chứng rõ ràng cho cut hẹp. Nó chưa đo chi phí ghi lineage, xóa cache, đồng thời hoặc tái lập trên hệ thống khác.

## Chạy lại

```sh
python3 -m experiments.claim_provenance.scoped_lineage_disk
python3 -m experiments.claim_provenance.scoped_lineage_disk --artifacts 131072 --samples 20 --rounds 2 --output experiments/claim_provenance/results/scoped_lineage_disk_large.json
python3 -m experiments.claim_provenance.scoped_lineage_disk --all-ambiguous-scan
```

Runner dùng Python 3.9 trở lên và thư viện chuẩn. File SQLite tạm được tạo trước phép đo. Kết quả lưu kích thước, query plan, phần tóm tắt và mọi mẫu thời gian. Số đo thời gian thay đổi theo máy và trạng thái cache.
