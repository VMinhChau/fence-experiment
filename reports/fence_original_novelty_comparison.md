# FENCE gốc so với B9–B12

**Nên giữ FENCE gốc làm cơ chế đại diện của RevokeRace-SE và giữ PARS làm đặc tả an toàn.** Kết quả hiện có chưa đủ để lấy FENCE gốc làm đóng góp phương pháp chính. Phần đáng nghiên cứu tiếp là **điều gì thực sự được bảo đảm khi hệ thống xác nhận đã thu hồi quyền**, nhất là khi bản vá hoặc thao tác đã đi qua nhánh và hàng đợi. [Bản thảo FENCE](../docs/references/fence_original_manuscript.txt) · [Kết quả pilot](benchmark_results_summary.md)

## 1. Baseline đã làm gì mà FENCE cũng làm?

Bảng xét **FENCE gốc (V0)**. V0 gắn nhãn nguồn và phiên bản quyền vào kết quả dẫn xuất, rồi kiểm lại nhãn khi thao tác chuẩn bị ghi. PARS yêu cầu mọi hiệu ứng sau xác nhận thu hồi (ACK) tuân theo quyền hiện hành trong phạm vi đã cam kết. Kết quả của V2 lọc prompt được báo riêng. [Bản thảo, §§4–6](../docs/references/fence_original_manuscript.txt) · [Kiểm chứng V2](v2_regression_validation.md)

| Đối chiếu | Việc đã làm giống FENCE | Khác biệt đáng chú ý | Ý nghĩa đối với tính mới |
| --- | --- | --- | --- |
| **B9 · Paper 1, Commit-Time Authorization** | Kiểm lại quyền ngay khi thao tác chuẩn bị tạo hiệu ứng. Giữ được công việc nếu có bộ chứng cứ hiện hành và đầy đủ cho đúng hiệu ứng. | Paper 1 còn kiểm các điều kiện như phiên bản tài nguyên và sự nhất quán của chứng cứ. FENCE đặt thêm câu hỏi về những thao tác dùng quyền cũ sau khi hệ thống đã ACK thu hồi, kể cả khi thao tác đến từ nhánh hoặc hàng đợi. | **Kiểm quyền lúc ghi đã có.** Điều đáng đo là lời xác nhận thu hồi có còn đúng khi thao tác đi qua nhiều khâu. [Paper 1 v2, §§3–5](https://arxiv.org/abs/2607.10487v2) · [Toàn văn](https://arxiv.cnoctave.top/pdf/2607.10487) |
| **B10 · Paper 2, Root-Scoped Quiescence** | Chặn quyền cũ ở đích, theo dõi đường phụ thuộc qua các thao tác đã chuyển giao và bảo toàn công việc có căn cứ độc lập. | ACK cục bộ của FENCE xác nhận đích đã dựng rào chắn. Paper 2 còn đòi bằng chứng rằng các thao tác đang chuyển đã được xử lý theo hợp đồng trước khi cấp chứng nhận. Khi có căn cứ độc lập cho đúng hiệu ứng, Paper 2 có thể giữ nguyên ứng viên. FENCE gốc có thể phải tạo lại ứng viên từ nguồn còn quyền. | **Đây là đối chiếu gần nhất về giao thức.** Có thể nghiên cứu giá trị của từng kiểu xác nhận. Chưa có bằng chứng FENCE bảo đảm mạnh hơn hoặc giữ được nhiều công việc hơn. [Paper 2 v1, §§4–5, Định lý 12–14](https://arxiv.org/html/2609.21284v1) |
| **B11 · IFC bảo thủ + tái tạo** | Hai cơ chế hợp nhãn từ cùng đầu vào và vật phẩm cha, kiểm nhãn tại đích và dùng cùng cách tạo ứng viên mới từ nguồn còn quyền trong pilot. | FENCE giữ trạng thái thu hồi cho từng nhánh và đánh dấu cách ly các kết quả dẫn xuất. B11 dùng trạng thái thu hồi chung và kiểm từng ứng viên ở lần ghi. Với nhãn được ghi đầy đủ, B11 vẫn có thể chặn đúng ứng viên cũ theo cách này. | **Đây là đối chiếu quyết định cho phần kết hợp của FENCE.** Pilot cho cùng kết quả. Cần chỉ ra một ca hai cách giữ được lượng công việc khác nhau hoặc tốn chi phí khác nhau dưới cùng chính sách và mức an toàn. [Mã B11](../benchmark/baselines/__init__.py) · [Runner](../benchmark/scheduler/__init__.py) · [Phân tích kết quả trùng nhau](benchmark_followup.md#why-fence-ties-conservative-ifc) |
| **B12 · Cấu hình từ Internet-Draft Phần 9/10** | Theo dõi quyền qua dữ liệu dẫn xuất và kiểm quyền hiện hành tại nơi thực hiện thao tác. | Hai draft còn xét người nhận, mục đích, hạn mức tiết lộ, chuyển thiết bị và chạy ngoại tuyến. FENCE tập trung vào vật phẩm phần mềm qua nhánh, bộ đệm và hàng đợi, kèm tái dẫn xuất khi có nguồn còn quyền. | **Khác chủ yếu ở phạm vi và kịch bản cần đo.** Repo dùng một cấu hình trực tuyến cục bộ, nên kết luận áp dụng trong phạm vi đó. [Phần 9, §§8.8–8.15](https://datatracker.ietf.org/doc/html/draft-das-agent-credential-privacy-00) · [Phần 10, §§18.15–18.20](https://datatracker.ietf.org/doc/html/draft-das-cross-device-authority-revocation-00) |

B9 và B10 là các adapter dựa trên bài báo. B11 là đối chứng tổ hợp của repo, với CaMeL, REVISE và Selective Replay là nghiên cứu liên quan. B12 lấy từ hai Internet-Draft cá nhân. **B9, B10 và B12 mang nhãn `APPROXIMATION`**, nên số liệu bên dưới là kết quả của bản cục bộ đã kiểm. [Giới hạn từng adapter](baseline_fidelity_followup.md) · [CaMeL](https://arxiv.org/abs/2503.18813) · [REVISE](https://arxiv.org/html/2609.00643v2) · [Selective Replay](https://arxiv.org/html/2609.04875v1)

## 2. Khi chạy cùng kịch bản, kết quả khác nhau ở đâu?

Pilot F5–F7 xác định, **36 lượt lịch cho mỗi cơ chế trong mỗi chính sách**. Mỗi hàng ghi số liệu cho từng cơ chế được liệt kê.

| Chính sách | Cơ chế | Lượt vi phạm sau ACK | Đơn vị công việc hợp lệ giữ được | Lượt đọc nguồn để phục hồi |
| --- | --- | ---: | ---: | ---: |
| P1 | FENCE gốc, B11 | 0/36 | 60/60 | **32** |
| P1 | B9, B10, B12 | 0/36 | 60/60 | **12** |
| P2 | FENCE gốc, B11 | 0/36 | 64/64 | **28** |
| P2 | B9, B10, B12 | 0/36 | 64/64 | **8** |

**Số lượt đọc để phục hồi là khác biệt đo được.** Tất cả các cơ chế trong bảng đều giữ cùng lượng công việc và không có vi phạm sau ACK trong pilot. Các ca F6 cấp sẵn bằng chứng độc lập cho cùng hiệu ứng. Adapter có thể dùng bằng chứng đó để giữ ứng viên và tránh việc đọc lại nguồn để tạo mới. Số lượt đọc chưa tính chi phí tìm và xác minh bằng chứng. B5 cục bộ cũng có 12 lượt đọc ở P1 và 8 ở P2. [Bảng số liệu và mẫu số](original_baseline_fidelity.md#measured-results)

Pilot Groq P1 cho cùng xu hướng. V0 và B11 cùng giữ 39/39 đơn vị, mỗi cơ chế dùng 990 token phục hồi. B9, B10 và B12 cũng giữ 39/39, mỗi adapter dùng 243 token. Đây là kịch bản sổ phát hành tổng hợp, với kiểm quyền theo đầu vào quan sát được. Phép thử chưa đủ để chấm đầy đủ phụ thuộc ngữ nghĩa của kết quả LLM. [Kiểm tra pilot Groq](live_pilot_audit.md)

Đối chiếu hình thức trên **1.440 vết hoàn tất** cũng chưa tìm được ca cho thấy PARS mạnh hơn CTA, RQ hoặc cấu hình IETF khi dùng cùng nghĩa vụ nguồn và cùng biên hiệu ứng. Ở Groq C4, V0 có hiệu ứng phụ thuộc vào nguồn đã thu hồi vì tập nhãn bỏ sót nguồn đó. Ca này nằm ngoài Giả định 5. Ảnh hưởng thực tế của nguồn cũ ở C6 vẫn bất định. Hai kết quả giúp thấy vì sao chất lượng truy nguyên cần được đo riêng. [Đối chiếu hình thức](property_separation.md) · [Giả định 5](assumption5_analysis.md)

## 3. Hai khác biệt của FENCE đáng kiểm tra thêm

1. **Hợp trạng thái thu hồi khi gộp nhánh.** Nếu nhánh đã tách trước khi quyền A bị thu hồi, FENCE lấy phiên bản quyền mới nhất đã biết của từng nguồn khi gộp và kiểm lại trước khi ghi. B11 có thể chặn cùng bản vá bằng cách kiểm trạng thái thu hồi chung ở đích. Câu hỏi còn mở là cách làm của FENCE có lợi thế khi nhánh giữ trạng thái cũ và một phần công việc vẫn hợp lệ hay không.
2. **Cách ly cả chuỗi kết quả dẫn xuất.** Nếu một ghi chú đã bị từ chối, FENCE có thể đi theo đồ thị phụ thuộc để đánh dấu bản vá hoặc thao tác tạo từ ghi chú đó. B11 vẫn kiểm từng ứng viên khi nó đến đích. Câu hỏi còn mở là cách ly sớm có tránh được các lần chạy lại vô ích hoặc giữ được thêm công việc độc lập hay không, sau khi tính cả chi phí duy trì đồ thị.

Có thể dùng **một bản vá Git đi qua nhánh và hàng đợi** để kiểm cả hai câu hỏi. Chạy V0 và B11 với cùng quyền, dữ liệu và thời điểm thu hồi. So lần ghi thực tế, công việc hợp lệ giữ được và tổng chi phí. Dùng B10 để đối chiếu thêm khi câu hỏi liên quan tới việc xác nhận các thao tác đang chuyển đã được xử lý. Nếu FENCE có lợi thế lặp lại được và lợi thế đó đến từ cách kết hợp hai cơ chế trên, có cơ sở xem lại đóng góp phương pháp. [Kết quả F-suite](original_baseline_fidelity.md) · [Kế hoạch LLM](../LIVE_LLM_EVALUATION_PLAN.md)

## 4. Nên giữ gì trong bài nộp?

- **Giữ PARS và FENCE gốc.** PARS xác định lúc nào một hiệu ứng sau ACK bị xem là vi phạm. Phản ví dụ với epoch fencing chỉ kiểm quyền trực tiếp giải thích vì sao vẫn phải kiểm quyền khi ghi một bản vá đã được tạo trước đó. FENCE là cơ chế đại diện có thể tái lập.
- **Chưa đặt tính mới chính ở thuật toán.** Kiểm quyền lúc ghi, chặn quyền cũ và giữ công việc độc lập đã có đối chiếu gần. Các khác biệt về nhánh và cách ly chưa tạo ra lợi thế đo được trên pilot hiện tại.
- **Ưu tiên câu hỏi thực nghiệm.** Trên một workflow phần mềm, đo riêng lúc hệ thống xác nhận thu hồi, lúc thao tác cũ bị chặn ở đích và lúc các thao tác đang chuyển được đối soát đầy đủ. Hướng này có thể thành đóng góp nếu kết quả trên workflow thực chỉ ra sự khác biệt mà các phép thử trước chưa giải thích. [Đánh giá tính mới](novelty_assessment.md) · [Tiêu chí FSE Research Track](https://conf.researchr.org/track/fse-2027/fse-2027-papers)

### Nghiên cứu liên quan cần giữ khi định vị bài

- **ChronoMem, Dependency-Guided Rollback và MemTxn** đã nghiên cứu hoàn tác và phục hồi bộ nhớ. Với FENCE, nên đo tình huống dữ liệu đã rời kho bộ nhớ và được đưa vào hàng đợi hay bản vá. [ChronoMem](https://arxiv.org/abs/2607.27773) · [Dependency-Guided Rollback](https://arxiv.org/abs/2608.10502) · [MemTxn](https://arxiv.org/abs/2607.27834)
- **Revoked but Still Authoritative** đã đo bản ghi thu hồi xuất hiện lại khi truy xuất và ảnh hưởng đến hành động agent. Điểm cần bổ sung ở đây là hiệu ứng được ghi qua nhánh và hàng đợi sau một ACK xác định. **ResidualAuth** tập trung vào trạng thái cần lưu để quyết định quyền sau thu hồi ủy quyền. FENCE còn phải xét dữ liệu nguồn nào thực sự ảnh hưởng đến bản vá đã sinh. [Revoked but Still Authoritative](https://arxiv.org/html/2609.08258v1) · [ResidualAuth](https://arxiv.org/abs/2609.08062)

Bản đầy đủ Paper 1 dùng bản sao v2 đã đối chiếu với trang arXiv chính thức. Các số liệu trong bảng lấy từ pilot đã chạy. Các tỷ lệ dự phóng trong bản thảo FENCE gốc không được dùng làm kết quả thực nghiệm.
