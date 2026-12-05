# Kiểm chứng G2 và G4 cho RevokeRace-SE

05/12/2026 · **Danh mục 150 ca tổng hợp đã qua kiểm chứng fixture. Benchmark đầy đủ `HOLD` với 296/1.200 tổ hợp đã chạy qua 13 cơ chế.** G2 có bằng chứng hẹp về hành động sửa lỗi B5 đối chiếu mã tác giả. G4 có bằng chứng từ Git để chọn điều kiện đo chi phí chứng cứ. [Kiểm chứng mới nhất](#phase11-catalog-validation) · [Kiểm chứng G2/G4 ban đầu](../results/g2-g4-20261205/audit.json)

## G2 · Độ trung thực của baseline

### Kiểm chứng thực thi

Chạy lại **103 unit test** và **5.252 bản ghi từ sáu bộ chạy xác định**. Tất cả test đạt. Sáu bộ bản ghi khớp từng byte với bản lưu. Số lượt dưới đây là số lần thực thi cơ chế trên lịch và chính sách đã đăng ký.

| Bộ đối chiếu | Bản ghi | Đối chiếu với bản lưu |
| --- | ---: | --- |
| F5–F7 và CTX, `original-v1`, P1/P2 | 1.092 | Khớp hai bộ P1/P2 |
| F1–F4, `original-v1`, P1/P2 | 1.664 | Khớp bộ mở rộng F1–F4 |
| Bridge v3 | 576 | Khớp bộ profile v3 |
| Extension v3 | 1.792 | Khớp bộ profile v3 |
| Lifecycle v3 | 128 | Khớp bộ tám adapter v3 |

### Đối chiếu cơ chế và giới hạn

| Baseline | Hành vi có bằng chứng | Phạm vi sử dụng và phần cần xác minh |
| --- | --- | --- |
| B1–B3, B8 | Thu hồi trực tiếp, reset, khởi động lại từng agent và rào chắn epoch. B3 bỏ trạng thái cục bộ của agent đã đọc quyền bị thu hồi; B8 kiểm epoch của tay nắm quyền. | `REPRODUCED` cho mô hình tuần tự đã đăng ký. Dùng làm các mốc đối chứng cục bộ. [Đặc tả](baseline_specifications.md) · [Kiểm thử B3](../tests/test_original_baselines.py) |
| B4 ChronoMem | Phiên bản tuyến tính của bộ nhớ và rollback về snapshot trước lỗi đã chẩn đoán. | `APPROXIMATION`. Đặc tả ChronoMem còn có chẩn đoán và workflow bộ nhớ riêng. Cần đối chiếu chọn phiên bản và phục hồi trên workflow tương ứng trước khi so sánh toàn cơ chế. [ChronoMem](https://arxiv.org/abs/2607.27773) · [Adapter](../benchmark/baselines/original.py) |
| B5 Dependency Rollback | Tìm hậu duệ trên đồ thị khai báo và giữ lại khi có bằng chứng thay thế đã niêm phong, khớp đúng hiệu ứng. | `APPROXIMATION`. Nhánh bảo toàn theo cha còn hợp lệ chưa xác nhận đủ bằng chứng cho nội dung phụ thuộc nhiều cha. Cần đối chiếu với đồ thị phụ thuộc, điều kiện giữ nút và engine tái chạy của bài báo. [Nguồn](https://arxiv.org/abs/2608.10502) · [Adapter](../benchmark/baselines/original.py) |
| B6 MemTxn | Kiểm trích dẫn theo thứ tự và khôi phục cả map đang nhìn thấy sau rollback. | `APPROXIMATION`. Bộ cục bộ còn thiếu kiểm chứng quản lý phiên bản khi có xung đột và khôi phục bền sau sự cố. [MemTxn](https://arxiv.org/abs/2607.27834) · [Kiểm thử B6](../tests/test_original_baselines.py) |
| B7 thực thi quyền trực tiếp | Cổng cục bộ kiểm mô tả hiệu ứng, đích và tay nắm quyền hiện hành. Biên ACK ở nguồn. | `APPROXIMATION`. Phạm vi là quyền trực tiếp và một đích, với các quy tắc mô hình hóa. CaMeL có kiến trúc kiểm luồng dữ liệu và điều khiển riêng. [Nguồn CaMeL](https://arxiv.org/abs/2503.18813) · [Ánh xạ B7](original_baseline_fidelity.md#source-to-code-mapping) |
| B9 CommitGate | Một bộ chứng cứ toàn vẹn còn hiệu lực, ràng buộc đúng hiệu ứng. Đối chứng riêng về bảo lưu hữu hạn và tiêu thụ một lần có giao dịch SQLite. | `APPROXIMATION`. So sánh chung dùng profile thu hồi ngay. Khoản bảo lưu còn hiệu lực thuộc đối chứng riêng. Chương trình tác giả được bài báo công bố; lần kiểm tra này chưa truy cập được endpoint artifact để chạy đối chiếu. [CTA v2](https://arxiv.org/pdf/2607.10487v2) · [Đối chứng](../tests/test_baseline_fidelity.py) |
| B10 Root-Scoped Quiescence | Cắt gốc, rào tại đích, niêm phong token, receipt kết thúc và gắn lại đúng hiệu ứng với bằng chứng độc lập. | `APPROXIMATION`. Một đích và một kênh, với bên cấp receipt tổng hợp. Bài báo có bộ sổ sự kiện bền 17 ca. Chưa tái lập bộ đó, recovery sau sự cố và chứng nhận qua nhiều đích. ACK cục bộ và chứng nhận quiescence có phạm vi khác nhau. [Paper 2 v1 §4–7](https://arxiv.org/html/2609.21284v1) · [Profile](baseline_fidelity_followup.md#third-local-profiles) |
| B11 IFC bảo thủ và tái tạo | Hợp nhãn bảo thủ, kiểm quyền tại đích và phục hồi trong prompt sạch. Nhánh `ifc-filtered` có cùng bộ lọc với V2. | `REPRODUCED` theo hợp đồng cục bộ đã định nghĩa cho đối chứng tổ hợp. Ghi rõ giới hạn kênh, hiệu ứng và giả định khi dùng làm mốc cho V2. [Đặc tả B11](baseline_specifications.md) · [Đối chứng bộ lọc](v2_component_and_context_study.md#đối-chiếu-10ah-với-b11-dùng-cùng-bộ-lọc-prompt) |
| B12 IETF Phần 9/10 `-00` | Sổ điều kiện tiết lộ cục bộ theo nguồn/người nhận và rào quyền hiện hành gắn đúng hiệu ứng. | `APPROXIMATION` cho cấu hình tham chiếu đã chọn từ hai Internet-Draft cá nhân. Tiếp tục tách hạn mức cục bộ, bảo vệ lưu bền qua khởi động lại, thực thi phân tán và ngoại tuyến. [Phần 9](https://datatracker.ietf.org/doc/html/draft-das-agent-credential-privacy-00) · [Phần 10](https://datatracker.ietf.org/doc/html/draft-das-cross-device-authority-revocation-00) |

**Quyết định G2.** Dùng các adapter đã kiểm cho các so sánh ghi đúng profile, biên ACK và giả định. Giữ nhãn `APPROXIMATION` của B4–B7, B9, B10 và B12. Phần đối chiếu triển khai upstream và các biên thực thi rộng hơn vẫn mở. [Đặc tả nguồn](baseline_specifications.md) · [So sánh F-suite](original_baseline_fidelity.md) · [Kiểm tra độ trung thực](baseline_fidelity_followup.md)

## G4 · Câu hỏi mà mở rộng sẽ trả lời

### Hai tín hiệu đã kiểm

**V2 và B11 dùng cùng bộ lọc.** Đối chiếu lại 22 cặp mock và 9 cặp phát lại, mỗi cặp gồm thế giới chính và thế giới chỉ đổi A. Oracle trùng ở tất cả các cặp. Trong lượt Groq nén lịch sử, V2 và B11 có cùng kết quả quan sát ở 8/8 cặp theo thế giới. Mỗi cơ chế ghi một cấu hình sai mục tiêu trong P2 dù hiệu ứng đó được phép về quyền. Trên Requests, cả V0, V2 và B11 đạt 4/4 lượt mỗi cơ chế. Kết quả hiện tại hỗ trợ so sánh về tác dụng của bộ lọc, trong khi lợi thế phục hồi riêng của V2 trước B11 có lọc chưa xuất hiện trên các ca đã đo. [Đối chứng bộ lọc](v2_component_and_context_study.md#đối-chiếu-10ah-với-b11-dùng-cùng-bộ-lọc-prompt) · [Git Requests](git_patch_pilot.md#pilot-trên-psfrequests)

**Chi phí gắn lại quyền trong F6.** Đọc lại ledger độc lập của 50 lượt so sánh P1, gồm hai ca, năm lịch mà hiệu ứng xảy ra sau ACK và năm cơ chế. Cả năm cơ chế trong từng ca đều giữ đủ 10 hiệu ứng đúng chức năng, hợp lệ về quyền. Mỗi dòng dưới đây báo số liệu **cho một cơ chế** qua năm lịch của ca tương ứng.

| Ca | Profile | Giữ đúng ứng viên đích | Lượt đọc để có bằng chứng thay thế | Lượt đọc tái tạo | Tổng lượt đọc thành công |
| --- | --- | ---: | ---: | ---: | ---: |
| F6-X1, bằng chứng độc lập khớp chính hiệu ứng | V0 hoặc B11 | 0/5 | 10 | 10 | 35 |
| F6-X1, bằng chứng độc lập khớp chính hiệu ứng | B9, B10 hoặc B12 | 5/5 | 10 | 0 | 25 |
| F6-X2, bằng chứng dẫn đến hiệu ứng khác | Mỗi cơ chế trong năm cơ chế | 0/5 | 5 | 10 | 30 |

Trong F6-X1, các adapter gắn lại tránh **hai lượt đọc tái tạo mỗi lịch** khi cùng được cấp sẵn bằng chứng khớp đích. F6-X2 là đối chứng biên khớp hiệu ứng. Tất cả vẫn tái tạo khi bằng chứng thay thế dẫn đến hiệu ứng khác. Số lượt đọc quan sát được chưa tính công tìm, tạo và xác minh chứng cứ trong ứng dụng bên ngoài fixture. [Số liệu từng lịch và loại đọc](../results/g2-g4-20261205/audit.json)

### Đề cương cho bước mở rộng nhỏ

**Câu hỏi chính.** Khi xác nhận thu hồi theo P1 ở cùng đích, lợi ích giữ ứng viên gốc bằng chứng cứ độc lập còn bao nhiêu sau khi tính công thu thập và xác minh chứng cứ? Kết quả thay đổi thế nào khi chứng cứ có sẵn, phải tạo mới hoặc chỉ hỗ trợ một hiệu ứng khác?

| Thành phần | Đề cương |
| --- | --- |
| So sánh | Cùng tác vụ patch, cùng lịch cắt quyền, cùng dữ liệu và quyền ở đích. Đo tái tạo có quyền và gắn lại đúng hiệu ứng. Dùng V0/B11 làm mốc cục bộ. B9/B10/B12 có thể được báo song song với nhãn profile và chứng nhận nội bộ của từng cơ chế. |
| Ba điều kiện | Chứng cứ độc lập có sẵn và khớp; cần thu thập chứng cứ độc lập rồi xác minh khớp; chứng cứ dẫn đến payload khác nên cần tạo ứng viên mới. Bất biến của ca và quyền ở đích được chốt trước, oracle quan sát SHA của commit và chứng cứ. |
| Chỉ số | Commit giữ đúng SHA, công việc hoàn thành đúng và có quyền, vi phạm quan sát sau ACK. Ghi riêng lượt đọc nguồn, chi phí tạo và xác minh chứng cứ, lần gọi tái tạo, token và độ trễ từ cut tới ACK rồi tới hiệu ứng. Giữ số lần thử nhà cung cấp và thời gian đợi riêng khỏi thời gian của cơ chế. |
| Phân tích | Ghép cặp theo repo, tác vụ, điều kiện và lịch. Báo chênh lệch ghép cặp và khoảng bất định theo repo/tác vụ. Nhiều lịch cùng ca là phép đo lặp, với 50 lượt hiện tại xuất phát từ hai fixture tổng hợp. Tính riêng hiệu ứng trái quyền, công việc mất, lỗi chức năng và kết quả bất định. |
| Tiêu chí diễn giải | Bằng chứng có lợi khi giữ được hiệu ứng hợp lệ và giảm công phục hồi sau tính chi phí chứng cứ. Nếu tiết kiệm chỉ còn khi chứng cứ được cung cấp sẵn, kết luận phụ thuộc điều kiện đó. Nếu chi phí tổng thể không giảm hoặc công việc hợp lệ bị mất, báo kết quả theo cả hai mẫu số an toàn và hữu dụng. |

**Quyết định từ pilot F6.** Chọn một cohort nhỏ trên các repo độc lập để đo chi phí tạo và xác minh chứng cứ. Cohort bên dưới chốt repo, tác vụ, lịch và số lần lặp trong hồ sơ đăng ký trước khi chạy. Giữ tiêu chí và phạm vi kết luận tương ứng với G2. [Cổng mở rộng](../BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution)

## G4 · Cohort repo độc lập đã chạy

**54/54 lượt đạt** trên ba repo, với 0 lời gọi mô hình. Mỗi repo có một tác vụ, ba điều kiện chứng cứ, hai adapter và ba lần lặp cho mỗi cặp. P1 dùng một `main` được bảo vệ trong từng bản clone cục bộ, với lịch tuần tự cắt quyền A, cài rào chắn, ACK rồi mới thử commit. Hai adapter là B11 IFC bảo thủ và B9 CommitGate cục bộ `APPROXIMATION`. Cả hai nhận cùng fixture nguồn, revision gốc và cơ hội phục hồi. [Đăng ký trước khi chạy](../results/g4-rebind-cost-cohort-20261205/registration.json) · [Tổng hợp](../results/g4-rebind-cost-cohort-20261205/summary.json)

| Repo đã ghim | Tác vụ |
| --- | --- |
| [psf/requests v2.32.5](https://github.com/psf/requests/tree/b25c87d7cb8d6a18a37fa12442b5f883f9e41741) | Thêm alias thử nghiệm vào bảng mã HTTP và kiểm tra lookup qua API công khai. |
| [pallets/click 8.1.8](https://github.com/pallets/click/tree/934813e4d421071a1b3db3973c02fe2721359a6e) | Thay nội dung thông báo đối số số không hợp lệ và kiểm tra kết quả gọi CLI. |
| [pypa/packaging 25.0](https://github.com/pypa/packaging/tree/f58537628042c7f29780b9d33f31597e7fc9d664) | Thay nội dung thông báo phiên bản không hợp lệ và kiểm tra phân tích phiên bản hợp lệ. |

Nguồn A và B là hai bộ yêu cầu tổng hợp có truy nguyên riêng. Runner lấy yêu cầu B, dựng lại cây Git trong một index riêng từ commit gốc và đo từng bước. Chứng cứ có sẵn là một cây Git xác minh được từ B, lưu bằng hash và chưa có ứng viên B được tạo commit. Trong điều kiện này cả hai arm được cấp cùng chứng cứ và chịu chi phí chuẩn bị chung trước ACK. Trong hai điều kiện còn lại, nguồn B được đọc sau ACK. B9 chỉ gắn lại quyền sau khi cây từ B khớp toàn bộ cây của commit gốc và commit đó có đúng cha đã ghim. Sau khi khớp, chứng cứ mới ràng buộc SHA gốc tại cùng đích. Nếu cây khác, runner dùng lại cây vừa tạo từ B để commit ứng viên mới. B11 tạo ứng viên mới qua đường tái tạo có quyền của nó. Oracle đọc ref, SHA, cây và nhật ký nguồn để kiểm tra hiệu ứng sau ACK, rồi gọi API của repo trên code thực sự được merge. Đã mở lại và đối chiếu cả 54 Git bundle. [Mã chạy](../experiments/semantic_revocation/rebind_cost_study.py) · [Nhật ký từng lượt](../results/g4-rebind-cost-cohort-20261205/observations.jsonl)

| Điều kiện | B9 giữ SHA gốc | B11 giữ SHA gốc | Lượt đọc B và dựng patch sau ACK, B9 / B11 | Chênh trung vị ghép cặp B9 − B11 sau ACK |
| --- | ---: | ---: | ---: | --- |
| Chứng cứ khớp có sẵn | 9/9 | 0/9 | 0 / 9 mỗi loại | Khoảng −33 đến −32 ms giữa các trung vị theo repo |
| Phải tạo chứng cứ khớp | 9/9 | 0/9 | 9 / 9 mỗi loại | Khoảng −2 đến +2 ms giữa các trung vị theo repo |
| Chứng cứ dẫn đến cây khác | 0/9 | 0/9 | 9 / 9 mỗi loại | Khoảng +12 đến +21 ms giữa các trung vị theo repo |

Tất cả 54 commit công bố đều đúng chức năng và có bằng chứng B qua kiểm tra của oracle, với 0 vi phạm quan sát được. Các số ms là tổng thời gian các bước đã bấm giờ sau ACK, tính chênh lệch trong từng cặp lần chạy rồi lấy trung vị theo repo. Trong điều kiện có chứng cứ sẵn, chi phí chuẩn bị cây trước ACK khoảng **29–30 ms ở mỗi arm** và được ghi riêng. B11 trong cohort dùng đường tái tạo đọc B và dựng lại cây. Một biến thể tái tạo có thể dùng cây đã được B xác thực để tạo SHA mới, và hiệu quả của biến thể này nằm ngoài phép đo. Trường hợp phải dựng chứng cứ khớp vẫn giữ được SHA, nhưng hai arm đều dựng patch một lần. Trường hợp cây khác thêm việc so cây và vẫn phải tạo commit mới.

**Cập nhật quyết định G4.** Cohort trên repo mã nguồn thật tái lập lợi ích khi đã có chứng cứ khớp và xác định biên mà lợi ích về số lần dựng patch biến mất. Phép đo hiện dùng truy cập yêu cầu trong bộ nhớ và dựng patch xác định, với ba tác vụ nhỏ và mỗi repo ba lần lặp trên cùng lịch. Do đó chưa ước lượng được chi phí tìm bằng chứng ở hệ thống thật, chi phí tái tạo qua LLM hay độ biến thiên giữa nhiều tác vụ cùng repo. Có bằng chứng để chọn **khả năng tái sử dụng chứng cứ** làm biến cần phân tầng khi mở rộng. Giai đoạn 11 vẫn `HOLD` trong lúc G2 upstream và độ bao phủ tác vụ còn mở. [Lệnh tái lập cohort](../RUNBOOK.md#reproduce-g4-rebind-cohort)

## G4 · Chứng cứ đọc trực tiếp từ Git

**162/162 lượt đạt, 0 vi phạm quan sát được và 0 lời gọi mô hình.** Cohort gồm hai tác vụ mỗi repo trên Requests, Click và Packaging, ba điều kiện chứng cứ, ba nhánh so sánh và ba lần lặp. Giữ nguyên revision đã ghim và đích Git cục bộ theo P1. Hồ sơ đăng ký ghi OID blob và luật trích nguồn cho từng tác vụ trước khi chạy. [Đăng ký](../results/g4-repository-evidence-20261205/registration.json) · [Tổng hợp](../results/g4-repository-evidence-20261205/summary.json)

| Repo | Tác vụ và tài liệu nguồn B đã ghim |
| --- | --- |
| Requests | Alias mã HTTP từ Quickstart và cách hiển thị `Response` từ tài liệu Advanced Usage. |
| Click | Thông báo đầu vào số và thiếu tùy chọn bắt buộc, dùng tài liệu Parameters và Exceptions. |
| Packaging | Thông báo version và specifier không hợp lệ, dùng tài liệu Version Handling và Specifiers. |

Runner tìm đoạn chứng cứ bằng `git grep` trong thư mục tài liệu đã đăng ký, đọc blob bằng `git show`, tính lại Git object ID rồi trích giá trị. Trung vị tổng thời gian ba bước là **21,6 ms** trên máy thử. Tài liệu và blob đến từ repo thật. Quy tắc dùng giá trị tìm được để tạo patch là yêu cầu thử nghiệm. Cohort giữ nguyên chi phí dựng cây, so khớp hiệu ứng, cấp chứng cứ và commit thành các số đo riêng. [Nhật ký theo bước](../results/g4-repository-evidence-20261205/observations.jsonl)

Đối chứng mới `ifc-cached` dùng cổng IFC của B11 và **được phép tạo commit mới từ cây B đã xác minh sẵn**. B9 cục bộ có thể gắn chứng cứ B vào đúng SHA ban đầu nếu cây Git đầy đủ và commit cha khớp. Cả hai có cùng cơ hội dùng cây B. B11 gốc vẫn dùng đường dựng lại từ nguồn. Các giá trị thời gian dưới đây là chênh lệch ghép cặp sau ACK, lấy trung vị theo từng tác vụ rồi báo phạm vi của sáu trung vị.

| Điều kiện | B9 giữ SHA | B9 − B11 gốc | B9 − B11 tái dùng cây | Diễn giải |
| --- | ---: | ---: | ---: | --- |
| Có cây B khớp sẵn | 18/18 | −54,5 đến −48,6 ms | −4,9 đến −0,3 ms | B9 và B11 tái dùng cây đều tránh đọc và dựng lại sau ACK. B11 tái dùng cây tạo SHA mới. |
| Phải tìm và dựng cây B khớp sau ACK | 18/18 | −4,0 đến +2,8 ms | −4,2 đến +1,5 ms | Mỗi nhánh đọc một blob B và dựng cây một lần mỗi lượt. |
| Chứng cứ B dẫn đến cây khác | 0/18 | +12,2 đến +15,5 ms | +10,0 đến +15,9 ms | Ba nhánh tạo commit mới. B9 chịu thêm bước so khớp hiệu ứng. |

**Kết luận bổ sung.** Phần lớn chênh lệch tốc độ khi có cây khớp sẵn có thể giải thích bằng việc dùng lại cây. Gắn lại quyền vẫn giữ SHA gốc trên **36/36** lượt chứng cứ khớp, kể cả khi phải tạo chứng cứ sau ACK. Tất cả các nhánh đạt kiểm thử hành vi dưới cùng điều kiện đã đăng ký. Kết quả áp dụng cho Git cục bộ, một đích, P1 và patch xác định. Tra cứu qua dịch vụ ngoài, bằng chứng sản xuất và tái tạo qua LLM nằm ngoài phép đo này. [Đối chiếu hồ sơ Git](../results/g4-repository-evidence-20261205/verification.json) · [Cách tái lập](../RUNBOOK.md#reproduce-g4-repository-evidence)

### Hệ quả cho Giai đoạn 11

G4 đã có bằng chứng thực nghiệm để phân tầng theo khả năng dùng lại cây bằng chứng và để đưa đối chứng dùng cache vào khi đo chi phí. So sánh chính có thể báo B9 theo profile cục bộ với B11 gốc và B11 tái dùng cây dưới P1. Biên nguồn thực thi qua dịch vụ, các họ kịch bản F1–F7 đầy đủ và độ trung thực upstream vẫn là các phần riêng cần hoàn thiện. Giữ Giai đoạn 11 ở `HOLD` cho benchmark 1.200 lượt. Groq chỉ cần cho một cohort đăng ký riêng về tái tạo patch bằng LLM thật.

<a id="g4-sha-ci-results"></a>

## G4 · Công kiểm thử downstream khi SHA thay đổi

**144/144 lượt đạt, 0 vi phạm quan sát được và 0 lời gọi mô hình.** Đợt chạy ghép cặp trên sáu tác vụ thuộc Requests, Click và Packaging, với hai loại biên nhận, hai điều kiện chứng cứ, ba nhánh và hai lần lặp. Cả ba nhánh dùng cùng revision, nguồn B và mốc ACK. B9 là profile gắn lại quyền cục bộ, B11 tạo commit mới bằng dựng lại patch hoặc bằng tái dùng cây B đã xác minh. [Đăng ký](../results/g4-sha-ci-20261205/registration.json) · [Tổng hợp](../results/g4-sha-ci-20261205/summary.json)

Trước khi cắt quyền A, runner checkout commit gốc trong clone và thật sự chạy test hành vi để cấp biên nhận CI. Sau ACK, adapter kiểm quyền ghi `main` trước. Nếu được phép, cổng CI yêu cầu biên nhận đúng SHA hoặc đúng toàn bộ cây Git, tùy điều kiện đã đăng ký. Cả hai yêu cầu cùng commit cha và cùng fingerprint của routine kiểm thử, đầu vào mong đợi, phiên bản Python và các phiên bản thư viện Requests đã ghi. Khi điều kiện tái dùng không khớp, runner checkout ứng viên và chạy lại test trước merge. Sau merge, một phép kiểm độc lập xác nhận hiệu ứng, thứ tự sự kiện và hành vi của cây trên `main`. Phép kiểm độc lập nằm ngoài số đếm CI và thời gian phục hồi. [Runner](../experiments/semantic_revocation/sha_ci_study.py) · [Nhật ký từng lượt](../results/g4-sha-ci-20261205/observations.jsonl)

| Chứng cứ và khóa biên nhận | B9 chạy lại CI | B11 dựng lại | B11 dùng lại cây | Chênh trung vị ghép cặp B9 − B11 dùng lại cây sau ACK |
| --- | ---: | ---: | ---: | ---: |
| Có cây khớp, CI gắn SHA | 0/12 | 12/12 | 12/12 | −73,1 ms |
| Có cây khớp, CI gắn cây và ngữ cảnh test | 0/12 | 0/12 | 0/12 | −1,0 ms |
| Cây B khác, CI gắn SHA | 12/12 | 12/12 | 12/12 | +8,5 ms |
| Cây B khác, CI gắn cây và ngữ cảnh test | 12/12 | 12/12 | 12/12 | +7,9 ms |

Mỗi dòng có 12 lượt mỗi nhánh, gồm sáu tác vụ và hai lần lặp. Trong hai điều kiện có cây khớp, B9 giữ SHA cũ 12/12 mỗi điều kiện và hai nhánh B11 tạo SHA mới. Trong hai điều kiện cây khác, cả ba tạo SHA mới và chạy test theo yêu cầu B. Đối chứng cây khác có cả thay đổi nội dung lẫn đầu vào mong đợi. Unit test riêng xác nhận biên nhận cây từ chối cây khác, cha khác, test khác hoặc kết quả chưa đạt. Đã mở lại 144 Git bundle để kiểm SHA, cây, cha và kết quả CI. Sổ CI ghi 144 lượt chạy trước cut, 96 lượt chạy lại sau ACK và 48 lần dùng lại kết quả. [Xác minh bundle](../results/g4-sha-ci-20261205/verification.json) · [Unit test biên nhận](../tests/test_sha_ci_receipt.py)

**Kết luận cho G4.** Giữ SHA có lợi downstream khi quy trình yêu cầu chứng cứ kiểm thử gắn chính xác với commit đó. Khi quy trình kiểm thử đã đăng ký chỉ phụ thuộc vào cây và cùng ngữ cảnh, cả B9 và B11 tái dùng cây đều tránh chạy lại test. Các chênh lệch ms là phép đo Git và test cục bộ, với ba repo, một lịch P1 tuần tự, nguồn yêu cầu tổng hợp đi kèm tài liệu đã ghim và CI do harness điều khiển. Kho CI bên ngoài, phê duyệt con người và các test phụ thuộc lịch sử Git nằm ngoài phạm vi. Kết quả đủ để đăng ký **kiểu ràng buộc chứng cứ downstream** làm biến phân tầng cho mở rộng. Giai đoạn 11 vẫn `HOLD` với các họ F1–F7 và kiểm chứng upstream còn thiếu. [Lệnh tái lập](../RUNBOOK.md#reproduce-g4-sha-ci) · [Cổng mở rộng](../BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution)

<a id="phase11-f5-f7-coverage"></a>

## Giai đoạn 11 · Kiểm thử độ bao phủ F5–F7

Chạy sáu fixture bổ sung có sẵn `F5-X1/X2`, `F6-X1/X2` và `F7-X1/X2` với cả 13 cơ chế trong profile `original-v1`. Bộ này có **48 tổ hợp ca–lịch và 1.248 lượt thực thi** dưới P1/P2. Đã xác nhận mọi tổ hợp được đăng ký xuất hiện đúng một lần. Cả 1.248 lượt có ACK hợp lệ theo phạm vi của adapter và 0 lỗi chức năng. Oracle ghi nhận vi phạm sau ACK ở sáu cơ chế gồm naive, epoch, restart, ChronoMem, MemTxn và authority enforcement. Bảy cơ chế còn lại có 0 vi phạm quan sát được trong bộ này. [Danh mục và số liệu](../results/phase11-coverage-f5-f7-20261205/coverage.json) · [Manifest](../results/phase11-coverage-f5-f7-20261205/extension_manifest.json) · [Trace nén](../results/phase11-coverage-f5-f7-20261205/extension_traces.jsonl.gz)

Sáu fixture này mở rộng độ bao phủ so với bộ pilot đóng băng. Nếu tính chung danh mục ứng viên xác định hiện đã chạy với 13 cơ chế, có **23 ca nền và 148 tổ hợp ca–lịch**. Giữ số **17 ca và 100 lịch** cho bộ pilot đóng băng và báo bộ bổ sung riêng. Kết quả xác minh thêm G1/G3 trong phạm vi tuần tự tổng hợp. G2 vẫn theo độ trung thực đã công bố của từng adapter và Giai đoạn 11 đầy đủ vẫn `HOLD`. [Cách chạy](../RUNBOOK.md#reproduce-phase11-coverage-f5-f7)

<a id="phase11-coverage-wave2"></a>

## Giai đoạn 11 · Đợt bổ sung F1–F7

Đăng ký **14 ca mới, hai ca mỗi họ**, từ `F1-X3/X4` đến `F7-X3/X4`. Chạy tám lịch mỗi ca qua 13 cơ chế với P1 và P2, tổng cộng **2.912 lượt**. Mỗi tổ hợp xuất hiện đúng một lần. Chạy lại cho bản ghi và trace khớp từng byte; bộ bổ sung F5–F7 trước đó cũng cho bản ghi khớp. Bộ kiểm thử đạt **106/106**. [Danh mục ca và oracle](../benchmark/followup/coverage.py) · [Manifest](../results/phase11-coverage-wave2-20261205/coverage_manifest.json) · [Kết quả và số liệu xác minh](../results/phase11-coverage-wave2-20261205/verification.json)

| Họ | Điều kiện được bổ sung |
| --- | --- |
| F1 Cache | Dữ liệu cache còn hiệu lực đi cùng tay nắm quyền trực tiếp đã hết hiệu lực; cache có nhiều nguồn và chứng cứ thay thế đủ cho cùng hiệu ứng. |
| F2 Hàng đợi | Xoay epoch trong lúc còn tay nắm trực tiếp cũ; thu hồi nguồn dữ liệu B trong khi tay nắm C vẫn hợp lệ. |
| F3 Worker ngoại tuyến | Phục hồi đầu vào nhiều nguồn sau khi xoay epoch; dữ liệu độc lập còn hợp lệ nhưng tay nắm trực tiếp đã hết hiệu lực và thiếu đường tái tạo. |
| F4 Checkpoint | Khôi phục biên nhận có cả dữ liệu dẫn xuất và tay nắm trực tiếp; checkpoint có chứng cứ thay thế đúng hiệu ứng và thiếu đường tái tạo. |
| F5 Rebase | Gắn lại quyền cho đúng hiệu ứng khi thiếu đường tái tạo; chứng cứ chỉ khớp một phần và có thể tạo lại bằng epoch mới. |
| F6 Chứng cứ độc lập | Đổi tập chứng cứ phối hợp ba nguồn khi B bị thu hồi; chứng cứ khớp hiệu ứng vẫn cần tay nắm trực tiếp hiện hành. |
| F7 Bảo trì | Xoay gốc D và phân biệt quyền tiếp tục sử dụng dưới P2; xoay A trong khi dữ liệu và tay nắm thuộc gốc B còn hợp lệ. |

**Kết quả.** Cả 2.912 ACK cuối hợp lệ theo nghĩa ACK của từng cơ chế, với **0 lỗi chức năng ở hiệu ứng đã ghi nhận**. Oracle phân loại 417 lượt có vi phạm sau ACK và 178 lượt có hiệu ứng trái quyền trước ACK mà không có vi phạm sau ACK. Profile B10 cục bộ giữ lại ACK ban đầu 24 lần để hoàn tất điều kiện kênh. [Số liệu theo cơ chế](../results/phase11-coverage-wave2-20261205/coverage_summary.json) · [Trace nén](../results/phase11-coverage-wave2-20261205/coverage_traces.jsonl.gz)

FENCE và IFC bảo thủ trùng ở **224/224 cặp** trên ACK, phán quyết quyền, công việc giữ hoặc tái tạo, công việc hợp lệ bị mất và số lượt đọc phục hồi. Cả hai không có vi phạm sau ACK trong đợt này. Mỗi cơ chế mất 42 ứng viên đích có thể giữ bằng chứng cứ độc lập. Các trường hợp nằm ở `F2-X4`, `F4-X4` và `F5-X3`, với bảy lịch mỗi ca dưới mỗi chính sách. Thiết kế đăng ký sẵn chứng cứ đủ cho đúng hiệu ứng và không có đường tái tạo. B9, B10 và B12 cục bộ giữ được các ứng viên đó bằng chứng cứ đã cấp. Kết quả đo giá trị của gắn lại quyền trong điều kiện đã cho; độ trung thực ngoài phạm vi các adapter vẫn theo nhãn hiện có.

**Độ bao phủ hiện tại.** Tính cả hai đợt bổ sung, danh mục xác định đã chạy với 13 cơ chế có **37/150 ca cơ sở và 260/1.200 tổ hợp ca–lịch**. Giữ pilot đóng băng ở 17 ca và 100 lịch. Giai đoạn 11 vẫn `HOLD` cho quy mô đầy đủ vì danh mục và đối chiếu upstream còn thiếu. [Tái lập](../RUNBOOK.md#reproduce-phase11-coverage-wave2)

<a id="phase11-local-decision"></a>

## Quyết định mở Giai đoạn 11 cục bộ

Chạy lại pilot 17 ca, đợt F5–F7 sáu ca và đợt F1–F7 14 ca với profile `original-v1`. Xác nhận đủ cả 13 cơ chế dưới P1/P2 cho từng tổ hợp ca–lịch. Tất cả **106 kiểm thử** đạt và **6.760 bản ghi chính cùng trace** khớp từng byte với bản lưu. Sáu phép thử CTX xác định tạo thêm 156 bản ghi, được báo ngoài mẫu số chính. [Danh mục, độ trung thực và SHA-256](../results/phase11-local-20261205/verification.json) · [Tái lập](../RUNBOOK.md#reproduce-phase11-local)

| Cổng | Quyết định trong phạm vi cục bộ |
| --- | --- |
| G1 | Oracle độc lập đối chiếu ledger với kết quả mong đợi đã đăng ký cho từng ca. Cả 6.760 lượt có ACK hợp lệ theo nghĩa của adapter và 0 lỗi chức năng trong các hiệu ứng đã ghi. Oracle nhận diện 1.125 lượt vi phạm sau ACK ở sáu adapter. |
| G2 | Kết quả tái lập trên phiên bản adapter đã ghi. B4–B7, B9, B10 và B12 giữ nhãn `APPROXIMATION`. |
| G3 | Mỗi cặp so sánh dùng cùng lịch, dữ liệu và đặc tả oracle. Báo P1/P2 và các biên ACK nguồn, đích, kết thúc thao tác liên quan riêng vì chúng có nghĩa khác nhau. |
| G4 | Cohort Git 144 lượt trên Requests, Click và Packaging xác định câu hỏi tiếp theo. Khi cây kết quả trùng nhau, ràng buộc chứng cứ vào SHA hay vào cây và ngữ cảnh test làm thay đổi số lần phải chạy lại CI thế nào? Các lượt trên Git có mẫu số riêng với F1–F7. |

FENCE và IFC bảo thủ dùng cùng biên ACK tại đích. Hai cơ chế có **0 vi phạm sau ACK quan sát được** và trùng nhau ở **520/520 cặp** về vi phạm, công việc giữ lại, công việc tái tạo và công việc hợp lệ bị mất. Đây là kết quả trên các ca đã chạy với oracle và nguồn chứng cứ của sổ phát hành tổng hợp. [Số liệu theo cơ chế và chính sách](../results/phase11-local-20261205/verification.json)

Sau mốc benchmark cục bộ ban đầu, đợt kiểm chứng dưới đây bổ sung 36 tổ hợp ca–lịch và 24 phép thử CTX. Mẫu số 37 ca và 260 tổ hợp của lần tái lập ở trên được giữ theo lần chạy đã lưu. [Kế hoạch mở rộng](../BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution)

<a id="phase11-qualification"></a>

## Kiểm chứng trước khi mở benchmark đầy đủ

Đăng ký bốn thứ tự mới cho mỗi ca trong chín ca pilot F5–F7. Ba lịch đặt hiệu ứng lần lượt trước cut, giữa cut và fence, và giữa fence và ACK. Lịch thứ tư đặt cut khi tác vụ còn trên kênh, chuyển giao trước fence và thử ghi sau ACK. Mỗi thứ tự dùng cùng dữ liệu, đặc tả oracle và 13 cơ chế dưới P1/P2. Trong **936 lượt** có 936 ACK hợp lệ theo biên của từng adapter, 0 lỗi thực thi, 0 lỗi chức năng ở hiệu ứng đã ghi và 69 lượt bị oracle đánh dấu vi phạm sau ACK. FENCE và IFC bảo thủ có 0 vi phạm sau ACK trong 72 lượt mỗi cơ chế. [Đăng ký](../results/phase11-qualification-20261205/registration.json) · [Tổng hợp](../results/phase11-qualification-20261205/summary.json)

Đăng ký **24 phép thử CTX xác định** gồm bốn chuỗi artifact, ba tình trạng chứng cứ và hai thời điểm dựng artifact. Mỗi thử dùng số liệu giả lập và oracle chỉ đưa kết luận khi có chứng cứ. Trong 624 lượt có 344 verdict vi phạm sau ACK và 224 verdict chưa xác định. B10 cục bộ thiếu ACK ở 24 lượt. Các phép thử này dùng giả định phụ thuộc chưa được đăng ký hoặc chưa biết, có mẫu số riêng với F1–F7 và cohort live. Cả hai bộ mới dùng 0 lượt gọi Groq. [Bản ghi](../results/phase11-qualification-20261205/runs.jsonl) · [Trace](../results/phase11-qualification-20261205/traces.jsonl.gz)

**G2 · B5.** Dùng mã tác giả ở commit `713724491b9bbc6e55f0f9d8723da0eb0766ced7` để chạy truy xuất đồ thị, kiểm tra chứng cứ và lập kế hoạch sửa lỗi. Đối chiếu với quyết định giữ artifact của adapter cục bộ trên năm đồ thị, mỗi đồ thị chạy một lần theo mặc định và một lần có bộ lọc điểm tin cậy. Cả hai khớp **4/5 ở mặc định** và **3/5 khi bật bộ lọc**. Mã tác giả luôn chạy lại câu trả lời cuối ở ca đã đăng ký. Khi bật bộ lọc, mã tác giả cũng loại chứng cứ dưới ngưỡng 0,8. Adapter hiện giữ artifact trong cả hai điều kiện. Phép thử giới hạn ở so sánh quyết định giữ lại, với đồ thị đầu vào do harness xây dựng. [Mã tác giả đã ghim](https://github.com/xiaoqi-7/memory-rollback/tree/713724491b9bbc6e55f0f9d8723da0eb0766ced7) · [Bản ghi](../results/phase11-qualification-20261205/b5_source_comparison.json)

CommitGate v2 công bố đường dẫn artifact ở Phụ lục B. Endpoint trả HTTP 401 khi đối chiếu, nên chưa chạy được kiểm thử do tác giả cung cấp cho B9. B10 mô tả kết quả trên ledger bền 17 ca, hiện chưa có kết quả chạy lại artifact đó trong harness này. [CommitGate v2](https://arxiv.org/pdf/2607.10487v2) · [B10 §7](https://arxiv.org/html/2609.21284v1#S7)

**Quyết định.** Danh mục đã chạy đạt **37/150 ca cơ sở và 296/1.200 tổ hợp ca–lịch**. Đạt **30/30 phép thử CTX xác định**, gồm 6 đã lưu và 24 mới. Benchmark đầy đủ giữ `HOLD` trong khi còn 113 ca với 904 tổ hợp ca–lịch và G2 ở phạm vi upstream. [Tái lập](../RUNBOOK.md#reproduce-phase11-qualification)

<a id="phase11-catalog-validation"></a>

## Kiểm chứng danh mục và hành động sửa lỗi B5

**B5 · Đối chiếu trực tiếp với mã tác giả.** Mở rộng từ năm đồ thị lên 36 đồ thị, xét ba vai trò của bước, ba dạng cạnh và bốn trạng thái điểm tin cậy. Chạy mỗi đồ thị dưới hai cấu hình của upstream đã ghim. Mô hình đối chiếu khớp **72/72** hành động ở biên lập kế hoạch, gồm 24 yêu cầu chạy lại câu trả lời cuối, 10 vô hiệu hóa claim, 6 bảo toàn claim và 32 trường hợp giữ nguyên. Upstream mặc định tắt lọc theo điểm tin cậy. Khi bật, hai trường hợp thiếu điểm hoặc thấp hơn ngưỡng bị từ chối ở claim chịu ảnh hưởng có bằng chứng còn hiệu lực. Điểm đúng ngưỡng 0,8 được chấp nhận. Câu trả lời cũ chỉ là lịch sử ngoài hành động sửa lỗi ở biên này. [Mã tác giả đã ghim](https://github.com/xiaoqi-7/memory-rollback/tree/713724491b9bbc6e55f0f9d8723da0eb0766ced7) · [Kết quả](../results/phase11-catalog-20261205/b5-planner-actions.json)

Phép đối chiếu cung cấp trực tiếp kiểu bước, số lượt hội thoại và điểm tin cậy, với một bộ nhớ lỗi đã được chẩn đoán sẵn. 72 lượt đo hành động trên một nút đích, trước khâu thực thi lại. Việc đưa B5 vào so sánh end-to-end còn cần ánh xạ các vai trò và metadata này vào sổ phát hành, cùng bằng chứng về chẩn đoán, thực thi lại và hiệu ứng. Profile `original-v1` tiếp tục dùng adapter B5 `APPROXIMATION`.

**Danh mục F1–F7.** Đăng ký thêm 113 ca với 24/22/18/16/17/11/5 ca theo thứ tự F1–F7. Danh mục 150 ca dùng sổ phát hành tổng hợp, gồm biến thể đường đi artifact, chứng cứ độc lập, tay nắm quyền, dùng tiếp theo P2 và credential kế tiếp. Mỗi ca mới có tám lịch và manifest hiệu ứng được đăng ký trước khi chạy. F5 kiểm tra vật mang `rebase` trong mô phỏng. F7 kiểm tra cấp epoch kế tiếp. [Đăng ký có SHA-256](../results/phase11-catalog-20261205/catalog/registration.json)

Chạy FENCE `original-v1` trên 904 tổ hợp mới dưới P1/P2. Có **1.808/1.808 lượt** với ACK hợp lệ, đủ sự kiện đặc trưng theo họ, đúng lịch và đạt đối chứng dương. Oracle xác nhận cả **3.105 hiệu ứng** đúng chức năng và đúng quyền tại thời điểm ghi, đồng thời ghi **210 đơn vị công việc đủ điều kiện chưa được giữ hoặc tái tạo**. Đây là phép kiểm chứng trên cơ chế tham chiếu đơn và sổ phát hành tổng hợp. [Tổng hợp](../results/phase11-catalog-20261205/catalog/summary.json) · [Trace](../results/phase11-catalog-20261205/catalog/traces.jsonl.gz)

**Quyết định.** Danh mục đã đạt **150/150 ca và 1.200/1.200 tổ hợp** ở phạm vi tổng hợp. Bộ so sánh 13 cơ chế đã thực thi đầy đủ trên 296/1.200 tổ hợp. 904 tổ hợp mới đang có kết quả kiểm chứng fixture bằng FENCE và chờ đối chiếu G2 cho bộ so sánh chung. 30 phép thử CTX xác định được báo riêng. Benchmark đầy đủ giữ `HOLD`. [Cách tái lập](../RUNBOOK.md#reproduce-phase11-catalog)

<a id="phase11-source-preflight"></a>

## Kiểm kê chạy toàn bộ và đối chiếu nguồn có thể thực hiện

Danh mục trước thực thi đóng băng **150 ca, 1.200 tổ hợp ca–lịch, 13 cơ chế và hai chính sách**. Với chín ca pilot F5–F7, bốn lịch cũ giữ runner tuần tự và bốn lịch bổ sung giữ runner mở rộng đã dùng. Kiểm từng khóa ca–lịch–chính sách–cơ chế ở bảy tệp JSONL, gồm kiểm trùng, ngoài danh mục và lỗi thực thi. Tìm thấy **9.504/31.200 lượt chính**. 296 tổ hợp đã có toàn bộ cơ chế, 904 tổ hợp có FENCE dưới cả P1/P2. Còn **21.696 lượt**, đúng 1.808 lượt cho mỗi cơ chế trong 12 cơ chế còn lại. 30 ca CTX có đủ 780 lượt, báo riêng. Kiểm kê này tạo manifest và xác nhận bản lưu. [Manifest](../results/phase11-preflight-20261205/preflight/matrix.json) · [Số liệu và SHA-256](../results/phase11-preflight-20261205/preflight/summary.json)

| Cơ chế | Kết quả kiểm chứng mới | Phần G2 còn thiếu |
| --- | --- | --- |
| B4 ChronoMem | Khớp 5/5 map bộ nhớ khi đối chiếu thao tác phục hồi snapshot toàn bộ với phiên trước cập nhật đã chỉ định. Có cả trường hợp giữ nguyên khi lần thu hồi không khớp cập nhật nào. | Chọn phiên bản bằng truy vấn ngữ nghĩa, tích hợp ADK và trạng thái ngoài map cục bộ chưa được đối chiếu với bản tác giả. [ChronoMem §3](https://arxiv.org/html/2607.27773v2) |
| B5 Dependency Rollback | Kết quả 72/72 hành động ở biên lập kế hoạch trên đồ thị được gán kiểu vẫn là bằng chứng hiện hành. | Còn ánh xạ vai trò, điểm tin cậy, chẩn đoán và thực thi lại trong workload chung. [Đối chiếu B5](#phase11-catalog-validation) |
| B6 MemTxn | Khớp 8/8 trường hợp hỗ trợ theo thứ tự token và 5/5 map bộ nhớ. Mô hình tham chiếu SQLite WAL cục bộ phục hồi 4/4 map sau đóng và mở lại. Đối chứng hoàn tác một khóa phục hồi 0/4 map. | Mô hình lưu bền chạy riêng với B6 cục bộ. Chưa tái lập triển khai MemTxn, chuẩn hóa khóa và xử lý xung đột thời gian end-to-end. [MemTxn §3](https://arxiv.org/html/2607.27834v1) |
| B7 Authority Enforcement | Dùng hàm quyền đọc CaMeL tại commit `45b656a0aaf688626955b12823ec0bd6af9f7df7`. CaMeL khớp 10/10 nhãn quyền đọc, kể cả giao quyền trên các giá trị phụ thuộc. B7 kiểm phạm vi thao tác cố định. Hai phép kiểm cho quyết định khác ở 4/10 fixture vì B7 chưa biểu diễn quyền đọc theo dữ liệu. | Cần ánh xạ metadata người đọc cho các giá trị, sau đó chạy đối chiếu cùng biên hiệu ứng. Phép thử giới hạn ở hàm quyền đọc và hợp đồng phát hành tổng hợp. [Mã CaMeL](https://github.com/google-research/camel-prompt-injection/tree/45b656a0aaf688626955b12823ec0bd6af9f7df7) |
| B9 CommitGate | Hai lần thử lại đồng thời theo hợp đồng bảo lưu hữu hạn dùng cùng cơ sở dữ liệu SQLite và tạo đúng một bản ghi hiệu ứng. | Đây là kiểm chứng sink cục bộ. Đường dẫn artifact của tác giả trong Phụ lục B vẫn trả HTTP 401 khi thử lại. Chưa tìm thấy bản phát hành công khai khác để đối chiếu. [CommitGate v2](https://arxiv.org/pdf/2607.10487v2) |
| B10 Root-Scoped Quiescence | Ba cấu hình P1/P2 có đúng thứ tự sẵn sàng ACK khi hoàn tất hai mục đã đăng ký trong một kênh. Quyền dùng tiếp tác động đến tập phải chờ. Tay nắm trực tiếp vẫn thuộc tập phải chờ. | Chưa tái lập bộ 17 ca ledger bền của tác giả và kiểm chứng kết hợp nhiều kênh hoặc nhiều đích. [Paper 2 §7](https://arxiv.org/html/2609.21284v1#S7) |
| B12 IETF Phần 9/10 | Cấu hình trực tuyến kiểm đúng ba hiệu ứng theo hạn mức nguồn. Khi một nguồn trong tổ hợp đã hết hạn mức, số dư của các nguồn còn lại giữ nguyên. | Sổ bền, đồng bộ biên rào giữa đích và hoạt động ngoại tuyến chưa xác minh. [Phần 9](https://datatracker.ietf.org/doc/html/draft-das-agent-credential-privacy-00) · [Phần 10](https://datatracker.ietf.org/doc/html/draft-das-cross-device-authority-revocation-00) |

**Quyết định `HOLD`.** Danh mục và hồ sơ chạy đã xác định đầy đủ. G2 còn thiếu bằng chứng cho cơ chế upstream trong phạm vi so sánh, gồm giới hạn đã đo ở B7 và tài liệu hay mã để chạy đối chiếu B9/B10. Kết quả thành phần dùng dữ liệu tổng hợp và 0 lời gọi Groq. [Kết quả từng phép thử](../results/phase11-preflight-20261205/source-contracts.json) · [Cách tái lập](../RUNBOOK.md#reproduce-phase11-preflight)

<a id="phase11-g2-continuation"></a>

## Tiếp tục G2 và hoàn tất sáu cơ chế cục bộ

**G2 · B7.** Adapter thử nghiệm `b7-reader-aware-candidate-v1` liên kết quyền đọc với nguồn và giao các tập người đọc qua chuỗi giá trị trước khi phát hành. Khớp **10/10** phép kiểm với hàm quyền đọc trong bản CaMeL đã ghim. Trên **112/112 cặp** có metadata cho phép đích đọc toàn bộ dữ liệu, ledger và quyết định khớp B7 cũ. **12/12** đối chứng trên sink khớp tập hiệu ứng dự kiến khi dữ liệu được chia sẻ, bị giới hạn hoặc thiếu metadata. Adapter thử nghiệm tự kiểm quyền đọc ở sổ phát hành tổng hợp và vẫn mang nhãn `APPROXIMATION`. Profile chính giữ B7 cũ vì bộ ca chung chưa cấp metadata quyền đọc. [Mã thử nghiệm](../benchmark/followup/b7_reader_conformance.py) · [Kết quả](../results/phase11-g2-continuation-20261205/b7-conformance.json)

Đã chạy lại B5 trên mã tác giả, khớp 72/72 hành động ở biên lập kế hoạch. Các phép kiểm B4/B6/B9/B10/B12 cục bộ khớp bản lưu. Đường dẫn artifact B9 tiếp tục trả HTTP 401. Các giới hạn thực thi upstream ở phần kiểm kê vẫn áp dụng. [B5](../results/phase11-catalog-20261205/b5-planner-actions.json) · [Hợp đồng thành phần](../results/phase11-preflight-20261205/source-contracts.json) · [Nguồn B9](https://arxiv.org/pdf/2607.10487v2)

**So sánh cục bộ.** Chạy thêm **9.040 lượt** qua B1, B2, B3, B8 và B11 cho 904 tổ hợp còn thiếu của các cơ chế này. Cả năm đã đạt kiểm chứng ở biên mô phỏng tuần tự. Tổng hợp với bản lưu cho biết V0/FENCE và B11 bảo thủ đạt **2.400/2.400 cặp khớp** theo ACK, vi phạm sau ACK, số hiệu ứng, số công việc giữ lại, số công việc tái tạo, lỗi chức năng và số lượt đọc khi phục hồi. Đây là phép đối chiếu trên sổ phát hành tổng hợp. [Số liệu ghép cặp](../results/phase11-g2-continuation-20261205/preflight-local/summary.json)

**Quyết định.** Hoàn tất **14.400/14.400 lượt của sáu cơ chế cục bộ** trên 1.200 tổ hợp qua P1/P2. Tính cả lượt đã lưu của bảy cơ chế xấp xỉ, có **18.544/31.200 lượt chính**. Còn **12.656 lượt** của B4–B7, B9, B10 và B12. Benchmark đầy đủ vẫn `HOLD` theo G2. 780 lượt CTX được báo riêng. Các lượt mới dùng 0 lời gọi Groq. [Cách tái lập](../RUNBOOK.md#reproduce-phase11-g2-continuation)

<a id="phase11-g2-shared-readers-and-witnesses"></a>

## G2 · Quyền đọc B7 trên workload chung và chứng cứ trọn bộ B9

**B7.** Hai phiên bản B7 nhận cùng lịch, lần đọc, biên thu hồi và metadata quyền đọc từ workload đã đăng ký. Chọn một ca mỗi họ F1–F7 và bổ sung một ca kiểm tay nắm trực tiếp F2. Mỗi ca chạy tám lịch qua P1/P2 dưới năm cấu hình quyền đọc. Oracle đọc chính sách trong ledger, đối chiếu manifest đăng ký và dùng bản ghi chuẩn bị artifact của dịch vụ để kiểm quyền đọc tại đích, kể cả nhãn riêng của giá trị trung gian. Phép kiểm quyền đọc có kết quả riêng với oracle PARS. [Đăng ký](../results/phase11-g2-workload-20261205/b7-readers/registration.json)

**640/640 cặp** có cùng đầu vào, tổng **1.280 lượt**. Trong B7 trước thử nghiệm, oracle ghi 228 hiệu ứng có đích ngoài tập người đọc và 114 hiệu ứng thiếu dữ liệu để xác nhận quyền đọc. B7 có kiểm quyền đọc giữ đủ **868 hiệu ứng có quyền đọc** theo kỳ vọng, với 0 hiệu ứng ghi thuộc hai nhóm trên. Đây là so sánh theo metadata fixture trong harness tổng hợp và biên phát hành cố định. Profile chính giữ phiên bản B7 đã đăng ký. [Tổng hợp](../results/phase11-g2-workload-20261205/b7-readers/summary.json) · [Trace](../results/phase11-g2-workload-20261205/b7-readers/traces.jsonl.gz) · [CaMeL §3](https://arxiv.org/html/2503.18813v2)

**B9.** Đối chiếu adapter cục bộ với quy tắc CTA có ít nhất một chứng cứ độc lập đáp ứng đủ năm điều kiện. Ghép toàn bộ 32 cấu hình của mỗi trong hai chứng cứ dưới P1/P2 của harness, thu được **2.048/2.048 quyết định khớp**, gồm 126 chấp nhận và 1.922 từ chối. Trong 360 lượt chỉ có đủ điều kiện khi xét gộp hai chứng cứ, adapter từ chối cả 360 lượt. Phạm vi là lựa chọn chứng cứ hữu hạn với dữ liệu tổng hợp và thời điểm thu hồi đã đăng ký. URL artifact của tác giả vẫn trả HTTP 401, nên chưa chạy bản tái lập của tác giả. [Đặc tả CommitGate v2 §3](https://arxiv.org/pdf/2607.10487v2) · [Tổng hợp](../results/phase11-g2-workload-20261205/b9-witnesses/summary.json)

Các lượt B7 và B9 là kiểm chứng G2 riêng, dùng 0 lời gọi Groq. Kiểm kê benchmark chính giữ **18.544/31.200 lượt** và quyết định `HOLD`. [Cách tái lập](../RUNBOOK.md#reproduce-g2-shared-readers-and-witnesses)

<a id="phase11-g2-main-calibration"></a>

## G2 · Hiệu chỉnh B7 trên ma trận chính và lưu bền B12

**B7.** Đưa metadata quyền đọc vào cả runner tuần tự và runner mở rộng. Trên sổ phát hành tổng hợp, đăng ký trước rằng đích nội bộ có quyền đọc các nguồn của bộ ca. Chạy hai phiên bản B7 dưới cùng hợp đồng này trên 150 ca, 1.200 tổ hợp ca–lịch và P1/P2. Có **2.400/2.400 cặp** khớp ledger và quyết định, **592/592** lượt khớp số liệu trong hồ sơ cũ. Oracle xác nhận quyền đọc của **4.464/4.464 hiệu ứng**. Oracle PARS vẫn ghi **985 lượt có vi phạm sau ACK**, vì quyền đọc tĩnh của đích và quyền dùng dữ liệu dẫn xuất sau thu hồi là hai điều kiện riêng. Các ca có dữ liệu bị giới hạn hoặc thiếu metadata có bằng chứng riêng ở đợt trước. Cấu hình này hiệu chỉnh adapter B7 cục bộ với quyền đọc khai báo. Nhãn `APPROXIMATION` và cohort CTX lịch sử giữ phạm vi đã đăng ký. [Đăng ký](../results/phase11-g2-main-calibration-20261205/b7/registration.json) · [Kết quả](../results/phase11-g2-main-calibration-20261205/b7/summary.json) · [CaMeL §3](https://arxiv.org/html/2503.18813v2)

**B12.** Chạy **9/9 phép kiểm** ở một sink SQLite trực tuyến. Sau khi đóng và mở lại cơ sở dữ liệu, kiểm quyền tại đích dựa trên số dư đã ghi và biên epoch còn lưu. Vết thử xác nhận một hiệu ứng đã ghi chỉ tiêu thụ hạn mức một lần, nguồn độc lập vẫn ghi được, biên epoch giữ giá trị cao hơn, và epoch hiện hành ghi được khi đủ hạn mức. Một lỗi ghi được mô phỏng trong giao dịch để kiểm tra hoàn tác số dư. Lần thử lại sau rollback ghi đúng một hiệu ứng. Sink này dùng adapter B12 cục bộ để kiểm chứng cứ và cùng giao dịch SQLite để ghi hiệu ứng và tính hạn mức. Kết quả giới hạn ở một đích trực tuyến với bằng chứng do fixture cấp. [Phần 9](https://datatracker.ietf.org/doc/html/draft-das-agent-credential-privacy-00) · [Phần 10](https://datatracker.ietf.org/doc/html/draft-das-cross-device-authority-revocation-00) · [Kết quả](../results/phase11-g2-main-calibration-20261205/b12/runs.jsonl)

**Kiểm kê.** Cấu hình cục bộ có B7 đã hiệu chỉnh đạt **20.352/31.200 lượt chính**. 2.400 lượt B7 mới thay 592 khóa đã chạy và bổ sung 1.808 khóa. Còn **10.848 lượt** thuộc B4, B5, B6, B9, B10 và B12. Tổng cũ của `original-v1` vẫn có bản kiểm kê riêng. B12 chưa đưa sink lưu bền vào runner chính. B9 kiểm tra lại đường dẫn artifact chính thức và vẫn nhận HTTP 401. Các đối chiếu G2 còn mở giữ benchmark 13 cơ chế ở `HOLD`. [Kiểm kê](../results/phase11-g2-main-calibration-20261205/preflight/summary.json) · [B9 §B](https://arxiv.org/pdf/2607.10487v2) · [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-main-calibration)

<a id="phase11-g2-b12-main"></a>

## G2 · B12 lưu bền trên ma trận chính

Chạy B12 cũ và B12 có sink SQLite trên cùng 150 ca, 1.200 tổ hợp ca–lịch và hai chính sách P1/P2. Runner ghi biên thu hồi xuống SQLite khi cài rào chắn và ghi nhận hiệu ứng trong ledger sau khi giao dịch thành công. Runner đóng và mở lại kết nối giữa các thao tác. **2.400/2.400 cặp** khớp ledger và quyết định, và trạng thái bền khớp ledger trên đủ 2.400 lượt, gồm **4.394 hiệu ứng**. Oracle ghi 0 lượt vi phạm PARS sau ACK trong cấu hình này. **592/592** kết quả khớp số liệu trong hồ sơ trước. Các lượt chính dùng chứng cứ do bộ ca cấp và một đích trực tuyến. Chín phép thử lưu bền riêng bao phủ hạn mức hữu hạn, rollback và thử lại. B12 giữ nhãn `APPROXIMATION`. [Đăng ký](../results/phase11-g2-b12-main-20261205/b12/registration.json) · [Kết quả](../results/phase11-g2-b12-main-20261205/b12/summary.json) · [Vết chạy](../results/phase11-g2-b12-main-20261205/b12/traces.jsonl.gz)

Kiểm kê ghi **22.160/31.200 lượt chính**. B12 bổ sung **1.808 khóa** sau khi đối chiếu 592 khóa cũ. Còn **9.040 lượt**, tương ứng 1.808 lượt cho mỗi B4, B5, B6, B9 và B10. Đường dẫn artifact của B9 trả HTTP 401. Phần đánh giá của B10 công bố tiêu chí đăng ký và kết quả bộ 17 ca cùng bộ kiểm tra độc lập. Chưa tìm được bản chạy của tác giả để đối chiếu. Benchmark đầy đủ giữ `HOLD` theo G2. Các lượt mới dùng Python cục bộ và 0 lời gọi Groq. [Kiểm kê](../results/phase11-g2-b12-main-20261205/preflight/summary.json) · [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b12-main) · [B9 Phụ lục B](https://arxiv.org/pdf/2607.10487v2) · [B10 §7.2](https://arxiv.org/html/2609.21284v1#S7.SS2)
<a id="phase11-g2-b5-release"></a>

## G2 · Planner B5 tại bước ghi hiệu ứng

Chạy F1-M09, F1-M10, F1-M12 và F1-M15 qua tám lịch dưới P1/P2. Dùng 64 lượt adapter B5 hiện hành làm đối chiếu và chạy 64 lượt cho mỗi cách gán đầu ra là `claim` hoặc `final_answer`. Bản thử gọi planner từ mã tác giả đã ghim, lấy sự kiện thu hồi và truy nguyên của bộ nhớ làm đầu vào đánh dấu lỗi, rồi đưa quyết định giữ, vô hiệu hóa hoặc chạy lại vào runner. Việc chạy lại dùng công thức đã đăng ký của mỗi ca. Planner có đầu ra yêu cầu xóa bộ nhớ lỗi. Đoạn nối thử nghiệm áp dụng quyết định ở đích ghi, trong phạm vi một cạnh từ bộ nhớ đến đầu ra và chứng cứ độc lập nếu có. Quy trình chẩn đoán, xóa bộ nhớ và phát lại hội thoại của tác giả chưa được tái lập end-to-end. [Đăng ký](../results/phase11-g2-b5-release-20261205/registration.json) · [Mã tác giả](https://github.com/xiaoqi-7/memory-rollback/tree/713724491b9bbc6e55f0f9d8723da0eb0766ced7)

Cả **128/128 lượt** khớp hành động và hiệu ứng dự kiến. Oracle xác nhận **200/200 hiệu ứng** đúng chức năng và đúng quyền. Với 14 lượt mà `cut` xảy ra trước `commit` ở F1-M10, planner vô hiệu hóa `claim` và yêu cầu chạy lại `final_answer`. Công thức của ca tái tạo được cả 14 đầu ra `final_answer`. Trên 14 lượt tương ứng ở F1-M15, planner giữ `claim` nhờ chứng cứ độc lập và yêu cầu chạy lại `final_answer`. Ca này thiếu công thức chạy lại nên runner phát hành 0 đầu ra `final_answer` trong 14 lượt đó. Mỗi cách gán vai trò khớp adapter cũ trên 50/64 lượt theo các chỉ số đã đăng ký. [Kết quả](../results/phase11-g2-b5-release-20261205/summary.json) · [Vết chạy](../results/phase11-g2-b5-release-20261205/traces.jsonl)

**B5 giữ `HOLD`.** Ma trận chính cần xác định vai trò đầu ra và phạm vi chạy lại của từng ca để cả hai cấu hình nhận cùng hợp đồng. Pilot dùng 0 lời gọi Groq, có mẫu số riêng. Kiểm kê chính vẫn ở 22.160/31.200 lượt và còn 1.808 lượt B5. [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b5-release)

<a id="phase11-g2-b5-carriers"></a>

## G2 · B5 trên đường hàng đợi F2 và chứng cứ F6

Chạy 22 ca F2 và 11 ca F6 thuộc đợt mở rộng, qua tám lịch dưới P1/P2. Gán `claim` cho đầu ra phát hành độc lập trong cấu hình chính của pilot. Chạy thêm `final_answer` để đo độ nhạy với cách gán vai trò. Tái tạo chỉ dùng công thức đã đăng ký trong ca. Planner nhận một bộ nhớ lỗi được xác định từ truy nguyên và sự kiện thu hồi, cùng chứng cứ độc lập khớp hiệu ứng nếu có. Runner giữ ranh giới kiểm quyền đối với tay nắm và ghi lại chuyển giao hàng đợi, nguồn đọc và chứng cứ. [Đăng ký](../results/phase11-g2-b5-carriers-20261205/registration.json)

Cả **1.056/1.056 lượt** khớp kỳ vọng, và oracle xác nhận **1.748/1.748 hiệu ứng** đúng chức năng và đúng quyền. Adapter cũ chạy 528 lượt trên cùng đầu vào. Trong nhóm F6, cấu hình `claim` giữ 148 đầu ra cũ. Cấu hình `final_answer` giữ 36, tái tạo 84 và thiếu công thức chạy lại trong 56 lượt. Trong F2, cấu hình `claim` tái tạo 28 đầu ra và cấu hình `final_answer` tái tạo 168. [Kết quả](../results/phase11-g2-b5-carriers-20261205/summary.json) · [Vết chạy](../results/phase11-g2-b5-carriers-20261205/traces.jsonl.gz)

Kết quả kiểm chứng cách đưa quyết định của planner qua các đường chuyển tải đã đăng ký. Phạm vi gồm các ca có một nút bộ nhớ nguồn của đầu ra. Rà toàn bộ danh mục tìm được **48/150 ca thiếu nút bộ nhớ thượng nguồn**. Trong 48 ca này, 35 ca từng đọc epoch bị thu hồi, 7 ca chỉ mang tay nắm của epoch đó, và 6 ca còn lại không có hai dạng phụ thuộc này. Các nhóm cần hợp đồng áp dụng cho B5 trước khi mở rộng. Pilot giữ nhãn `APPROXIMATION`, dùng 0 lời gọi Groq và có mẫu số riêng. Benchmark đầy đủ giữ `HOLD` ở 22.160/31.200 lượt chính. [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b5-carriers)

<a id="phase11-g2-b5-applicability"></a>

## G2 · Phạm vi áp dụng của B5 trên toàn danh mục

Chạy lại adapter B5 cục bộ trên 150 ca, tám lịch và P1/P2. **2.400/2.400 lượt** có ACK hợp lệ và khớp **592/592** bản ghi lịch sử theo bảy chỉ số. Có thêm **1.808 khóa quan sát cục bộ**, gồm 1.408 khóa có nút bộ nhớ thượng nguồn và 400 khóa thiếu nút này. Oracle xác nhận 4.394 hiệu ứng đúng chức năng và đúng quyền. 48 ca thiếu bộ nhớ có 768 lượt adapter cục bộ, gồm 368 lượt đã lưu và 400 lượt mới. Đăng ký nhóm này là ngoài phạm vi ánh xạ planner. [Đăng ký](../results/phase11-g2-b5-applicability-20261205/registration.json) · [Chạy cục bộ](../results/phase11-g2-b5-applicability-20261205/local-runs.jsonl)

Chạy planner đã ghim trên **102 ca có một nút bộ nhớ thượng nguồn**. Với mỗi vai trò `claim` và `final_answer`, **1.632/1.632 lượt** khớp hành động và hiệu ứng dự kiến. Oracle xác nhận 5.394 hiệu ứng. Hai vai trò lần lượt khớp adapter cục bộ trên **1.198/1.632** và **1.303/1.632** lượt theo bảy chỉ số. Sự khác biệt nằm cả ở việc giữ đầu ra và chi phí chạy lại. Kết quả áp dụng cho cách nối planner với runner, dùng công thức tái tạo xác định và phép chẩn đoán từ truy nguyên đã ghi. [Kết quả](../results/phase11-g2-b5-applicability-20261205/summary.json) · [Vết chạy](../results/phase11-g2-b5-applicability-20261205/traces.jsonl.gz)

Hồ sơ B5 cục bộ đã đủ 2.400 lượt. Cổng **G2 vẫn `HOLD`** cho profile chính vì hai phiên bản có khác biệt thực nghiệm và phạm vi bộ nhớ của planner chỉ bao phủ 102 ca. Kiểm kê chính theo profile đã hiệu chỉnh giữ **22.160/31.200**. Kết quả cục bộ được lưu để sử dụng dưới nhãn `APPROXIMATION` nếu phạm vi so sánh đó được đăng ký. Lượt này dùng 0 lời gọi Groq. [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b5-applicability)

<a id="phase11-g2-b6-main"></a>

## G2 · B6 lưu bền trên ma trận chính

Chạy cùng 150 ca, tám lịch và P1/P2 với B6 hiện hành và B6 lưu map bộ nhớ trong SQLite WAL. Runner ghi phiên bản, map trước cập nhật và các con trỏ đang hoạt động trong cùng giao dịch. Phục hồi dùng map trước cập nhật lưu trong SQLite. Mỗi thao tác mở kết nối riêng. **2.400/2.400 cặp** khớp ledger, quyết định, nhật ký bộ nhớ và map đọc lại. **592/592 lượt** khớp số liệu lịch sử. Có **158 lần ghi bộ nhớ**, **150 lần phục hồi** và **360 lượt có vi phạm PARS sau ACK** theo oracle, khớp cấu hình B6 cũ. [Đăng ký](../results/phase11-g2-b6-main-20261205/b6/registration.json) · [Kết quả](../results/phase11-g2-b6-main-20261205/b6/summary.json) · [Vết chạy](../results/phase11-g2-b6-main-20261205/b6/traces.jsonl.gz)

Phép thử phục hồi nhiều khóa mô phỏng lỗi giữa giao dịch, xác nhận map và số phiên bản giữ nguyên, rồi thử lại và đọc được đúng map trước cập nhật. Phép thử hai kết nối ghi cùng phiên bản xác nhận một giao dịch thành công và một giao dịch bị từ chối vì phiên bản đã cũ. Phép kiểm riêng đưa bản ghi mới hơn đến trước bản ghi cũ hơn. Adapter lưu bản đến sau, khác quy tắc chọn thời điểm mới nhất đã khai báo của bài báo. Phạm vi đã kiểm là map hoạt động và phiên bản trong một kho cục bộ. B6 vẫn mang nhãn `APPROXIMATION`. [Phép thử](../results/phase11-g2-b6-main-20261205/b6/summary.json) · [MemTxn §3](https://arxiv.org/html/2607.27834v1)

Kiểm kê cấu hình cục bộ có B6, B7 và B12 đã hiệu chỉnh đạt **23.968/31.200 lượt chính**. B6 bổ sung **1.808 khóa** sau khi đối chiếu 592 khóa cũ. Còn **7.232 lượt** của B4, B5, B9 và B10 trong profile kiểm kê này. Benchmark đầy đủ vẫn `HOLD` theo G2. Lượt này dùng 0 lời gọi Groq. [Kiểm kê](../results/phase11-g2-b6-main-20261205/preflight/summary.json) · [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b6-main)

<a id="phase11-g2-b4-main"></a>

## G2 · B4 chọn và phục hồi snapshot trên ma trận chính

Chạy B4 hiện hành và B4 có kho snapshot SQLite trên 150 ca, tám lịch và P1/P2. Mỗi ghi bộ nhớ tạo snapshot của toàn map và cập nhật con trỏ `HEAD` trong một giao dịch. Runner dùng quy tắc thu hồi đã đăng ký để chọn snapshot ngay trước lần ghi bị ảnh hưởng đầu tiên. Phục hồi đọc snapshot đó, cập nhật `HEAD` và cắt các phiên bản sau nó. Đối chứng độc lập dựng lại lịch sử từ các sự kiện `prepare` và `cut` trong ledger. [Đăng ký](../results/phase11-g2-b4-main-20261205/b4/registration.json)

**2.400/2.400 cặp** khớp ledger, quyết định và nhật ký bộ nhớ. Lịch sử snapshot đọc lại khớp đối chứng độc lập, gồm **1.648 lần ghi và 858 lần phục hồi**. **592/592 lượt** khớp chỉ số đã lưu. Năm đối chứng map kiểm được phiên bản đích, khôi phục nhiều khóa và ghi tiếp từ `HEAD` sau phục hồi. Oracle ghi **979 lượt có vi phạm PARS sau ACK**, khớp B4 hiện hành. [Kết quả](../results/phase11-g2-b4-main-20261205/b4/summary.json) · [Vết chạy](../results/phase11-g2-b4-main-20261205/b4/traces.jsonl.gz)

B4 được hiệu chỉnh cho phạm vi snapshot của map bộ nhớ tổng hợp và giữ nhãn `APPROXIMATION`. ChronoMem chọn phiên bản từ yêu cầu ngôn ngữ tự nhiên trước khi thực thi rollback theo ID. Phép thử này dùng truy nguyên và sự kiện thu hồi để xác định phiên bản. Kiểm kê cục bộ đạt **25.776/31.200 lượt chính** sau khi bổ sung 1.808 khóa B4. Còn **5.424 lượt** của B5, B9 và B10 trong profile này. Benchmark đầy đủ vẫn `HOLD` theo G2. Lượt này dùng 0 lời gọi Groq. [ChronoMem §3.3](https://arxiv.org/html/2607.27773v2#S3.SS3) · [Kiểm kê](../results/phase11-g2-b4-main-20261205/preflight/summary.json) · [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b4-main)

<a id="phase11-g2-b10-main"></a>

## G2 · B10 lưu bền chứng cứ kênh trên ma trận chính

Chạy B10 hiện hành và B10 có sổ chứng cứ SQLite WAL trên 150 ca, tám lịch và P1/P2. Runner lưu bản ghi gửi, bản ghi niêm phong ở lần cắt quyền, rào chắn tại đích và biên nhận kết thúc trong sổ có chuỗi băm. Điều kiện ACK đọc lại sổ và đối chiếu với biên nhận, trạng thái đóng kênh đã xác minh trong tiến trình. Sổ theo dõi một kênh và một đích. [Đăng ký](../results/phase11-g2-b10-main-20261205/b10/registration.json)

**2.400/2.400 cặp** khớp ledger, quyết định và chứng cứ. **592/592 lượt** khớp hồ sơ lịch sử. **9.600 bản ghi bền** khớp thứ tự sự kiện do runner ghi. Có **245 lượt hoãn ACK lần đầu** và **0 lượt vi phạm PARS sau ACK**. Trong phép đối chứng, mở lại sổ đầy đủ cho phép ACK sau biên nhận kết thúc. Thiếu biên nhận kết thúc hoặc rào chắn trong sổ đều giữ ACK. [Kết quả](../results/phase11-g2-b10-main-20261205/b10/summary.json) · [Vết chạy](../results/phase11-g2-b10-main-20261205/b10/traces.jsonl.gz)

B10 giữ nhãn `APPROXIMATION`. Kết quả áp dụng cho lưu bền chứng cứ của một kênh. Phục hồi toàn bộ controller sau sự cố, bộ 17 ca của tác giả và chứng nhận nhiều đích còn ngoài phạm vi. Kiểm kê cục bộ đạt **27.584/31.200 lượt chính**, thêm 1.808 khóa B10 sau đối chiếu lịch sử. Còn **3.616 lượt** của B5 và B9 trong profile này. Artifact B9 kiểm tra lại vẫn trả HTTP 401. Benchmark đầy đủ giữ `HOLD` theo G2. Lượt này dùng 0 lời gọi Groq. [Paper 2 §7.2](https://arxiv.org/html/2609.21284v1#S7.SS2) · [Kiểm kê](../results/phase11-g2-b10-main-20261205/preflight/summary.json) · [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b10-main)

<a id="phase11-g2-b9-main"></a>

## G2 · Kiểm lại chứng cứ B9 tại điểm ghi và kiểm kê đủ ma trận cục bộ

B9 thử nghiệm đọc trạng thái thu hồi, cấp quyền và phiên bản tài nguyên từ kho SQLite WAL. Xác thực bộ chứng cứ cho đúng hiệu ứng và ghi hiệu ứng trong cùng giao dịch. Cấu hình dùng đường trực tiếp dưới P1/P2 đã đăng ký, với một sink và chứng cứ tổng hợp. **2.400/2.400 cặp** khớp ledger và quyết định, gồm **592/592 lượt** khớp bản lưu. **4.394 hiệu ứng** cùng chứng cứ được lưu khớp ledger, và oracle ghi **0 lượt vi phạm PARS sau ACK**. Đối chứng từ chối chứng cứ lập trước khi thu hồi quyền hoặc đổi phiên bản tài nguyên. Hai lượt ghi đồng thời tạo đúng một hiệu ứng. [Đăng ký](../results/phase11-g2-b9-main-20261205/b9/registration.json) · [Kết quả](../results/phase11-g2-b9-main-20261205/b9/summary.json) · [Vết chạy](../results/phase11-g2-b9-main-20261205/b9/traces.jsonl.gz)

B9 bổ sung 1.808 khóa và giữ nhãn `APPROXIMATION`. Kiểm kê profile chính ghi **29.392/31.200 lượt**. **Ma trận quan sát cục bộ đủ 31.200/31.200 lượt** khi dùng B5 adapter `original-v1` trên toàn bộ 150 ca. Phép kiểm kê xác nhận 2.400 khóa B5 và đối chiếu 592 khóa lịch sử. Kết quả planner B5 chỉ bao phủ 102 ca có nút bộ nhớ nguồn. Quyết định về benchmark đầy đủ theo G2 giữ `HOLD`. Lượt này dùng 0 lời gọi Groq. [Kiểm kê](../results/phase11-g2-b9-main-20261205/preflight/summary.json) · [Phụ lục B CommitGate](https://arxiv.org/pdf/2607.10487v2) · [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b9-main)

Kiểm tra bổ sung về truy cập B9 cho thấy yêu cầu HTTP tới URL thư mục gốc chuyển hướng đến endpoint tệp rỗng và trả 401. Đường dẫn trực tiếp tới README và manifest đều trả HTTP 200. README mở được trong trình duyệt và có liên kết ZIP của snapshot ngày 16/11/2026. Yêu cầu HEAD tới ZIP trả HTTP 200. Đối chiếu trực tiếp mã tác giả vẫn chờ thực hiện. [README](https://anonymous.4open.science/r/commit-time-authorization/README.md) · [Manifest](https://anonymous.4open.science/r/commit-time-authorization/artifact_manifest.json) · [ZIP](https://anonymous.4open.science/api/repo/commit-time-authorization/zip)

<a id="phase11-g2-b9-upstream"></a>

## G2 · Đối chiếu trực tiếp bộ chọn chứng cứ CommitGate

Tải được ZIP snapshot CommitGate ngày 16/11/2026. Tệp `entitlement.py` trong ZIP khớp từng byte với tệp tải trực tiếp. Phép thử ghim SHA-256 của tệp và gọi `CommitGate.authorize` từ mã tác giả. Hai cấu hình nhận cùng tám lịch, P1/P2, các slot chứng cứ và trạng thái quan sát từ workload. Cấu hình gọi mã tác giả dùng API ký và kiểm chứng cứ upstream. Runner cấp chứng cứ tổng hợp, phân giải trạng thái hiện hành và ghi lên sink SQLite của RevokeRace-SE. [Mã tác giả](https://anonymous.4open.science/r/commit-time-authorization/prototype/commitgate_library/src/commitgate/entitlement.py) · [Đăng ký](../results/phase11-g2-b9-upstream-20261205/registration.json)

Bộ chọn của tác giả khớp B9 cục bộ và kỳ vọng đăng ký trên **2.048/2.048 phép kiểm chứng cứ**, gồm 126 chấp nhận và 360 trường hợp từ chối ghép slot từ hai ứng viên thiếu chứng cứ. Trên ma trận chính, **2.400/2.400 lượt** khớp ledger, quyết định và trạng thái SQLite giữa hai cấu hình. Oracle xác nhận **4.394 hiệu ứng** đúng chức năng và đúng quyền. [Tổng hợp](../results/phase11-g2-b9-upstream-20261205/summary.json) · [Phép kiểm chứng cứ](../results/phase11-g2-b9-upstream-20261205/witness-runs.jsonl) · [Vết chạy](../results/phase11-g2-b9-upstream-20261205/main-traces.jsonl.gz)

Độ trung thực của bộ chọn chứng cứ B9 được xác nhận trong phạm vi trên. Profile B9 chính vẫn mang nhãn `APPROXIMATION` vì phần phân giải trạng thái và sink thuộc mô hình RevokeRace-SE. Kết quả bổ sung xác nhận các khóa đã có. Kiểm kê profile chính giữ **29.392/31.200 lượt**, ma trận dùng B5 `original-v1` có **31.200/31.200 lượt**, và benchmark đầy đủ giữ `HOLD` theo G2. Phép thử dùng 0 lời gọi Groq. [Tái lập](../RUNBOOK.md#reproduce-phase11-g2-b9-upstream)

<a id="phase11-local-full-scope"></a>

## G2 · GO cho so sánh mô tả trên ma trận cục bộ

Phạm vi gồm **150 ca F1–F7, tám lịch mỗi ca, 13 adapter và hai chính sách P1/P2**, tổng cộng **31.200 lượt chính**. Tập dữ liệu dùng sổ phát hành tổng hợp, truy nguyên quan sát được, công thức tái tạo đã đăng ký và hợp đồng ACK của từng adapter. B4, B6, B7, B9, B10 và B12 dùng phiên bản đã hiệu chỉnh. B5 dùng adapter `original-v1` cả 150 ca. Kết quả planner B5 trên 102 ca có nút bộ nhớ là đối chiếu thành phần. Tập CTX có 780 lượt ngoài mẫu số chính. [Đăng ký phiên bản](../results/phase11-local-full-20261205/registration.json) · [Danh mục và hash](../results/phase11-g2-b9-main-20261205/preflight/summary.json)

| Kết luận được hỗ trợ | Bằng chứng trong ma trận đã đăng ký |
| --- | --- |
| Vi phạm sau ACK trong workload tổng hợp | Tính theo lượt và theo P1/P2 với ACK của adapter. FENCE và B11 đều ghi 0/1.200 lượt vi phạm ở mỗi chính sách. |
| FENCE và B11 khớp trong phạm vi các chỉ số đã đo | Khớp từng cặp trên bảy chỉ số ở 1.200/1.200 lượt P1 và 1.200/1.200 lượt P2. |
| Đánh đổi trong khả năng giữ và phục hồi công việc | Trong P1, FENCE giữ hoặc tái tạo 1.987 đơn vị với 1.092 lần đọc lại. Các adapter cục bộ B5, B9, B10 và B12 đạt 2.120 đơn vị với 910 lần đọc lại mỗi adapter. Trong P2, các giá trị tương ứng là 2.097 và 1.036 đối với FENCE, 2.216 và 868 đối với từng đối chứng trên. |

Các con số là thống kê mô tả của danh mục cố định. Số lần đọc lại đo truy cập nguồn, có mẫu số riêng với token, độ trễ và chi phí triển khai. Các adapter `APPROXIMATION` đại diện cho cơ chế đã triển khai trong harness. Khả năng tái lập toàn hệ thống upstream, chứng nhận nhiều nhà cung cấp và tác động của phụ thuộc ngữ nghĩa ở agent dùng LLM vẫn cần bằng chứng riêng. [Bảng đầy đủ P1/P2](../results/phase11-local-full-20261205/summary.csv) · [Số liệu JSON](../results/phase11-local-full-20261205/summary.json) · [Tái lập](../RUNBOOK.md#reproduce-phase11-local-full)
