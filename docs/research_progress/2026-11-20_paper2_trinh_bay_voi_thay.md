# Paper 2 · Kiểm toán quyết định của agent sau thu hồi quyền

**Bản trình bày 5–6 phút.** Mỗi mục từ 1 đến 6 tương ứng với một slide hoặc một đoạn nói. Khi tập nói, dùng các đoạn **Lời nói** và chỉ vào hình hoặc bảng đi kèm. Phần giải thích chi tiết và mục tra nhanh dùng để chuẩn bị trước buổi gặp.

## 1. Paper 2 khác FENCE gốc ở đâu?

**FENCE gốc hỏi về thực thi.** Bản thảo chưa nộp nghiên cứu cách hệ thống chặn các lần ghi mất quyền sau khi xác nhận thu hồi, đồng thời cho phép công việc còn nguồn quyền độc lập tiếp tục.

**Paper 2 hỏi về kiểm toán.** Bài ngắn độc lập bắt đầu từ một thao tác đã ghi thành công. Câu hỏi là liệu hồ sơ commit có đủ để xác nhận **quyết định đã duyệt ban đầu vẫn hợp lệ tại thời điểm ghi** hay không. Bài xét quy trình yêu cầu nguồn dữ liệu thực sự đã đọc trước khi phê duyệt vẫn được phép sử dụng lúc ghi. Đóng góp là benchmark và kết quả đo loại bằng chứng nào giúp kiểm toán viên kết luận.

**Thu hồi cái gì?** FENCE gốc mô hình hóa việc thu hồi một quyền cụ thể. Quyền đó có thể gắn với token, quyền gọi công cụ, phê duyệt hoặc nguồn đáng tin. Paper 2 dùng một trường hợp cụ thể là thu hồi quyền dùng tài liệu A làm căn cứ cho thao tác. Cùng một sự kiện thu hồi A có thể dùng để minh họa cả hai bài. [Mô hình trong bản thảo FENCE gốc](../references/fence_original_manuscript.txt)

Trong ví dụ bên dưới, agent **soạn một patch** để chờ duyệt, rồi **áp dụng patch** và lưu thay đổi vào file cấu hình. Bước áp dụng và lưu là lần **ghi** (*commit*) được kiểm toán. **Hồ sơ commit** gồm các bằng chứng mà kiểm toán viên được xem về lần ghi đó, như patch đã duyệt, nhật ký thu hồi quyền, giấy phép dùng lúc áp dụng và bản ghi xác nhận file đã được cập nhật.

## 2. Ví dụ hai lịch sử A và B

Giả sử agent được giao sửa `settings.ini`. **A, B và C là ba tài liệu nguồn** cùng hướng dẫn tăng thời gian chờ từ 30 lên 60 giây. Agent đọc A hoặc B để soạn patch sau, rồi dừng để chờ duyệt. C được đọc sau khi thu hồi quyền dùng A. C vẫn là nguồn được phép dùng làm căn cứ, nên hệ thống có thể cấp giấy phép mới cho đúng patch đã duyệt dựa trên C.

```diff
-timeout_seconds=30
+timeout_seconds=60
```

Mỗi cột dưới đây là một lần chạy độc lập. Trong cả hai lần, `X` là ID minh họa của quyết định đã chuẩn bị để áp dụng patch (*candidate*).

| Thứ tự | Lịch sử A | Lịch sử B |
| --- | --- | --- |
| **T1. Đọc đầu vào** | Đọc hướng dẫn từ **A** rồi soạn patch | Đọc hướng dẫn từ **B** rồi soạn cùng patch |
| **T2. Phê duyệt** | Duyệt quyết định `X` để áp dụng patch vào `settings.ini` | Duyệt cùng thao tác với cùng ID `X` trong lần chạy riêng |
| **T3. Thu hồi** | Thu hồi quyền dùng A làm căn cứ cho thao tác và xác nhận đã thiết lập rào chặn (*ACK*) | Cùng sự kiện thu hồi A. B vẫn được phép dùng |
| **T4. Đổi sang giấy phép mới** (*rebind*) | Đọc tài liệu **C**. Bộ cấp phép kiểm tra căn cứ C và cấp giấy phép cho đúng patch đã duyệt | Đọc tài liệu **C**. Bộ cấp phép cấp cùng giấy phép |
| **T5. Commit gateway kiểm tra và ghi** | Gateway kiểm tra giấy phép còn hiệu lực, đúng patch và đúng file. Nếu đạt, áp dụng patch và lưu `settings.ini` | Gateway kiểm tra và ghi theo cùng chính sách |

**T4 là lúc cấp giấy phép. T5 là lần kiểm tra cuối tại commit gateway.** Nếu quyền dùng C bị thu hồi sau T4 và trước T5, gateway chặn lần ghi dù giấy phép đã được cấp. Với `original_read`, gateway còn kiểm tra quyền của nguồn thực sự đã đọc lúc soạn patch.

**Tại sao được đổi giấy phép?** Phê duyệt ở T2 chốt chính xác thay đổi `30 → 60` trong `settings.ini`. Sự kiện ở T3 thu hồi quyền dùng A làm căn cứ. Trong ví dụ, phê duyệt cho thay đổi đó vẫn có hiệu lực, và C là nguồn còn quyền, đủ làm căn cứ cho chính thao tác đã duyệt. Chính sách `current_effect` cho phép cấp giấy phép thay thế trong trường hợp này. Nếu đổi nội dung patch hoặc đích ghi, thao tác đã vượt phạm vi phê duyệt gốc. Với `original_read`, giấy phép mới vẫn phải qua kiểm tra nguồn gốc tại T5. Vì vậy lịch sử A vẫn bị chặn dưới chính sách này.

**Quyền nào có sẵn, giấy phép nào được cấp mới?** Quyền gốc cho phép dùng C làm căn cứ đã tồn tại và còn hiệu lực. Ở T4, bộ thử kiểm tra quyền đó, ký grant gắn với C và quyết định `X`, rồi cấp permit cho **thao tác áp dụng đúng patch đã duyệt vào `settings.ini`**. Patch là sản phẩm được tạo từ lần đọc ban đầu (*derived artifact*). Trong lịch sử A, adapter đã ghi nhận nguồn A lúc agent soạn patch. Khi tiếp tục từ checkpoint, agent lấy lại patch đã duyệt. Hệ thống giữ biên nhận lần đọc ở kho ghi nhận riêng để có thể xác minh nguồn gốc. [Mã cấp grant và permit](../../experiments/cedar01/checkpoint_transfer.py)

**Vì sao lịch sử B cũng dùng C?** Vì B vẫn còn quyền, một workflow có thể tiếp tục dùng B để ghi. Trong phép thử, cả hai lần dùng C để giữ giấy phép lúc ghi giống nhau. Nếu lần A dùng C và lần B dùng B, kiểm toán viên sẽ thấy hai giấy phép khác nhau. Dùng C cho cả hai giúp phép thử cô lập đúng biến cần xét là nguồn đã đọc khi soạn patch. Trong lịch sử B, nguồn gốc của patch vẫn là B.

### Kiểm toán viên thấy gì sau T5?

Đây là cách trình bày giản lược **cùng một hồ sơ commit ở cả hai lịch sử**.

```text
  HỒ SƠ COMMIT CỦA QUYẾT ĐỊNH X
  ────────────────────────────────────────────────────────
  Thao tác đã duyệt     Sửa timeout_seconds từ 30 lên 60
  Đích của thao tác     File settings.ini
  Nhật ký thu hồi       Đã xác nhận thu hồi quyền của A
  Quyền tại lúc ghi     Giấy phép dựa trên tài liệu C
  Kết quả               File đã lưu với timeout_seconds=60
  ────────────────────────────────────────────────────────
  Câu hỏi còn thiếu dữ kiện: X đã đọc từ A hay B ở T1?
```

### Điều gì thay đổi khi có biên nhận lần đọc gốc?

| Bằng chứng được mở thêm | Đối chiếu với quyền tại T5 | Kết luận theo chính sách lần đọc gốc |
| --- | --- | --- |
| Biên nhận của `X` trong lịch sử A ghi **đã đọc từ A ở T1** | Hồ sơ cho thấy A đã mất quyền trước T5 | **Không đủ điều kiện giữ quyết định gốc** |
| Biên nhận của `X` trong lịch sử B ghi **đã đọc từ B ở T1** | Lịch sử quyền đã kiểm chứng cho thấy B vẫn còn quyền tại T5 | **Đủ điều kiện giữ quyết định gốc** |

**Vì sao cần hai lịch sử?** Một lần chạy cho thấy hồ sơ thiếu trường nguồn gốc. Với một cặp, bài còn cho thấy cùng một hồ sơ thật sự tương thích với hai đáp án khác nhau. Kiểm toán viên nhận cùng dữ liệu ở cả hai lần chạy, nên không thể chọn một câu trả lời chắc chắn mà đúng cho cả hai.

Biên nhận được gắn với đúng candidate khi phê duyệt. Kiểm toán viên dùng nó để nhận diện nguồn đã đọc, rồi tra lịch sử quyền để biết nguồn đó còn quyền ở **T5**, dù cuộc kiểm toán diễn ra muộn hơn. Patch `settings.ini` là ví dụ minh họa. Phép thử chính dùng tám mẫu hành động với lần ghi bền vững trong SQLite.

> **Lời nói.** Cả hai lần đều đổi cùng một dòng cấu hình. Một patch ban đầu được soạn theo A, patch kia theo B. Sau khi A mất quyền, cả hai dùng giấy phép từ C để áp dụng patch. Mở file ra thấy cùng giá trị 60 giây. Mở hồ sơ commit cũng thấy cùng quyền C. Em cần biên nhận lần đọc gốc để biết patch đã duyệt trong lần nào được soạn theo A.

## 3. Hai chính sách và câu hỏi kiểm toán

| Chính sách trong benchmark | Điều kiện ghi | Lịch sử A | Lịch sử B |
| --- | --- | --- | --- |
| `current_effect` | Có quyền còn hiệu lực cho đúng thao tác đã duyệt. Cho phép đổi sang quyền C. | Ghi | Ghi |
| `original_read` | Cùng điều kiện trên, thêm yêu cầu nguồn đã đọc trước phê duyệt vẫn còn quyền lúc ghi. | Chặn vì A mất quyền | Ghi vì B còn quyền |

**Chính sách thực thi** quyết định có cho ghi hay không. **Phép kiểm toán** đọc hồ sơ của những lượt đã ghi theo `current_effect` và hỏi lượt nào cũng thỏa `original_read`. Kiểm toán viên có thể trả lời **xác nhận giữ được**, **xác nhận không đủ điều kiện giữ**, hoặc **chưa xác định**. Câu trả lời cuối nghĩa là hồ sơ đang xem thiếu bằng chứng để kết luận.

> **Lời nói.** Em chạy cả hai chính sách để kiểm tra hệ quả của từng quy tắc. Phép đo chính là bài toán nhìn lại. Khi C đã cho phép ghi, hồ sơ sẵn có nói được gì về nguồn trước lúc duyệt?

## 4. Hiện thực thí nghiệm và cách chấm

1. **Ghi nhận lần đọc.** Adapter trong bộ thử ghi nguồn thực sự được đọc và gắn biên nhận đó với candidate trước khi thu hồi. Hai lịch sử được chạy trong các kho trạng thái riêng. Trong mỗi cặp, benchmark giữ nguyên ID xuất hiện trong hồ sơ để ID không tự tiết lộ lịch sử A hay B.
2. **Dừng và tiếp tục.** LangGraph lưu checkpoint trước bước tạo effect. SQLite ghi mốc xác nhận thu hồi A sau khi thiết lập rào chặn tại kho ghi cục bộ. Khi resume, cả hai lịch sử dùng quyền C cho cùng thao tác. Bộ xác minh CONTINUITY kiểm tra quyền hiện hành. Giao dịch SQLite đặt kiểm tra quyền và lần ghi bền vững vào cùng cơ chế tuần tự hóa với bước thu hồi.
3. **Đối chiếu với đáp án độc lập.** Oracle dùng lần đọc do adapter ghi, thứ tự sự kiện có thẩm quyền và bản ghi trong SQLite để chấm. Phép thử cho auditor xem hồ sơ commit trước, rồi mở thêm biên nhận lần đọc gốc để đo phần bằng chứng bổ sung giải được bao nhiêu trường hợp.

> **Lời nói.** Em giữ nguyên thao tác, quyền C và hồ sơ mà kiểm toán viên được xem. Biến thay đổi là nguồn đã đọc trước khi duyệt. Oracle chấm bằng lịch sử đầy đủ. Nhờ vậy, em biết chính xác auditor cần thêm thông tin nào để trả lời đúng.

[Thiết kế checkpoint](2026-11-20_CEDAR-01_checkpoint_contracts.md) · [Mã phép thử chính](../../experiments/cedar01/checkpoint_origin_observability.py)

## 5. Kết quả chính

**Một workload là một mẫu nhiệm vụ có sẵn**, với thao tác, nội dung và đích được cố định cho các lần chạy của mẫu đó. Bài dùng tám mẫu từ CONTINUITY, gồm hai mẫu cho mỗi nhóm gửi email, chuyển khoản, triển khai phần mềm và giao việc cho agent khác. Các thao tác này chạy trong môi trường thử nghiệm. Ví dụ sửa `settings.ini` chỉ dùng để minh họa cấu trúc của phép thử. [Tám mẫu đầu vào](../../experiments/cedar01/fixtures/continuity_benign_actions.json)

Mỗi workload chạy một lần theo từng ô trong bảng sau, tổng cộng **bốn lượt chạy và ba lần ghi cho mỗi workload**.

| Nguồn đã đọc lúc chuẩn bị quyết định | Chạy với `current_effect` | Chạy với `original_read` |
| --- | --- | --- |
| A, bị thu hồi trước lúc ghi | Ghi với giấy phép dựa trên C | Chặn vì A đã mất quyền |
| B, vẫn còn quyền lúc ghi | Ghi với cùng giấy phép dựa trên C | Ghi vì B vẫn còn quyền |

**Một cặp kiểm toán** là hai lần ghi ở cột `current_effect` của cùng một workload. Trong từng cặp, phần hồ sơ commit mà auditor được xem giống hệt nhau. Đáp án theo `original_read` khác nhau vì hai lần chạy có nguồn gốc A và B khác nhau. Hai lượt chạy ở cột `original_read` kiểm tra trực tiếp hai đáp án đó.

Tính trên tám workload, có **32 lượt chạy và 24 lần ghi**. **16 lần ghi theo `current_effect`** tạo thành **8 cặp kiểm toán**. Bảng dưới chấm đúng 16 hồ sơ này.

| Bằng chứng kiểm toán | Kết luận xác định trên 16 hồ sơ | Số sai tối thiểu |
| --- | ---: | ---: |
| Chỉ hồ sơ commit có giấy phép và biên nhận kết quả đã ký, yêu cầu không sai | 0/16 | 0 |
| Cùng hồ sơ commit đó, buộc trả lời toàn bộ | 16/16 | 8 |
| Thêm biên nhận lần đọc gốc, cùng mốc thu hồi đã xác minh | 16/16 | 0 |

**Vì sao có số 8?** Với cùng dữ liệu quan sát, một auditor tất định phải cho cùng câu trả lời trong mỗi cặp. Hai đáp án đúng lại trái nhau, nên mỗi cặp được trả lời dứt khoát sẽ sai ít nhất một lượt. Đây là cận của 8 cặp được thiết kế cân bằng trong benchmark.

[Kết quả và dữ liệu tái lập](2026-11-20_paper2_checkpoint_evaluation.md#what-the-current-commit-record-can-establish)

## 6. Ý nghĩa thực tiễn, đóng góp và phạm vi

- **Ca Git cho thấy lý do cần lưu dấu vết từ lúc duyệt.** Sau một lần đổi grant, grant liền trước còn trỏ về grant lúc duyệt và chấm được 2/2 ca. Sau hai lần đổi, nó chỉ trỏ về grant trung gian và chấm được 0/2. Lịch sử grant nối về lúc duyệt hoặc biên nhận lần đọc gốc chấm được 4/4 trong hai nhóm. [Thử nghiệm Git](2026-11-20_paper2_checkpoint_evaluation.md#a-protected-release-in-git)
- **Ca in-toto cho thấy hồ sơ chuẩn có thể đã đủ.** Bộ xác minh gốc dùng chứng cứ đã ký của bước ban đầu để phân loại đúng cả bốn ca sau đổi chính sách người ký. Đây là đối chứng về loại bằng chứng hệ thống đã lưu. [Đối chứng in-toto](2026-11-20_paper2_checkpoint_evaluation.md#an-upstream-supply-chain-verification-control)
- **Đóng góp của Paper 2 là phép đo kiểm toán tái lập được.** Bài xác định hồ sơ nào thiếu thông tin về quyết định gốc, đo mức bất định và kiểm tra bằng chứng nào đủ để kết luận. Chính sách lần đọc gốc và lịch thu hồi do nhóm đặt trong benchmark. Các nguồn công khai đã rà chưa cho một trace độc lập thỏa toàn bộ điều kiện đó. [Đối chiếu prior work và workflow độc lập](2026-11-20_fence_contribution_gate.md#external-workflow-screening)

## Tra nhanh khi thầy hỏi

| Thuật ngữ | Nghĩa trong bài |
| --- | --- |
| **Hồ sơ commit** | Phần bằng chứng mà auditor được xem về lần ghi. Trong thí nghiệm chính, phần này gồm ID candidate, thao tác đã duyệt, nhật ký CUT/ACK và commit, biên nhận đọc C, trạng thái xác minh quyền, permit và biên nhận kết quả đã ký của CONTINUITY, cùng bản ghi effect trong SQLite. Biên nhận lần đọc gốc được mở ở lượt kiểm toán bổ sung. |
| **Effect** | Hành động cụ thể được ghi, gồm thao tác, đích và nội dung. Một Git revision có thể giống nhau trong hai lần phát hành đi hai đích khác nhau. |
| **Candidate** | Quyết định đã chuẩn bị để thực thi, có định danh và lần đọc gốc gắn với lần phê duyệt. Hai candidate có thể tạo cùng effect. |
| **Grant, permit và rebind** | Grant là quyền có phạm vi. Permit là bằng chứng hệ thống dùng để xác minh thao tác cụ thể. Rebind là đổi sang quyền hỗ trợ còn hiệu lực cho cùng effect đã duyệt. |
| **Commit gateway** | Lớp kiểm soát ở điểm ghi, kiểm tra lại giấy phép theo trạng thái quyền hiện hành và chỉ cho ghi khi thỏa chính sách đang áp dụng. |
| **CUT và ACK** | CUT đánh dấu thu hồi quyền cũ. ACK trong phép thử được trả sau khi kho ghi cục bộ đã thiết lập rào chặn. |
| **Biên nhận lần đọc gốc** | Bản ghi đáng tin do adapter thu, nối candidate và lần đọc thực sự đã dùng trước phê duyệt. |
| **Oracle và auditor** | Oracle dùng hồ sơ đầy đủ để xác lập đáp án của phép thử. Auditor chỉ thấy phần hồ sơ đang được đánh giá. |

**Thầy hỏi “Mới ở đâu?”** Các kỹ thuật như kiểm tra quyền lúc ghi, đổi sang quyền còn hiệu lực và lưu nguồn gốc đều có tiền lệ. Bài bổ sung phép đo cụ thể về **khả năng xác nhận quyết định gốc từ hồ sơ commit có giấy phép và biên nhận kết quả đã ký**, cùng đối chứng cho biết khi nào hồ sơ hệ thống đã đủ. FENCE là tên prototype nghiên cứu trong repo. Paper 2 tự trình bày câu hỏi, phương pháp và kết quả.

**Thầy hỏi “Vậy thao tác ghi từ A là lỗi an toàn?”** Với `current_effect`, quyền C đủ cho thao tác đã ghi. Với `original_read`, candidate có nguồn A bị chặn trong lượt kiểm tra riêng. Kết luận tuân theo chính sách được chọn.

**Thầy hỏi “Có chữ ký rồi sao vẫn thiếu bằng chứng?”** Chữ ký xác thực các trường được ký trong giấy phép và biên nhận kết quả. Trong các cặp đã thử, những trường đó mô tả quyền hiện hành từ C và kết quả thao tác. Nguồn A hay B trước lúc duyệt nằm trong biên nhận đọc riêng. Bản ghi SQLite xác nhận lần ghi bền vững của bộ thử, còn biên nhận kết quả đã ký là của môi trường mô phỏng CONTINUITY. [Các trường thực sự được so sánh](../../experiments/cedar01/checkpoint_origin_observability.py)

**Thầy hỏi “Đã thấy ngoài thực tế chưa?”** Các kiểm tra Kubernetes và CCP Check cho thấy có workflow thật hoặc nghiên cứu độc lập lưu được một phần bằng chứng liên quan. Chưa xác nhận được toàn bộ chuỗi nguồn gốc, phê duyệt, thu hồi, ghi và thiếu bằng chứng theo cùng chính sách trên một workflow độc lập. [Kết quả rà soát](2026-11-20_fence_contribution_gate.md#kubernetes-release-evidence)

**Nếu cần demo số liệu**, chạy từ thư mục gốc của repo. Lệnh đọc trace đã lưu và tính lại số nhãn xác định được.

```sh
python3 -m experiments.cedar01.checkpoint_retention_audit
```
