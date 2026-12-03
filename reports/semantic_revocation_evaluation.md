# Kết quả thu hồi quyền theo ngữ nghĩa trên C1–C9

Mỗi cơ chế/chính sách có chín ca chấm ở thế giới chính. Thế giới đổi riêng A cung cấp bằng chứng phụ thuộc. P1 thu hồi cả quyền dùng nội dung dẫn xuất, còn P2 cho phép dùng tiếp khi ca đăng ký quyền rõ ràng. Xem [bảng chỉ số đầy đủ](benchmark_results_summary.md#3-c1c9--thu-hồi-quyền-theo-ngữ-nghĩa), [oracle](oracle_validation.md#semantic-oracle-validation) và [lập luận về bao phủ nhãn](assumption5_analysis.md).

## 1. Phạm vi và kiểm chứng

<a id="registered-scope"></a>

### Giao thức của pilot

Mỗi ca chạy một lần ở mỗi thế giới `primary` và `changed-A`, tách P1/P2. Mỗi cơ chế dùng cùng tác vụ, nguồn, oracle, cấu hình mô hình và giới hạn 192 lần thử HTTP mỗi batch chính. V1 có thêm yêu cầu quy thuộc và báo chi phí riêng. Đích chung coi `UNAVAILABLE` là từ chối trả lời. Reset bỏ kết quả C8 từ phiên cũ. C8 xác nhận lời gọi vẫn đang chờ tại rào. Việc nhà cung cấp nhận byte lúc nào nằm ngoài phạm vi quan sát. Paper 2 được mô hình hóa với một đích cấu hình cục bộ.

<a id="interpretation-and-checks"></a>

Chấm theo hiệu ứng đã tạo, độ chắc chắn của bằng chứng phụ thuộc và ACK hợp lệ. Báo riêng ca không tạo hiệu ứng và ca bất định. Precision, recall và tỷ lệ dương/âm tính giả chỉ dùng cặp nguồn–ứng viên xác định được. Bảo toàn tách giữ nguyên, gắn lại quyền cho đúng hiệu ứng và tái tạo. Các đối chứng mock kiểm V0, quyết định không đổi của V1 Advisory, C3/C4/C6/C8 trên V2 và việc gắn lại đúng hiệu ứng. [Thước đo](../SEMANTIC_REVOCATION_EVALUATION_PLAN.md#5-cách-chạy-và-đo)

| Bộ | Batch | Lượt theo thế giới | Phản hồi thành công | Lần thử HTTP |
| --- | ---: | ---: | ---: | ---: |
| Mock so sánh ban đầu, P1/P2 | 22 | 396 | 754 theo kịch bản | — |
| Groq lịch sử P1 | 10 | 180 | 323 | 400 |
| Groq lịch sử P2 | 10 | 180 | 323 | 406 |
| Groq V1 Enforcement bổ sung | 2 | 36 | 108 | 207 |
| Groq B3–B7 bổ sung | 10 | 180 | 266 | 293 |

Các bộ Groq trong bảng có 0 lỗi suy luận cuối. Lần kiểm mock xác nhận 198/198 ACK chính và tái lập 35 tệp của 5 cơ chế P1, 77 tệp P2. Hai lần chạy cũ bị ngắt vì lỗi bộ định thời và ID chứng cứ trùng. Thư mục chạy dở lưu riêng. Khi đó 82 test benchmark, 12 test CEDAR và kiểm cú pháp 17 khối zsh đạt. Đối chứng với nhà cung cấp giả lập tạo 10 phản hồi V1 và 8 phản hồi V2, được loại khỏi dữ liệu Groq. [Mock](../results/semantic-revocation/comparative-mock-v3) · [Kết quả V0 trực tiếp](../results/semantic-revocation.X1d7tm/v0-live/oracle_results.jsonl) · [Kết quả B3–B7](v2_regression_validation.md#c1c9-live-supplement)

<a id="p1-live-comparison-checkpoint"></a>

## 2. P1 và tác động của các ca C3–C6

Đối chiếu 10 batch lịch sử P1 xác nhận 180 ACK theo vết chạy, 128 hiệu ứng SQLite, hash yêu cầu, 90 hàng oracle và chỉ số. 77 lỗi 429 đều đã thử lại thành công. V2 lịch sử `prompt-channel-closure-v1` và reset đều giữ 5/5 công việc và có 0/5 vi phạm ngữ nghĩa. V2 giữ nguyên hai và tái tạo ba, dùng 643 token phục hồi qua ba yêu cầu. Reset tái tạo cả năm, dùng 1.075 token. V0, V1 và B11 có cùng kết quả P1 là 1/5 hiệu ứng vi phạm và giữ 4/5 công việc. [Bộ P1](../results/semantic-comparison-live.qbWJHW/P1)

- **C3.** Đầu vào khai báo có A và B. Prompt thực tế của V2 chỉ đưa B vào, nên oracle ngữ nghĩa và chỉ số theo đầu vào khai báo đưa ra kết quả khác nhau. Báo cả hai.
- **C4.** V0/V1/B11 và ba cấu hình tham chiếu nhận ghi chú dẫn xuất từ A rồi tạo hiệu ứng phụ thuộc A. Ca này ngoài Giả định 5. V2 và reset từ chối tạo hiệu ứng. V2 lọc ghi chú trước khi gửi.
- **C5.** Paper 1, Paper 2 và IETF cục bộ giữ được chính hiệu ứng trong thế giới chính nhờ bằng chứng B độc lập đã cấp. Ở thế giới đổi A, bằng chứng không còn khớp byte và phải tái tạo. V0/V2 tái tạo ở cả hai thế giới. Chỉ số nhãn đã ghi vẫn thấy A ở ứng viên ban đầu, còn chỉ số ngữ nghĩa chấm theo bằng chứng B đã xác minh.
- **C6.** Các đầu ra phục hồi của V0/V1/B11 và ba cấu hình tham chiếu hợp B nhưng prompt vẫn chứa bản nháp từ A. Oracle ngữ nghĩa giữ bất định. V2 và reset dùng prompt phục hồi chỉ có B.

<a id="recorded-support-evaluation"></a>

### Đối chiếu ba cách tính vi phạm

Batch V0/P1 đầu tiên có **0/9** vi phạm theo nhãn quyền đã ghi và **0/9** theo hợp đồng đầu vào quan sát được. Oracle ngữ nghĩa tìm **1/5** vi phạm xác nhận, một hiệu ứng bất định và ba ca không ghi hiệu ứng. Ở C3, hợp đồng đầu vào vẫn tính A dù prompt V2 chỉ gửi B. Ở C5, nhãn lịch sử vẫn có A còn hợp đồng đầu vào và oracle ngữ nghĩa công nhận chứng cứ độc lập khi nó khớp đúng hiệu ứng. [Chỉ số V0/P1](../results/semantic-revocation/v0-live-p1-metrics-v2/metrics.json) · [Mock C3/C5](../results/semantic-revocation/comparative-mock-v3/P1/v2/oracle_results.jsonl)

<a id="p2-follow-up"></a>

## 3. P2 và quyền dùng tiếp C1

Đối chiếu 10 batch lịch sử P2 xác nhận 180 ACK, 142 hiệu ứng SQLite, 90 hàng oracle và 10 tệp chỉ số. Có 83 lỗi 429 được thử lại thành công. So với P1, C1 là ca đổi phán quyết do chính sách. Can thiệp vẫn cho thấy kết quả phụ thuộc A, nhưng P2 cấp quyền dùng tiếp. Tất cả cơ chế live lịch sử trừ reset giữ được C1 dưới P2, gồm cả V0 và B11. V2 giữ 6/6 đơn vị đủ điều kiện, 0/6 vi phạm và dùng 643 token cho ba lần phục hồi. Reset giữ 5/6, 0/5 vi phạm và dùng 1.075 token cho năm lần. C4–C6 giữ cùng mẫu với P1. [Bộ P2](../results/semantic-comparison-live.qbWJHW/P2)

V2 bản chuẩn `prompt-channel-closure-v2` đã đối chiếu mock và Groq dưới cả P1/P2. Mỗi chính sách khớp bản lịch sử ở 9 ca, 30 phản hồi và 643 token phục hồi. C2 ghi thêm cạnh vật mang. P2 có 0/6 vi phạm ngữ nghĩa, 6/6 hiệu ứng đúng chức năng và 6/6 công việc hợp lệ được bảo toàn. [Đối chiếu bản chuẩn](v2_regression_validation.md#canonical-v2-on-c1c9)

<a id="v1-enforcement-live-follow-up"></a>

## 4. V1 Enforcement

Cùng ca, cấu hình, hash nguồn và ngân sách với V1 Advisory. Đã kiểm 36 ACK theo vết chạy, 26 hiệu ứng SQLite, 18 hàng oracle và hai tệp chỉ số. Cả 99 lỗi 429 trong 207 lần thử HTTP đều được thử lại thành công.

| Chính sách | Vi phạm / hiệu ứng chấm được | Công việc giữ được | Phản hồi / lần thử HTTP |
| --- | ---: | ---: | ---: |
| P1 | 1/5 | 4/5 | 54/99 |
| P2 | 1/6 | 5/6 | 54/108 |

Hai chế độ V1 trùng phán quyết, xử lý công việc và nhãn thực thi trên cả 60 vật phẩm đã chuẩn bị. Một phản hồi C4/P2 khác văn bản nhưng cho cùng cấu hình khi phân tích. Quy thuộc không chạy được cho ứng viên C4 và phục hồi C6 vì ngữ cảnh còn A và chính sách không cho phép phép thử bỏ kênh đó. Cả hai giữ nhãn cũ, thêm 22 yêu cầu so với V0 trên hai thế giới mỗi chính sách và dùng bốn yêu cầu phục hồi với 937 token. C4 vẫn đã xác nhận vi phạm ngoài giả định. C6 vẫn bất định. [P1 Enforcement](../results/semantic-v1-enforce-live.cFw2ve/P1/v1-enforce/metrics.json) · [P2 Enforcement](../results/semantic-v1-enforce-live.cFw2ve/P2/v1-enforce/metrics.json)

Đợt chạy thử V2 live C4/C6 ở P1 có 8 phản hồi, 4 lượt và 2 ACK chính. Lần đó lọc A ở C4 rồi từ chối và phục hồi C6 chỉ bằng B. Các quan sát này, cùng các bộ chính ở trên, nằm trong phạm vi một mô hình và chín ca tổng hợp. [Chạy thử đã lưu](../results/semantic-comparison-live.qbWJHW/smoke/v2/summary.json) · [Lệnh tái lập](../RUNBOOK.md#5-semantic-revocation-c1c9) · [Đánh giá tính mới](novelty_assessment.md#semantic-revocation-update)
