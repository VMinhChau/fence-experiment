# Xét lineage khi phạm vi thu hồi được chia nhỏ

**Kết quả có thể kiểm chứng:** Với một policy chặn candidate cũ nếu lịch sử đọc giao với tập root bị thu hồi, có thể quyết định chính xác trường hợp nào cần tra audit từ hai thông tin: nhóm nào đã được đọc và tổng số root khác nhau đã đọc. Trên workload SQLite có 4 root mỗi artifact, cách này giảm metadata xét nhanh từ 3 xuống 1 byte mỗi artifact và vẫn cho kết quả đúng khi audit đầy đủ. [Mã nguồn](../../experiments/claim_provenance/scoped_lineage.py) · [Kết quả JSON](../../experiments/claim_provenance/results/scoped_lineage.json)

## Động cơ và ca audit

Tài liệu BigQuery về access control của materialized view mô tả trường hợp hệ thống chạy lại query trên bảng gốc khi người dùng không có quyền đầy đủ trên các hàng nguồn. Tài liệu Foundry mô tả các kiểm soát bắt buộc lan theo nguồn dữ liệu sang artifact dẫn xuất. Các chính sách đó cho thấy quyền tái sử dụng một artifact đã materialize có thể phụ thuộc vào nguồn, kể cả khi một đường chạy khác vẫn tạo được kết quả. SQLite bên dưới là một mô hình nghiên cứu riêng với policy lineage gốc. Nó dùng các tài liệu này làm động cơ và tự khai báo quy tắc giữ candidate ở cấp lần đọc. [BigQuery access control](https://docs.cloud.google.com/bigquery/docs/materialized-views-create) · [Foundry access control propagation](https://www.palantir.com/docs/foundry/security/access-control-propagation)

Hai lần chạy SQLite đưa cả A và B vào hai nhánh dự phòng của `COALESCE`. Đường A trước lấy verdict `ready` bằng lần đọc A. Đường B trước lấy cùng verdict bằng lần đọc B. Hook ghi lần đọc được thực thi, trong khi tập nguồn dự phòng được cấp giống nhau. Hai staged candidate có cùng operation, đích và payload, với cùng digest.

Sau `ACK(A)`, hợp đồng effect hiện hành có thể chấp nhận cả hai với witness mới từ B. Hợp đồng lineage gốc chặn candidate cũ đọc A và giữ candidate cũ đọc B. Query mới từ B sinh cùng digest và có identity mới. Ví dụ này phân biệt cùng giá trị, cùng effect và cùng lần tạo. [Kết quả ca audit](../../experiments/claim_provenance/results/scoped_lineage.json) · [Hai hợp đồng và cận thông tin](2026-11-19_fence_preservation_contracts.md)

## Tiêu chí chính xác cho metadata tóm tắt

Giả sử các root chia thành những nhóm rời nhau. Candidate lưu mask biểu thị các nhóm đã chạm, ký hiệu `T`, và số root khác nhau đã đọc, ký hiệu `k`. Một tập lineage tương thích phải có đúng `k` root, chọn ít nhất một root trong mỗi nhóm của `T`, và chọn từ các nhóm ấy. Một chính sách tương lai có thể thu hồi tập `Z` hẹp hơn nhóm ban đầu. Mask vẫn được diễn giải theo phân hoạch đã dùng khi ghi.

1. **Giữ ngay** nếu không nhóm nào trong `T` giao với `Z`. Mọi lineage tương thích đều độc lập với tập thu hồi.
2. **Chặn ngay** nếu một nhóm trong `T` bị thu hồi hết, hoặc tổng số root còn quyền trong các nhóm của `T` nhỏ hơn `k`. Không còn đủ chỗ để dựng một lineage tương thích hoàn toàn từ root còn quyền.
3. **Tra audit** ở các trường hợp còn lại. Trong mô hình này có cả một lineage tương thích phải giữ và một lineage tương thích phải chặn, nên chỉ dựa vào `(T, k)` không thể trả lời chính xác.

**Vì sao bước 3 là cần thiết.** Mỗi nhóm chạm vẫn có nguồn còn quyền và tổng số nguồn còn quyền ít nhất bằng `k`, nên có thể chọn một root còn quyền cho mỗi nhóm rồi điền đủ `k`. Đồng thời có một root bị thu hồi trong ít nhất một nhóm chạm. Có thể dựng một lịch sử tương thích khác bằng cách chọn root đó cho nhóm của nó, chọn một root cho mỗi nhóm còn lại rồi điền đủ `k` từ các nhóm chạm. Hai lịch sử này chia sẻ cùng metadata xét nhanh và yêu cầu hai quyết định khác nhau. Cận chỉ áp dụng cho dữ liệu tóm tắt này. Một chỉ mục chính xác theo root cung cấp thông tin bổ sung.

Archive chứa lineage gốc đáng tin cậy và giữ nguyên phiên bản. Trường hợp thiếu record hoặc record không khớp số root hay nhóm đã ghi thì prototype chặn. Việc xác thực và duy trì tính bất biến của archive là giả định của benchmark. Các cut được đánh giá tuần tự với trạng thái đã biết. [Classifier và phép kiểm tra vét cạn](../../experiments/claim_provenance/scoped_lineage.py)

## Kết quả đo

Phép vét cạn so điều kiện trên với mọi tập đọc tương thích cho 2 nhóm, mỗi nhóm 3 root, và mọi tập thu hồi. **512/512** tổ hợp của metadata và cut khớp. Trong đó **231** trường hợp có cả hai khả năng nên cần thêm thông tin. Ca thiếu audit bị chặn.

Workload SQLite dùng 64 root trong 8 nhóm và 1.024 artifact cho mỗi profile số lần đọc. Log chứa chính các lần đọc được hook của query ghi lại. So với hai đối chứng chính xác, packed read set và truy vấn chỉ mục theo root, cả hai profile đều khớp mọi quyết định trên bốn cut.

- **Mỗi artifact đọc bốn root.** Mask nhóm chiếm **1.024 byte** cho 1.024 artifact. Packed read set chính xác dùng combinatorial rank chiếm **3.072 byte**. Số `k = 4` được biết từ profile. Các số đo là payload metadata xét nhanh, chưa gồm archive, chỉ mục, row header và bộ nhớ SQLite. Archive của profile có **4.096** cặp artifact và root.
- **Mỗi artifact đọc một root.** Cả hai cách cùng chiếm **1.024 byte** theo cách đóng gói mỗi record. Profile này không cho thấy lợi ích về số byte của cache.

Chi tiết profile bốn root, tính trên 1.024 candidate cho mỗi cut:

| Cut | Candidate cần tra audit | Candidate hợp lệ bị chặn nếu chặn mọi ca mơ hồ | Cặp trùng root do chỉ mục trả về |
| --- | ---: | ---: | ---: |
| Thu hồi trọn một nhóm | 0 | 0 | 907 |
| Thu hồi một root trong nhóm | 587 | 490 | 97 |
| Chừa đúng một root ở mỗi nhóm trong hai nhóm | 526 | 49 | 1.551 |
| Thu hồi trọn một nhóm và một phần nhóm kề | 196 | 107 | 1.226 |

Ở cut chừa một root mỗi nhóm, biết tổng số root đã đọc giúp xác định thêm **257 candidate chắc chắn phải chặn** ngay từ metadata, thay vì tra archive. Cách không biết `k` sẽ phải tra 783 candidate với cùng mask nhóm. Số lần tra candidate và số cặp kết quả từ chỉ mục là hai đơn vị khác nhau. Với cut thu hồi một root, chỉ mục trả ít cặp trùng hơn hẳn số candidate mà mask phải tra. Tổng lưu trữ, độ trễ và I/O vật lý chưa được đo. Đây là lựa chọn giữa kích thước metadata xét nhanh và lượng thông tin phải lấy khi phạm vi thu hồi tinh hơn. [Kết quả và seed](../../experiments/claim_provenance/results/scoped_lineage.json)

## Phạm vi đóng góp của FENCE

- **P2 và ResidualAuth** là đối chứng gần cho policy và trạng thái cần giữ. Prototype giữ điều kiện lineage gốc từ phần trước, rồi đo một tình huống trong đó archive lịch sử đã tồn tại và có thể truy vấn khi cần. Việc chuyển từ trạng thái chính xác sang tóm tắt chỉ đổi dữ liệu xét nhanh. [P2](https://arxiv.org/abs/2609.21284) · [ResidualAuth](https://arxiv.org/abs/2609.08062)
- **Ariadne, PROVision và provenance theo mức chi tiết** đã nghiên cứu đánh đổi lưu trữ và truy xuất chi tiết khi cần. Tiêu chí cần và đủ ở đây xác định **candidate nào phải tra thêm lineage khi cut cắt ngang nhóm cũ** từ mask nhóm và số root đã đọc. Đối chiếu sau xác định đây là một trường hợp cụ thể của *certain answers* và đo triển khai với một lịch cut lấy từ log công khai. [Ariadne](https://cs.iit.edu/~dbgroup/projects/ariadne.html) · [PROVision](https://pmc.ncbi.nlm.nih.gov/articles/PMC6783128/) · [A Primer on Provenance](https://doi.org/10.1145/2602649.2602651) · [Đối chiếu sau](2026-11-19_fence_novelty_validation.md)

**Kết luận nghiên cứu hiện tại:** Đây là một kết quả về mô hình và đánh đổi đã được chứng minh trong phạm vi phân hoạch rời nhau, archive tin cậy và policy lineage gốc. Tính mới ở cấp công bố vẫn cần đối chiếu với các công trình về tóm tắt provenance và xác minh theo yêu cầu. Ca audit làm rõ tác dụng của policy trong một workflow thực thi được. Nó chưa xác lập cách thu lineage nội bộ của LLM, độ trễ tốt hơn chỉ mục, hay một giao thức phân tán mới.

## Chạy lại

```sh
python3 -m experiments.claim_provenance.scoped_lineage
```

Runner dùng SQLite trong thư viện chuẩn Python, in kết quả và ghi `experiments/claim_provenance/results/scoped_lineage.json`. Dùng `--artifacts` để đổi quy mô workload hoặc `--output` để lưu lần chạy khác.
