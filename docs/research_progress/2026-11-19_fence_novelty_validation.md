# FENCE Paper 2 · Đối chiếu prior work và kiểm tra bằng log đổi quyền

Với policy chặn candidate đã materialize nếu **tập root thực sự đã đọc khi tạo candidate** giao với tập root bị thu hồi, FENCE có một tiêu chí chính xác để chọn candidate cần tra lineage chi tiết. Tiêu chí là một trường hợp của *certain answers* trên dữ liệu không đầy đủ. Benchmark SQLite đo được lợi thế trung vị ở một số workload tổng hợp. Lợi thế trung vị đó không xuất hiện khi lịch cut được ánh xạ từ log đổi quyền Wikipedia. [Mô hình và chứng minh](2026-11-19_fence_scoped_lineage.md) · [Benchmark tổng hợp](2026-11-19_fence_scoped_lineage_disk.md)

## Các công trình gần nhất

| Công trình | Thông tin giữ lại và câu hỏi được giải | Quan hệ với tiêu chí FENCE |
| --- | --- | --- |
| Ariadne | Provenance ghi ở toán tử xử lý stream, với tập ứng viên bao phủ và replay để truy xuất lineage chính xác khi cần. | Đã có chiến lược giữ thông tin thô rồi lấy chi tiết. Mô tả kiến trúc được kiểm tra chưa cho ngay cách quyết định candidate nào cần tra khi cut chia một nhóm nguồn. [Bài báo](https://doi.org/10.1145/2633689) · [Trang dự án](https://cs.iit.edu/~dbgroup/projects/ariadne.html) |
| PROVision | Mô tả ngữ nghĩa toán tử và trạng thái trung gian cho phép tái dựng có chọn lọc provenance của matching và ETL. | Đã có tái dựng theo yêu cầu. Phần về tái dựng có chọn lọc xét cách lấy lineage được truy vấn. Tiêu chí FENCE xét có thể quyết định giao với cut trước khi lấy lineage hay không. [Bài báo, mục Selective (on-demand) reconstruction](https://pmc.ncbi.nlm.nih.gov/articles/PMC6783128/) |
| ResidualAuth | Trạng thái delegation lịch sử phân biệt hai lịch sử cùng quyền hiện hành nhưng có thể khác kết quả sau khi thu hồi một cạnh. | Đã có cách dùng hai lịch sử khó phân biệt để chứng minh cần thêm thông tin. FENCE cố định trạng thái quyền và thay đổi tập lần đọc gốc của materialization. Kết quả được kiểm tra chưa cho điều kiện theo mask nhóm và số root. [Bài báo](https://arxiv.org/abs/2609.08062) |
| Database view security | Denning và cộng sự dùng ràng buộc phân loại và access view để quyết định dữ liệu có thể trả cho người dùng. BigQuery có thể chạy query trên bảng gốc khi quyền truy cập hàng nguồn khiến materialized view không dùng được. | Đặt tiền lệ cho xét quyền qua dữ liệu nguồn và fallback sang truy vấn gốc. Tiêu chí xét cùng một candidate cũ với nhiều tập lần đọc tương thích với metadata còn lại. [Denning và cộng sự, §§III–IV](https://faculty.nps.edu/dedennin/publications/ViewsMultilevelDatabaseSecurity.pdf) · [BigQuery access control](https://docs.cloud.google.com/bigquery/docs/materialized-views-create) |
| Certain answers | Biểu diễn dữ liệu không đầy đủ bằng tập các trạng thái hoàn chỉnh tương thích, rồi tìm câu trả lời đúng trong mọi trạng thái. | Áp dụng trực tiếp được về ngữ nghĩa. Công thức đếm số root còn quyền là cách tính cho một phân hoạch rời nhau và một truy vấn giao tập. [Libkin](https://doi.org/10.1016/j.artint.2015.11.004) |

Gọi `T` là các nhóm đã chạm, `k` là số root khác nhau đã đọc và `Z` là tập bị thu hồi. Xét câu hỏi Boolean `R ∩ Z ≠ ∅` trên mọi tập đọc gốc `R` có đúng `k` root và chạm đúng các nhóm `T`. Câu trả lời luôn sai nếu `Z` không chạm nhóm nào trong `T`, nên có thể giữ candidate. Câu trả lời luôn đúng nếu một nhóm trong `T` bị thu hồi hết hoặc tổng số root còn quyền trong `T` nhỏ hơn `k`, nên phải chặn. Ở các ca còn lại, chọn một root sống trong mỗi nhóm rồi điền đủ `k` cho một lịch sử hợp lệ. Chọn một root bị thu hồi trong nhóm bị cắt rồi điền đủ `k` cho lịch sử bị chặn. Candidate cần audit hoặc thông tin chính xác tương đương để phân biệt hai trường hợp đó. [Chứng minh và kiểm tra vét cạn 512 tổ hợp](2026-11-19_fence_scoped_lineage.md)

Đối chiếu dựa trên tài liệu kiến trúc và abstract của Ariadne, phần có thể truy cập về tái dựng của PROVision, abstract và mô tả được lập chỉ mục của ResidualAuth, cùng các mục được dẫn của những nguồn còn lại. Phạm vi này đủ để quy thuộc các ý tưởng chính. Việc cùng công thức đã xuất hiện trong công trình khác vẫn là câu hỏi mở.

## Kiểm tra bằng lịch đổi quyền công khai

Log `rights` của Wikipedia tiếng Anh trong quý IV/2025 UTC có 2.096 sự kiện. Hiệu `oldgroups − newgroups` cho 178 sự kiện bỏ ít nhất một nhóm, gồm 140 chỉ bỏ một nhóm và 46 bỏ hết các nhóm cũ được ghi. Trace lưu thứ tự cùng số nhóm trước và số nhóm bị bỏ. Benchmark chỉ dùng biến động membership tường minh trên từng tài khoản. Lineage artifact, root và nhóm SQLite do fixture tạo. Mỗi sự kiện được áp riêng lên cùng snapshot; thời gian giữa sự kiện và trạng thái thu hồi tích lũy nằm ngoài phép đo. [API công khai](https://www.mediawiki.org/wiki/API:Logevents) · [Trace tổng hợp](../../experiments/claim_provenance/results/mediawiki_rights_trace.json)

Hai phép ánh xạ dùng chung 177 sự kiện, cùng thứ tự và cùng nhóm SQLite được chọn theo seed. Một sự kiện bỏ 9 nhóm vượt độ rộng fixture 8 root và được loại khỏi cả hai lượt. `scope_aligned` ánh xạ 46 sự kiện bỏ hết nhóm cũ thành cut trọn 8 root. Các sự kiện còn lại bỏ đúng số root đã ghi trong một nhóm. `cardinality_only` luôn bỏ đúng số root đã ghi trong một nhóm, nên cho 0 cut trọn nhóm. Hai phép ánh xạ đo độ nhạy với việc giữ ranh giới nhóm. Chúng cũng thay đổi số root cắt ở những sự kiện bỏ hết nhóm cũ.

Ba layout khớp hoàn toàn với oracle trong **16.992 truy vấn**, chia đều giữa hai quy mô. Oracle dựng tập ID phải chặn từ các lần đọc ghi trong fixture. Dưới đây là profile bốn root mỗi artifact với connection đang mở, đơn vị ms, p50 / p95.

| Artifact | Phép ánh xạ | Tóm tắt + archive | Packed exact | Chỉ mục theo root |
| ---: | --- | ---: | ---: | ---: |
| 16.384 | `scope_aligned` | 1,137 / 1,818 | 1,099 / 1,492 | 0,187 / 2,315 |
| 16.384 | `cardinality_only` | 1,165 / 1,872 | 1,067 / 1,251 | 0,087 / 0,645 |
| 131.072 | `scope_aligned` | 9,671 / 15,625 | 8,816 / 11,753 | 1,447 / 19,668 |
| 131.072 | `cardinality_only` | 9,718 / 15,894 | 8,490 / 10,199 | 0,656 / 5,262 |

Ở cả hai quy mô, hai số root mỗi artifact và hai chế độ connection, chỉ mục theo root có p50 thấp nhất. Khi ánh xạ giữ ranh giới nhóm, layout nhóm có p95 thấp nhất ở profile một root mỗi artifact và packed exact có p95 thấp nhất ở profile bốn root. Khi chỉ giữ số root bị cắt, chỉ mục theo root có p95 thấp nhất ở cả hai profile. Mốc đổi bên giữa 50% và 60% trong benchmark trước thuộc workload thu hồi đúng tám root mỗi cut. Log bên ngoài kiểm tra một workload có nhiều cut nhỏ hơn. [Kết quả 16.384 artifact](../../experiments/claim_provenance/results/scoped_lineage_disk_rights.json) · [Kết quả 131.072 artifact](../../experiments/claim_provenance/results/scoped_lineage_disk_rights_large.json)

## Phạm vi claim cho Paper 2

Bằng chứng hiện tại hỗ trợ hai kết quả cụ thể. Thứ nhất, mô hình original-lineage có tiêu chí đóng để quyết định khi nào cần lịch sử chi tiết, dưới giả định nhóm rời nhau và metadata đáng tin cậy. Thứ hai, khi đã có audit chính xác, đánh đổi độ trễ giữa ba layout thay đổi theo dạng cut, số root mỗi artifact và cách đọc archive. Kết quả mới về mặt thực nghiệm là đối chứng độc lập với lịch tổng hợp, cho thấy workload có nhiều cut nhỏ có thể ưu tiên chỉ mục theo root dù vẫn có cut trọn nhóm. Tính mới ở cấp công bố và lợi ích trên một hệ thống thật có lineage đã ghi vẫn cần bằng chứng.

## Ca kiểm chứng quyền đọc trên một nền tảng thật

Ca Foundry kiểm tra quyền đọc materialization và là đối chứng cho policy lineage. Phép thử gần hơn với mục tiêu post-ACK của FENCE đã được thực hiện trên CEDAR-01 bằng sink SQLite, với write và barrier trong cùng miền giao dịch. [Kết quả kiểm tra protected write](2026-11-19_CEDAR-01_durable_sink.md)

Foundry mô tả Marking lan theo dependency ở cấp giao dịch. Một view `APPEND` có thể mang dependency từ giao dịch upstream cũ. Khi một transform được phép bỏ Marking, thay đổi áp dụng cho các giao dịch output mới, còn giao dịch cũ vẫn mang Marking. Đây là căn cứ cho một phép thử về quyền đọc materialization cũ. Tài liệu Databricks cũng cho một phạm vi đối chiếu cụ thể. Khi chủ materialized view mất `SELECT` vào nguồn, người có quyền trên view vẫn có thể truy vấn dữ liệu đã materialize. Sự kiện Databricks liên quan đến quyền refresh của chủ view. Ca Foundry bên dưới đổi membership của người đọc. [Foundry Manage markings](https://www.palantir.com/docs/foundry/platform-security-management/manage-markings) · [Foundry, giao dịch cũ và mới](https://www.palantir.com/docs/foundry/building-pipelines/remove-markings#scenario-3-applying-a-new-marking-followed-by-marking-removal-at-the-dataset-level) · [Databricks Configure standalone materialized views](https://docs.databricks.com/aws/en/sql/mv-st/materialized-configure)

Trong một sandbox Foundry, dùng hai nguồn thử A và B với cùng một dòng và gắn Marking `M` lên A. Builder giữ nguyên quyền trong cả thử nghiệm. Người đọc có cùng quyền theo vai trò trên mọi output và có membership `M` lúc đầu. Materialize các output cùng nội dung, lưu ID giao dịch và digest nội dung chuẩn hóa. Xác nhận người đọc truy cập được cả ba artifact cũ trước khi bỏ membership `M`. Giữ nguyên roles, Marking trên A và các artifact cũ. Sau khi kiểm tra trực tiếp rằng A đã từ chối người đọc và B vẫn đọc được, thực hiện các lần đọc mới sau đây.

| Output | Lineage cần xác nhận riêng | Kỳ vọng theo policy original-lineage |
| --- | --- | --- |
| Artifact cũ từ A | Đã đọc A | Từ chối |
| Artifact cũ từ B | Đã đọc B | Cho phép |
| Artifact cũ có khai báo hai nguồn | A và B được khai báo, audit tin cậy xác nhận chỉ đọc B | Cho phép. Đây là ca phân biệt cần đo trên Foundry. |
| Artifact mới tạo từ B | Chỉ đọc B, có ID giao dịch mới và cùng digest với artifact cũ từ A | Cho phép |

Ghi dependency cấp giao dịch do nền tảng công bố và ghi lần đọc thực tế qua instrumentation độc lập ở biên truy cập dữ liệu. Nếu artifact khai báo hai nguồn bị chặn dù audit xác nhận chỉ đọc B, đó là bằng chứng cho lợi ích tiềm năng của việc giữ lineage ở độ chi tiết lần đọc dưới policy đã đặt. Nếu platform cho phép đọc artifact đó trong khi chặn đúng artifact từ A, ca này đã được nền tảng xử lý. Nếu không quan sát được lần đọc độc lập hoặc pipeline thật sự đọc cả A, ca phân biệt chưa cho kết luận. Phép thử này đặc tả kết quả kỳ vọng theo tài liệu và policy, chưa chạy trên Foundry. Nó kiểm tra quyền đọc mới sau khi thay đổi đã có hiệu lực. Việc chặn commit tại sink sau ACK cần một phép thử riêng.

Một Internet-Draft cá nhân về agent finality cũng đã phân biệt observed, declared, verified và conservative influence, đồng thời mô tả cơ chế hợp các nguồn ảnh hưởng. Đây là nguồn để đối chiếu hướng instrumented lineage trước khi viết claim về agent. [Das, Distributed Authority and Execution-Finality, §7.2.49 và thuật toán C-15.54, work in progress](https://datatracker.ietf.org/doc/draft-das-distributed-agent-authority-finality/00/)

## Tái lập

```sh
python3 -m experiments.claim_provenance.mediawiki_rights_trace
python3 -m experiments.claim_provenance.scoped_lineage_disk --cut-trace experiments/claim_provenance/results/mediawiki_rights_trace.json --rounds 2 --all-ambiguous-scan
python3 -m experiments.claim_provenance.scoped_lineage_disk --cut-trace experiments/claim_provenance/results/mediawiki_rights_trace.json --artifacts 131072 --rounds 2 --all-ambiguous-scan --output experiments/claim_provenance/results/scoped_lineage_disk_rights_large.json
```

Lệnh lấy lại log dùng MediaWiki API. Lệnh benchmark chạy offline với trace đính kèm và thư viện chuẩn Python. SQLite dùng cache hệ điều hành ở cả chế độ connection đang mở lẫn mở lại.
