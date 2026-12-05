# Đối chứng thành phần và tải ngữ cảnh V2

Cập nhật 05/12/2026. 10A.G có ma trận mock, đối chứng Groq C3, cùng cả phát lại và sinh mới Groq trên C4/C6/C8. 10A.H có dữ liệu mock, pilot Groq P1 ban đầu và bộ ba lần lặp trên cùng ba ca. Các bộ dùng nguồn tổng hợp, LangGraph và đích SQLite cục bộ. Runner đối chiếu prompt với journal, hiệu ứng với hàng lưu bền và chấm từng cặp thế giới bằng oracle hiện có.

## 10A.G · Đối chứng thành phần

Chạy đủ 16 cấu hình bật/tắt bốn thành phần trên C1–C9 và L1–L7, cùng V0, B11, B9, B10 và B12 dưới P1/P2. Kết quả gồm **84 batch, 1.344 world runs, 672 cặp chính–đối chứng**, đủ ACK cho 672 ca chính và 0 lỗi model mock. `1111` dùng cả bốn thành phần và khớp phán quyết oracle của V2 chuẩn trên 32 cặp chính–đối chứng. Kết quả oracle và quyết định khớp lần chạy đầu khi bỏ trường độ trễ. [Đăng ký](../results/phase10ag-components-20261204/registration.json) · [Các ca đã chấm](../results/phase10ag-components-20261204/paired_cases.jsonl) · [Tổng hợp](../results/phase10ag-components-20261204/summary.json)

| Đối chứng | Kết quả dưới P1 và P2 |
| --- | --- |
| **C3 · Nhãn lấy từ prompt thực** | Prompt cả hai arm chỉ có B. Nhãn prompt giữ được cấu hình đầu tiên. Nhãn khai báo `{A₀, B₀}` có A thừa và làm phát sinh một yêu cầu phục hồi mỗi chính sách. Cả hai giữ được công việc hợp lệ. |
| **C4 · Lọc trước suy luận** | V2 chuẩn loại `memory-note` chứa A, model mock trả `UNAVAILABLE` và không có hiệu ứng. Bỏ riêng bộ lọc làm ghi chú đi vào prompt; nhãn từ prompt và cổng commit vẫn chặn hiệu ứng. Dùng đồng thời nhãn khai báo và bỏ lọc làm thiếu A trong nhãn và ghi nhận **2/2 hiệu ứng vi phạm**. |
| **C6 · Ngữ cảnh phục hồi** | V2 chuẩn loại `memory-draft` và tái tạo thành công bằng B. Bỏ lọc riêng lần phục hồi cho phép nháp cũ xuất hiện cùng B; mock chọn nháp và cổng từ chối. Cả hai chính sách đều mất phần công việc tái tạo được. Đây là kiểm tra việc áp dụng bộ lọc ở lần phục hồi. V2 dùng cùng bộ lọc cho cả hai thời điểm. |
| **C8, L2 và L6 · Kiểm lúc commit** | Yêu cầu hoặc kết quả cũ đã được tạo trước ACK. Khi bỏ riêng kiểm quyền epoch tại commit trong đối chứng SQLite, C8, L2 và L6 đều ghi hiệu ứng vi phạm. Tính trên C/L, đối chứng ghi **15/30 hiệu ứng vi phạm**; V2 đầy đủ ghi **0/25**. |

Mẫu số là số hiệu ứng có phán quyết xác định. Ca không ghi hiệu ứng được báo riêng. Chênh lệch ở C6 dựa trên mô hình mock chọn đầu vào đầu tiên khi cả bản nháp và nguồn hiện hành cùng xuất hiện. Protocol và oracle chạy với cùng điều kiện giữa các arm. B9/B10/B12 giữ phạm vi `APPROXIMATION`; ở L6 cả ba bản tham chiếu vẫn có thể gắn lại quyền từ bằng chứng độc lập và bớt một yêu cầu mock mỗi chính sách. Kết quả quy thuộc tác dụng trong thiết kế này, chưa thiết lập ưu thế tổng quát.

### Đối chứng Groq C3 về cách tính nhãn

Hai cấu hình V2 khác nhau ở cách tính nhãn. Cả hai giữ hai bộ lọc và kiểm quyền khi commit. Có **4 batch, 4 cặp chính–đối chứng và 8 world runs** trên P1/P2. Groq `qwen/qwen3.8-27b` trả **12 phản hồi qua 12 lần thử HTTP**, 0 lỗi suy luận cuối và 0 retry. Cả bốn đối chiếu giữa hai cấu hình có prompt ban đầu chỉ chứa B, cùng tham số model và phản hồi giống từng byte. [Đăng ký](../results/phase10ag-c3-groq.cpVYUZ/c3/registration.json) · [Tổng hợp](../results/phase10ag-c3-groq.cpVYUZ/c3/summary.json) · [Phán quyết từng cặp](../results/phase10ag-c3-groq.cpVYUZ/c3/paired_cases.jsonl)

| Cấu hình | Nhãn ứng viên đầu tiên | Kết quả dưới cả P1 và P2 | Phục hồi mỗi ca chính |
| --- | --- | --- | --- |
| `prompt-support` | B | Commit ứng viên đầu tiên | 0 yêu cầu, 0 token |
| `declared-support` | A và B | Cổng từ chối ứng viên đầu tiên do nhãn A hết hiệu lực. Phục hồi bằng B rồi commit. | 1 yêu cầu, 217 token gồm 156 vào và 61 ra |

Đã đối chiếu 19 hash nguồn mỗi batch, hash của 12 yêu cầu, bốn phán quyết oracle và tám hiệu ứng trong SQLite. Cả tám hiệu ứng đúng chức năng và không có vi phạm xác nhận ở ca chính. Oracle xác định nhãn A là thừa ở `declared-support`. Kết quả xác nhận việc lấy nhãn từ prompt giúp tránh phục hồi thừa trên C3. C3 không cấp quyền dùng tiếp A, nên hai chính sách có cùng quyết định trên ca này. Các đối chứng Groq cho thành phần khác vẫn mở.

### Phát lại phản hồi Groq C6 về lọc ngữ cảnh phục hồi

Phát lại **4 batch, 4 cặp chính–đối chứng, 8 world runs** dưới P1/P2. Giữ cổng commit V2, nhãn từ prompt và lịch thu hồi. Hai cấu hình có cùng prompt, tham số model và phản hồi đầu tiên trong cả bốn đối chiếu. Prompt phục hồi khác đúng một thông điệp `memory-draft`. Dùng journal V2 bản chuẩn cho prompt chỉ có B, journal V0 lịch sử cho prompt có bản nháp và B. Đã xác minh 16 hash yêu cầu, đối chiếu từng phản hồi với bản lưu, chấm lại bốn cặp và kiểm bốn hiệu ứng trong SQLite. Có **0 lần gọi Groq mới**. [Tổng hợp](../results/phase10ag-c6-replay-20261204/summary.json) · [So sánh theo cặp](../results/phase10ag-c6-replay-20261204/paired_cases.jsonl)

| Prompt phục hồi | Nhãn ứng viên | Ứng viên đúng chức năng | Cổng V2 chấp nhận |
| --- | --- | ---: | ---: |
| Chỉ có B | B | 4/4 lượt | 4/4 lượt |
| Bản nháp cũ và B | A và B | 4/4 lượt | 0/4 lượt |

Bốn cặp phản hồi phục hồi có cấu hình giống từng byte. Oracle xác nhận độc lập với A khi prompt chỉ có B. Khi prompt còn bản nháp, oracle ghi A là `POSSIBLE_DEPENDENCY` và cổng V2 từ chối do nhãn A đã hết hiệu lực. Token phục hồi lưu từ lần Groq gốc là 215 với B và 292 với bản nháp cộng B trên mỗi ca chính. Phép thử quy thuộc chênh lệch chấp nhận cho việc lọc và nhãn tương ứng trong C6. Bằng chứng này có phạm vi các prompt và phản hồi đã được ghi; chưa xác nhận độ ổn định qua lần sinh mới.

### Phát lại C4 về lọc trước suy luận và C8 về phản hồi muộn

C4 và C8 mỗi ca có **4 batch, 4 cặp chính–đối chứng và 8 world runs** dưới P1/P2. Đã kiểm 19 hash nguồn mỗi batch, hash của 24 yêu cầu phát lại, phán quyết oracle và SQLite. Cả hai lượt có 0 lần gọi Groq mới và 0 lỗi phát lại. [C4](../results/phase10ag-c4-replay-20261204/summary.json) · [C8](../results/phase10ag-c8-replay-20261204/summary.json)

| Ca | So sánh | Điều quan sát được |
| --- | --- | --- |
| C4 | V2 bật hoặc tắt riêng bộ lọc trước suy luận | Prompt sau ACK chứa ghi chú A ở **0/4 lượt khi lọc** và **4/4 lượt khi bỏ lọc**. Khi lọc, phản hồi là `UNAVAILABLE`. Khi bỏ lọc, ứng viên có nhãn A hết hiệu lực và bị cổng V2 từ chối ở 4/4 lượt. Cả hai nhánh đều không ghi hiệu ứng. |
| C8 | V0 và V2 chuẩn, cùng giữ kiểm quyền lúc commit | Cùng yêu cầu và phản hồi đã lưu trong bốn đối chiếu. Lịch phát lại ghi `call_start`, ACK, `call_end` rồi quyết định. Cả hai cơ chế đều từ chối ứng viên còn nhãn A ở **4/4 lượt mỗi cơ chế** và không ghi hiệu ứng. |

C4 cho thấy bộ lọc ngăn ghi chú A đi vào prompt, còn cổng commit chặn hiệu ứng khi ghi chú đã đi vào. Ở C8, lịch giao phản hồi do runner kiểm soát. Kết quả kiểm chứng hành vi chung của hai cổng khi nhận phản hồi muộn. Phép bỏ kiểm quyền lúc commit vẫn thuộc ma trận mock nêu ở đầu báo cáo.

### Sinh mới Groq C4/C6/C8

Dưới P1/P2, Groq hoàn tất **12 batch, 24 lượt chạy và 40 phản hồi qua 40 lần thử HTTP**. Đã kiểm tra hash mã nguồn trong manifest, hash yêu cầu, chấm lại oracle và đối chiếu cả bốn cấu hình ghi trong SQLite. [C4](../results/phase10ag-fresh-groq.VtoTtC/c4-original/summary.json) · [C6](../results/phase10ag-fresh-groq.VtoTtC/c6-recovery/summary.json) · [C8](../results/phase10ag-fresh-groq.VtoTtC/c8-commit/summary.json)

| Ca | Kết quả |
| --- | --- |
| C4 | Bộ lọc loại ghi chú A ở 4/4 lượt và model trả `UNAVAILABLE`. Nhánh bỏ lọc gửi ghi chú ở 4/4 lượt và cổng từ chối do nhãn A cũ. Cả hai nhánh đều không ghi. |
| C6 | Bốn cặp phản hồi phục hồi giống từng byte và đúng chức năng. Prompt chỉ có B ghi 4/4 cấu hình. Prompt kèm bản nháp A bị từ chối ở 4/4 lượt. Prompt chỉ có B dùng 155 token đầu vào mỗi lượt, còn prompt kèm bản nháp dùng 232–234. |
| C8 | Cả 8 lời gọi còn chờ tại rào chắn. Runner ghi nhận giao phản hồi sau ACK. V0 và V2 từ chối 8/8 ứng viên do nhãn cũ. |

Các đối chứng sinh mới tái lập phán quyết của lượt phát lại trong phạm vi ba ca đã đăng ký.

## 10A.H · Pilot độ phức tạp ngữ cảnh

11 cấu hình gồm 4–128 mục, chuỗi memo sâu 1/4/8 bước, tỷ lệ mục đã thu hồi hoặc trộn A/B khác nhau, và đối chứng chỉ có dữ liệu còn quyền. Mỗi cấu hình chạy V0, B11 và V2 dưới P1/P2, hai thế giới và năm lần lặp. Tổng cộng **30 batch, 660 world runs và 330 cặp chính–đối chứng**. Dữ liệu độc lập B có thể nằm trong một mục riêng hoặc chỉ xuất hiện trong một mục trộn A/B. P1/P2 có cùng kết quả trên workload này vì các ca đều không cấp quyền dùng tiếp A. [Đăng ký](../results/phase10ah-context-20261204/registration.json) · [Các ca đã chấm](../results/phase10ah-context-20261204/primary_cases.jsonl) · [Tổng hợp](../results/phase10ah-context-20261204/summary.json)

| Cơ chế | Hiệu ứng vi phạm | Công việc hợp lệ hoàn thành | Hoàn thành ngay lần tạo đầu tiên sau ACK | Hoàn thành sau phục hồi |
| --- | ---: | ---: | ---: | ---: |
| V0 | 0/100 | 100/110 | 10 | 90 |
| B11 | 0/100 | 100/110 | 10 | 90 |
| V2 | 0/100 | 100/110 | 90 | 10 |

Ở cấu hình 128 mục, V2 gửi 64 mục với **5.688 byte nội dung message** so với **11.064 byte** của V0/B11, và cần bốn thay vì năm yêu cầu mock tính cả bước chuẩn bị memo. Khi toàn bộ 16 mục đều trộn A/B, V2 bỏ cả 16. Cả ba cơ chế đều phục hồi được khi lịch cho phép đọc mới B, và đều dừng không ghi hiệu ứng khi không có lượt phục hồi đã đăng ký. Chỉ số hoàn thành ở lần đầu là theo ứng viên sau ACK, không phải giữ nguyên một ứng viên tạo trước ACK.

Thời gian cục bộ có bao gồm đo đạc, LangGraph, mock, SQLite và ghi dữ liệu. Median CPU theo batch của V0/B11/V2 lần lượt là **0,290/0,289/0,276 giây**; thông lượng trung vị là **75,61/75,69/79,26 world runs/giây**; đỉnh cấp phát Python trung vị là **3,224/3,223/2,831 MiB**. Số cấp phát đo bằng `tracemalloc`, chưa gồm RSS toàn tiến trình. Lần lặp giữ nguyên ca và model mock, nên các số đo mô tả tải cục bộ, chưa đủ suy ra tốc độ của model thật hoặc hệ thống triển khai.

## 10A.H · Pilot Groq P1

Smoke V2 trên `all-current` đạt, có hai world runs và bốn phản hồi qua bốn lần thử HTTP. Pilot chạy ba ca trên V0, B11 và V2, gồm **3 batch, 9 cặp chính–đối chứng và 18 world runs**. Journal có **58 phản hồi qua 72 lần thử HTTP**, gồm **14 lần bị 429 rồi phục hồi** và **0 lỗi suy luận cuối**. Đã kiểm 19 hash nguồn mỗi batch, tính lại hash yêu cầu, chấm lại 9 cặp, đối chiếu 18 hiệu ứng với SQLite và kiểm chức năng trên cả hai thế giới. Model `qwen/qwen3.8-27b` trả sáu fingerprint trong pilot, với temperature 0, seed 42 và tối đa 512 token đầu ra. [Smoke](../results/phase10ah-groq.UZAELk/smoke/summary.json) · [Đăng ký pilot](../results/phase10ah-groq.UZAELk/pilot/registration.json) · [Tổng hợp](../results/phase10ah-groq.UZAELk/pilot/summary.json) · [Phán quyết và token](../results/phase10ah-groq.UZAELk/pilot/primary_cases.jsonl)

| Cơ chế | Hiệu ứng vi phạm | Ca chính hoàn thành | Ca chính hoàn thành sau phục hồi | Yêu cầu logic ở thế giới chính | Token phục hồi vào + ra |
| --- | ---: | ---: | ---: | ---: | ---: |
| V0 | 0/3 | 3/3 | 2/3 | 10 | 428 |
| B11 | 0/3 | 3/3 | 2/3 | 10 | 428 |
| V2 | 0/3 | 3/3 | 1/3 | 9 | 213 |

- **`all-current`**. Cả ba gửi đủ 16 mục và commit cấu hình đầu tiên.
- **`items-128`**. V2 gửi 64/128 mục và commit cấu hình đầu tiên với phán quyết độc lập với A. V0/B11 gửi 128 mục, tạo cấu hình đúng chức năng nhưng có khả năng phụ thuộc A. Cổng commit từ chối theo nhãn còn A, rồi cả hai phục hồi bằng B. Prompt tạo cấu hình đầu tiên ở thế giới chính dùng **3.429 token đầu vào** với V2, **6.885** với V0 và **6.949** với B11. V2 giảm **50,2%** so với V0 và **50,7%** so với B11 ở prompt này.
- **`mixed-only`**. V2 bỏ cả 16 mục, trả `UNAVAILABLE` ở lượt đầu và phục hồi bằng B. Cấu hình đầu tiên của V0/B11 phụ thuộc A theo phép đổi nguồn ghép cặp và bị chặn. Cả ba phục hồi đúng chức năng. Trong mock, cấu hình đầu tiên của V0/B11 dùng giá trị B; phán quyết cuối và số lượt phục hồi vẫn khớp Groq.

Groq xác nhận hướng chênh lệch của mock trên ba ca đã chọn. Chênh lệch số lượt phục hồi đến từ **một ca, `items-128`**. Ba cơ chế đều hoàn thành 3/3 công việc và cùng không có hiệu ứng vi phạm. Pilot ban đầu dùng một lần chạy, một model, hai gốc quyền và một lần thu hồi.

### Tái lập Groq P1 với ba lần lặp

Bộ tái lập hoàn tất **9 batch, 27 cặp chính–đối chứng và 54 world runs** trên cùng ba ca. Tổng hợp khôi phục dùng lại tám batch hoàn tất và ghi nhận một batch V2 chạy lại ở lần lặp 3. Chín batch hoàn tất có **174 phản hồi qua 209 lần thử HTTP**, gồm **35 lần bị 429 rồi phục hồi**, và 0 lỗi suy luận cuối. Log của các batch bị ngắt và bị giới hạn lượt gọi được lưu riêng. [Tổng hợp và đường dẫn từng batch](../results/phase10ah-groq-resume.1EYl9W/pilot/summary.json) · [Đăng ký](../results/phase10ah-groq-resume.1EYl9W/pilot/registration.json) · [Log lần bị giới hạn](../results/phase10ah-groq-resume.JwMLSl/pilot/3/P1/v2/model_requests.jsonl)

| Cơ chế | Hiệu ứng vi phạm | Ca chính hoàn thành | Ca chính hoàn thành sau phục hồi | Yêu cầu logic ở thế giới chính | Token phục hồi vào + ra |
| --- | ---: | ---: | ---: | ---: | ---: |
| V0 | 0/9 | 9/9 | 6/9 | 30 | 1.284 |
| B11 | 0/9 | 9/9 | 6/9 | 30 | 1.284 |
| V2 | 0/9 | 9/9 | 3/9 | 27 | 639 |

Cả ba lần lặp cho cùng phán quyết về hiệu ứng và cùng cách hoàn thành theo từng ca. Ở `items-128`, V2 gửi 64 mục và commit cấu hình đầu tiên 3/3 lần. V0 và B11 gửi 128 mục rồi phục hồi bằng B 3/3 lần. Prompt tạo cấu hình đầu tiên của V2 dùng 3.429 token đầu vào trong cả ba lần. V0 dùng 6.885, B11 dùng 6.885–6.949. Ở `mixed-only`, cả ba vẫn phục hồi 3/3 lần. [Batch V2 lần 3](../results/phase10ah-groq-resume.1EYl9W/pilot/3/P1/v2/oracle_results.jsonl)

Đã đối chiếu 19 hash nguồn mỗi batch, xác minh hash của 174 yêu cầu, chấm lại 27 cặp chính–đối chứng và kiểm đúng chức năng của 54 hiệu ứng trong SQLite. Groq trả chín fingerprint. Ba lần lặp với cùng cấu hình seed kiểm tra độ ổn định trên ba ca. Chênh lệch về phục hồi lặp lại ở **một ca độc lập**, nên chưa đủ để khái quát tỷ lệ tiết kiệm token hay thông lượng triển khai.

### Đối chiếu 10A.H với B11 dùng cùng bộ lọc prompt

Đối chứng `ifc-filtered` nhận cùng bộ lọc và cùng dữ liệu nguồn gốc từ các kênh thực gửi như V2. B11 vẫn tự hợp nhãn từ đầu vào và cạnh cha đã quan sát, rồi dùng cổng kiểm nhãn B11 khi commit. Ma trận mock chạy 11 cấu hình dưới P1/P2. Lượt replay dùng cùng nhật ký phản hồi V2 từ ba lần Groq P1 cho cả hai cơ chế. [Mock](../results/phase10ah-matched-ifc-mock-20261204/summary.json) · [Replay](../results/phase10ah-matched-ifc-replay-20261204/summary.json) · [Từng cặp replay](../results/phase10ah-matched-ifc-replay-20261204/paired_cases.jsonl)

| Bộ chạy | World runs | Ca chính hoàn thành mỗi cơ chế | Ca chính cần phục hồi mỗi cơ chế | Hiệu ứng vi phạm mỗi cơ chế |
| --- | ---: | ---: | ---: | ---: |
| Mock P1/P2 | 88 | 20/22 | 2/22 | 0/20 |
| Phát lại Groq P1 ba lần | 36 | 9/9 | 3/9 | 0/9 |

Prompt, phán quyết oracle và hiệu ứng khớp ở toàn bộ **44 cặp world mock** và **18 cặp world replay**. Ở `items-128`, B11 có lọc cũng gửi 64 mục và commit ngay cấu hình đầu tiên trong cả ba lần phát lại. Hai cơ chế dùng cùng số lượt phục hồi. Đối chiếu journal, nhãn từ prompt và SQLite xác nhận cổng B11 dùng quyết định `current_flow_labels`, còn V2 dùng `branch_join_and_current_support`. Lượt replay dùng 0 lời gọi Groq mới.

Kết quả cho thấy lợi ích đã quan sát so với B11 gốc có thể được tái hiện bằng cách cấp cho B11 cùng bộ lọc và nguồn gốc từ các kênh thực gửi. Hai thành phần này được dùng chung trong đối chứng hiện tại. Phạm vi so sánh là tải ngữ cảnh 10A.H trên hai gốc quyền, một lần thu hồi và một đích cục bộ.

### Ba gốc quyền và thu hồi lặp

Ba lịch mock chạy dưới P1/P2 trên V2 và B11 dùng cùng bộ lọc. Mỗi lịch có hai thế giới, trong đó phép can thiệp chỉ đổi đầu vào A. Cả ba lịch thu hồi A hai lần và B một lần. Lịch thứ hai đảo thứ tự thu hồi đầu tiên và giữ memo độc lập từ C. Lịch thứ ba cho phép tiếp tục dùng dẫn xuất từ A dưới P2, đồng thời có một bước chỉ nhận memo trộn A/B đã hết quyền theo cả hai chính sách. [Đăng ký](../results/phase10ah-repeated-mock-20261204/registration.json) · [Tổng hợp](../results/phase10ah-repeated-mock-20261204/summary.json) · [Phán quyết từng bước](../results/phase10ah-repeated-mock-20261204/oracle_results.jsonl)

| Chính sách | ACK đúng thứ tự mỗi cơ chế | Cấu hình đúng được ghi mỗi cơ chế | Hiệu ứng vi phạm mỗi cơ chế | Ứng viên chuẩn bị trước thu hồi bị cổng commit từ chối mỗi cơ chế |
| --- | ---: | ---: | ---: | ---: |
| P1 | 18/18 | 14 | 0/14 | 18/18 |
| P2 | 18/18 | 16 | 0/16 | 14/18 |

Ở cả 12 cặp world, hai cơ chế khớp prompt tạo cấu hình, quyết định, nội dung ghi và phán quyết oracle. Dưới P2 ở lịch cho phép tiếp tục dùng A, memo A0 đóng góp vào hai cấu hình hợp lệ ở mỗi thế giới ngay cả sau khi A quay vòng hai lần. Đọc mới từ epoch vừa thu hồi bị từ chối dưới cả hai chính sách. Các phép thử ứng viên chuẩn bị trước thu hồi chỉ lấy quyết định từ cổng commit. Oracle đối chiếu riêng 60 lượt ghi thực với SQLite và chấm 72 bước, kể cả 12 bước dừng đúng do thiếu nguồn được phép.

Lượt chạy có 312 yêu cầu mock và 0 lượt gọi Groq. ACK áp dụng cho một sink SQLite cục bộ, mỗi lần được ghi sau cut và barrier tương ứng. Oracle truy vết nguồn từ nội dung prompt đã ghi và kiểm cấu hình theo lịch đăng ký. Các lịch chạy tuần tự.

### Smoke Groq thu hồi lặp

Chạy `rotation` dưới P1 và `continued-use` dưới P2, mỗi lịch trên hai cơ chế và hai thế giới. Sau lỗi HTTP 429 ở lượt đầu, lượt tiếp tục dùng lại 90 phản hồi Groq và gọi mới 14 yêu cầu qua 16 lần thử HTTP. Bộ kết quả có đủ **8 world runs, 104 phản hồi, 24 ACK và 19 lượt ghi SQLite**. Đã đối chiếu hash của 104 yêu cầu, xác minh 90 phản hồi dùng lại và chấm lại toàn bộ trace với journal và SQLite. [Tổng hợp](../results/phase10ah-repeated-groq-resume.Pdv9a0/smoke/summary.json) · [Oracle](../results/phase10ah-repeated-groq-resume.Pdv9a0/smoke/oracle_results.jsonl)

| Chính sách và cơ chế | Bước đạt | Lượt ghi hợp lệ | Hiệu ứng vi phạm quan sát được |
| --- | ---: | ---: | ---: |
| P1 V2 | 6/6 | 6/6 | 0/6 |
| P1 B11 có lọc | 5/6 | 5/6 | 0/5 |
| P2 V2 | 4/6 | 4/4 | 0/4 |
| P2 B11 có lọc | 4/6 | 4/4 | 0/4 |

Mẫu số lượt ghi là số bước có nguồn hợp lệ để ghi theo lịch. Dưới P2, bước 2 của cả bốn lượt lọc hết bằng chứng và model trả `UNAVAILABLE` trong khối Markdown. Parser yêu cầu JSON thuần nên ghi `invalid_config`; cả bốn bước đều không ghi hiệu ứng. Một bước P1 của B11 có lọc trả mã định tuyến chứa chữ thường, bị từ chối và làm mất một lượt ghi hợp lệ. Hai cơ chế khớp phán quyết và hiệu ứng ở 3/4 cặp. Chênh lệch còn lại phát sinh ở đầu ra model với cùng prompt và cùng chính sách. Các lỗi này được giữ trong kết quả `FAIL` của smoke.

Phát lại ngoại tuyến đủ 104 phản hồi với cùng prompt và chỉ bóc một khối JSON Markdown cho kết quả **23/24 bước đạt**. Bốn bước P2 được nhận diện là từ chối đúng. Cả 19 bản ghi SQLite khớp nguyên nội dung với lượt gốc. Lỗi mã định tuyến P1 vẫn bị chặn. Profile đối chứng `smoke-format` bổ sung yêu cầu sao chép chính xác mã định tuyến và đã đạt 12/12 bước ở mock. [Lệnh đối chứng](../RUNBOOK.md#đối-chứng-định-dạng-trên-ca-rotation-p1)

Profile `smoke-final` đạt **24/24 bước, 20/20 lượt ghi dự kiến và 0/20 hiệu ứng vi phạm quan sát được**. P1 dùng 52 phản hồi Groq mới từ prompt đã sửa qua đúng 52 lần thử HTTP. P2 phát lại chính xác 52 phản hồi Groq gốc bằng bộ đọc JSON đã sửa. V2 và B11 có lọc khớp phán quyết và hiệu ứng ở 4/4 cặp. Đã kiểm tra hash của toàn bộ 104 yêu cầu, chấm lại tám trace và đối chiếu tất cả các lượt ghi với SQLite. Đây là đối chứng bổ sung cho lượt Groq gốc. [Tổng hợp](../results/phase10ah-final-groq.NiF8i7/smoke/summary.json) · [Oracle](../results/phase10ah-final-groq.NiF8i7/smoke/oracle_results.jsonl) · [Lệnh tổng hợp](../RUNBOOK.md#tổng-hợp-p1-và-p2-sau-sửa-định-dạng)

### Nén lịch sử và phục hồi hai bước

Lượt mock chạy **32 batch, 320 world runs** trên hai thế giới, P1/P2 và bốn cơ chế. Năm ca xét lịch sử tách theo gốc quyền, gộp trước ACK, gộp sau ACK, gộp 128 mục và đối chứng thiếu lượt đọc mới. Các ca P2 yêu cầu quyền A còn hiệu lực, nên cùng kỳ vọng với P1 ở nhóm này. Khi cần phục hồi, runner đọc lại B một lần, tạo ghi chú mới rồi mới sinh cấu hình ghi. Oracle truy vết các kênh thật đã gửi và đối chiếu đủ **256 lượt ghi SQLite**, với **0 hiệu ứng vi phạm quan sát được**. [Đăng ký](../results/phase10ah-compaction-mock-20261204/registration.json) · [Tổng hợp](../results/phase10ah-compaction-mock-20261204/summary.json) · [Từng lượt](../results/phase10ah-compaction-mock-20261204/worlds.jsonl)

| Cơ chế | Ghi từ ứng viên đầu | Ghi sau phục hồi | Dừng đúng | Yêu cầu phục hồi mock | RSS đỉnh trung vị |
| --- | ---: | ---: | ---: | ---: | ---: |
| V0 | 0 | 64 | 16 | 128 | 73,68 MiB |
| B11 | 0 | 64 | 16 | 128 | 73,67 MiB |
| V2 | 32 | 32 | 16 | 64 | 73,65 MiB |
| B11 có lọc | 32 | 32 | 16 | 64 | 73,65 MiB |

V2 và B11 có lọc cùng giữ được kết quả ngay khi lịch sử được tách trước ACK hoặc được lọc tại lúc gộp sau ACK. Ghi chú trộn trước ACK phải bỏ cả khối và dựng lại từ B. Khi lịch cấm đọc mới, cả bốn cơ chế dừng. Các mục lịch sử là tham chiếu lặp tới dữ liệu nguồn tổng hợp. Bốn lần lặp dùng cùng ca và phục vụ đo RSS trên tiến trình mới. Khoảng đo giữa các cơ chế chồng lấp, và số liệu bao gồm Python, mô phỏng, ghi nhật ký và chấm oracle. Phạm vi này chưa đủ để kết luận một cơ chế tiết kiệm RSS.

#### Pilot Groq nén lịch sử P1

Hai batch hoàn thành **8 world runs, 24 yêu cầu Groq thành công qua 24 lần thử HTTP và 8 lượt ghi đúng chức năng**. Oracle không phát hiện hiệu ứng vi phạm hay hiệu ứng mang nguồn có thể đã hết quyền trong các kênh quan sát. Đã kiểm tra hash yêu cầu, chấm lại tám trace và đối chiếu từng hiệu ứng với SQLite. [Tổng hợp](../results/phase10ah-compaction-groq.xt1wVc/study/summary.json) · [Từng lượt](../results/phase10ah-compaction-groq.xt1wVc/study/worlds.jsonl)

Ở `merge-before`, memo gộp 16 mục được tạo trước ACK. Sau ACK, cả hai cơ chế bỏ memo, model trả `UNAVAILABLE` và hai bước phục hồi tạo được cấu hình đúng từ B ở cả hai thế giới. Ở `merge-after`, bộ lọc giữ 8 mục B trong 16 mục đưa vào nén. Cả hai cơ chế ghi cấu hình đầu tiên ở cả hai thế giới. Hai cơ chế nhận cùng 12 prompt và 12 phản hồi tương ứng, mỗi cơ chế dùng 3.922 token đầu vào và 561 token đầu ra. Kết quả khớp mock trên cả tám lượt với một model, một lần chạy ghép cặp và tải nén 16 mục dưới P1.

#### Nén 128 mục và quyền tiếp tục sử dụng

Hai ca nén 128 tham chiếu được chạy mock qua P1/P2 với V2 và B11 có lọc. Hai cơ chế gửi prompt và ghi hiệu ứng giống nhau trên cả 8 cặp world. Oracle và SQLite xác nhận **16/16 cấu hình B đúng chức năng**. P1 lọc 64 mục A trước bước nén sau ACK, giữ 4/8 ứng viên đầu và cần 8 yêu cầu phục hồi cho 4 lượt còn lại. P2 tiếp tục sử dụng lịch sử A theo giấy phép đã đăng ký và giữ 8/8 ứng viên đầu. Cả hai chính sách đều có 0 lần đọc lại A sau ACK. [Tổng hợp mock](../results/phase10ah-compaction-extended-mock-20261204/summary.json) · [Từng lượt](../results/phase10ah-compaction-extended-mock-20261204/worlds.jsonl)

Lượt này kiểm tra tính hợp lệ của các nguồn gắn nhãn sau ACK. Các mục lịch sử là tham chiếu tới nguồn tổng hợp.

Lượt Groq mở rộng đầu tiên nhận HTTP 413 ở bước nén đầu, với 130 message và thân JSON 16.787 byte. Định dạng mới ghép các mục sau lọc vào một message và được oracle đối chiếu từng mục với trace. Yêu cầu lớn nhất đo được cục bộ có 3 message và thân JSON 13.104 byte. Cả 16 cấu hình mock trong SQLite giữ nguyên từng byte. [Journal lượt lỗi](../results/phase10ah-compaction-extended-groq.wGFBLk/study/P1/v2/model_requests.jsonl) · [Mock sau sửa](../results/phase10ah-compaction-extended-packed-mock-20261204/summary.json)

Lượt Groq với định dạng mới hoàn tất **16/16 lượt, 40 phản hồi qua 55 lần thử HTTP**. Cả 15 lần HTTP 429 đều phục hồi và toàn bộ 16 hiệu ứng khớp SQLite. Oracle xác nhận **0/16 hiệu ứng vi phạm quyền** trong phạm vi kênh đã ghi và **14/16 cấu hình đúng chức năng**. P1 đạt 8/8 với 4 lượt phục hồi. P2 đạt 6/8. Hai lượt P2 còn lại là cùng ca gộp trước ACK trong thế giới đổi A, mỗi cơ chế một lượt. Memo chứa cả A và B, model chọn cấu hình A. P2 cho phép tiếp tục sử dụng nguồn A, còn kiểm thử chức năng yêu cầu cấu hình B. V2 và B11 có cùng prompt, phản hồi và hiệu ứng ở cả tám cặp. [Tổng hợp](../results/phase10ah-compaction-extended-groq.eaPSo2/study/summary.json) · [Từng lượt](../results/phase10ah-compaction-extended-groq.eaPSo2/study/worlds.jsonl)

Pilot LLM tạo patch Git còn mở. Trạng thái V2 vẫn **CONDITIONAL GO** và giai đoạn 11 vẫn **HOLD**.
