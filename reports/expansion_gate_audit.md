# Kiểm chứng G2 và G4 cho RevokeRace-SE

05/12/2026 · **G2 đạt trong phạm vi adapter cục bộ đã kiểm. G4 có câu hỏi và tín hiệu từ pilot, còn thiếu bằng chứng để mở 1.200 lượt.** Giai đoạn 11 giữ `HOLD`. Đợt kiểm chứng dùng dữ liệu tổng hợp, test hiện có và nhật ký live đã lưu. [Số liệu và SHA-256](../results/g2-g4-20261205/audit.json) · [Log 103 test](../results/g2-g4-20261205/unit_tests.log) · [Cách tái lập](../RUNBOOK.md#reproduce-expansion-gate-audit)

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
