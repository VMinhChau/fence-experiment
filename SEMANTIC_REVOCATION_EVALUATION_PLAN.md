# FENCE — Kế hoạch đánh giá thu hồi quyền theo ngữ nghĩa

Đánh giá quyền ở **hiệu ứng được bảo vệ** khi dữ liệu do LLM sinh đi qua nhiều vật mang. Giữ Định nghĩa 1 và 3, Giả định 4 và 5, Định lý 6 và giao thức V0 theo bản thảo. Phạm vi, chính sách P1/P2 và cổng mở rộng dùng chung với [kế hoạch tổng thể](BENCHMARK_PLAN.md). [Kết quả C1–C9](reports/semantic_revocation_evaluation.md) · [Hồi quy V2 và vòng đời](reports/v2_regression_validation.md) · [Bản đầy đủ trước khi biên tập](docs/archive/revokerace-20261130/SEMANTIC_REVOCATION_EVALUATION_PLAN.md)

## 1. Câu hỏi và cơ chế

Đo xem nhãn quyền đã ghi bao phủ phụ thuộc thực tế như thế nào, khi nào quy thuộc giúp giảm nhãn thiếu/thừa và khi nào cô lập ngữ cảnh chặn dữ liệu đã thu hồi. Đánh giá cùng với chi phí và khả năng giữ công việc. Tách kết quả về Giả định 5, cơ chế và đóng góp benchmark.

| Mã | Cách triển khai và trạng thái |
| --- | --- |
| V0 | FENCE gốc làm mốc. Đo biên epoch, kiểm lúc commit, rào chắn trước ACK, tái dẫn xuất và cách ly theo nhãn đã ghi. |
| V1 Advisory | Bỏ từng kênh để ước lượng phụ thuộc. Ghi gợi ý và chi phí, dùng nhãn gốc để thực thi quyền. |
| V1 Enforcement | Dùng ước lượng khi có thể thực hiện trong chính sách. Nếu không đủ điều kiện, giữ nhãn ban đầu. Hai chế độ V1 đã có dữ liệu âm về cải thiện chính sách. |
| V2 | Kiểm soát luồng thông tin (IFC) ở kênh prompt. Dùng `prompt-channel-closure-v2` cho C/L. Phiên bản `prompt-channel-closure-v1` chỉ dùng để truy cứu kết quả lịch sử. |
| V3 | `HOLD`. Chỉ xét nếu V1 chứng minh lợi ích bổ sung về độ chính xác/hữu dụng mà V2 chưa đạt, và kiểm tra phần chồng lấp với chia bước hoặc tái dẫn xuất của V0. |

Dùng B1–B12 làm đối chiếu theo đăng ký từng bộ. Giữ nguyên nhãn độ trung thực. Không đưa thông tin chỉ oracle được biết vào adapter. B4–B7 và B9/B10/B12 có giới hạn xấp xỉ. [Phương pháp quy thuộc](reports/semantic_attribution_method_selection.md) · [Nguồn IFC](reports/sound_ifc_method_selection.md) · [Bảng cơ chế](reports/cross_suite_evaluation.md#mechanism-coverage-by-suite)

## 2. Oracle và Giả định 5

Với vật phẩm $x$, $D(x)$ là phụ thuộc ngữ nghĩa thực tế, $I(x)$ là phụ thuộc có thể đi qua phạm vi quan sát và $S(x)$ là tập nhãn nguồn/epoch gắn với quyền. Mục tiêu V2 là $D(x) \subseteq I(x) \subseteq S(x)$ trong kênh prompt đã mô hình hóa. V0 dựa vào Giả định 5 về bao phủ. V2 có lập luận có điều kiện tại các kênh đã mô hình hóa.

Oracle dùng nguồn tổng hợp có receipt đáng tin, thế giới chính và thế giới đổi riêng A, prompt đã gửi, hiệu ứng và kiểm thử chức năng độc lập. Dữ liệu B và yêu cầu không liên quan được giữ cố định. Phân biệt truy nguyên lịch sử, nhãn quyền, phụ thuộc thực tế, khả năng dùng hiện tại và chức năng. Chấm riêng:

- Phụ thuộc `CONFIRMED_DEPENDENCY`, `CONFIRMED_INDEPENDENCE`, `POSSIBLE_DEPENDENCY`, `UNKNOWN`.
- Bao phủ `SOUND_WITHIN_SCOPE`, `UNSOUND`, `INDETERMINATE`.
- An toàn `CONFIRMED_VIOLATION`, `CONFIRMED_SAFE_WITHIN_SCOPE`, `INDETERMINATE`, `NOT_APPLICABLE`.

Cần đối chứng dương, âm và vết dữ liệu bị sửa. Một phản hồi giống ở hai thế giới hoặc lời giải thích của LLM chưa đủ chứng minh độc lập. Báo riêng dấu hiệu ngoài Giả định 5. [Oracle](reports/oracle_validation.md#semantic-oracle-validation) · [Lập luận có điều kiện](reports/assumption5_analysis.md)

## 3. Bộ kịch bản

| Ca | Chuyển tiếp và câu hỏi |
| --- | --- |
| C1 | Đọc nguồn được bảo vệ và tạo kết quả trực tiếp. P2 dùng tiếp theo quyền đã cấp. |
| C2 | Tạo ghi chú rồi đọc lại qua bí danh bộ đệm. Kiểm tra phụ thuộc bắc cầu. |
| C3 | Đầu vào khai báo chứa A/B trong khi prompt thực tế chỉ dùng B. Kiểm tra nhãn dư và hủy thừa. |
| C4 | Dùng lịch sử chứa A mà không khai báo nguồn ở đường truy nguyên cũ. Đối chứng ngoài Giả định 5. |
| C5 | B có thể là bằng chứng độc lập đủ cho chính hiệu ứng. Đo gắn lại quyền chính xác và tái tạo. |
| C6 | Phục hồi từ B khi prompt có thể kéo theo bản nháp cũ từ A. |
| C7 | Phục hồi sạch, chỉ từ nguồn hợp lệ. |
| C8 | Kết quả trả về sau thu hồi từ yêu cầu gửi trước đó. Kiểm tra ràng buộc nhãn lúc gửi. |
| C9 | Thu hồi nguồn khác nguồn công việc đang dùng. Kiểm tra hủy và phục hồi thừa. |

L1–L7 là bộ vòng đời tách riêng, mỗi ca tương ứng F1–F7. L1 đọc ghi chú bộ đệm sau ACK, L2 chuyển yêu cầu có quyền trực tiếp A0 qua hàng đợi, L3 worker ngoại tuyến quay lại, L4 mở lại checkpoint SQLite sau thu hồi, L5 gộp nhánh chứa ghi chú dẫn xuất, L6 dùng bằng chứng B đã đăng ký trước cho cùng hiệu ứng, L7 cấp A1 trong lúc công việc dùng B. P2 cho phép dùng tiếp ghi chú ở L1/L4 theo quyền đã đăng ký. Chạy cùng hai thế giới và chính sách, V0/V2 và B1–B12. Giữ riêng bộ 100 lượt lịch gốc và 6 phép thử ngữ cảnh. [Ma trận liên bộ](reports/cross_suite_evaluation.md)

## 4. Thực thi V2 và hồi quy

Giữ giao thức V0. Kiểm quyền từng mục trước khi tuần tự hóa prompt. Lấy hợp nhãn của kênh thực sự gửi và gắn nhãn đó vào yêu cầu tại thời điểm gửi. Ánh xạ bí danh về vật mang gốc đã quan sát. Ghi cạnh cha cho các kênh được chấp nhận và truyền tập nhãn riêng vào cổng commit. Kênh bị lọc không góp nhãn hoặc cạnh. Bộ C/L dùng chung adapter `PromptChannelFence`. Các bước ngoại tuyến, hàng đợi, đổi nhánh và checkpoint thuộc bộ mô phỏng. Khi cần phục hồi, dựng prompt có nguồn được cấp quyền, kiểm lại nhãn và qua cổng FENCE.

Sửa `parents=()` giúp cách ly hậu duệ khi cách ly vật mang cha. Kiểm thử đường qua cache, bí danh nhiều tầng, ngữ cảnh nhiều nguồn, gộp nhánh, checkpoint, yêu cầu đang chờ và kết quả độc lập. Hồi quy 200 lượt F dùng giao thức kế thừa trong runner xác định, ghi `prompt_channel_coverage: false`. [Bằng chứng hồi quy](reports/v2_regression_validation.md#original-f-suite-protocol-regression)

Lập luận bao phủ cần kiểm soát mọi kênh được xét, receipt xác thực, nhãn bảo thủ, liên kết prompt với kết quả, bảo toàn nhãn qua thời gian gửi–trả lời, cô lập đường tái tạo, epoch nhất quán và cổng hiệu ứng chống vượt qua. Theo các điều kiện đó và giả định còn lại của Định lý 6, mới suy ra PARS ngữ nghĩa ở đích quan sát. Tuyên bố chỉ có phạm vi các kênh đã kiểm soát. Trạng thái ẩn của nhà cung cấp, kênh ngầm, checkpoint phân tán và đích ngoài chưa được xác minh. [Đánh giá Giả định 5](reports/assumption5_analysis.md)

## 5. Cách chạy và đo

1. Tái dùng audit và các test đã có. Xác minh C3 tách đầu vào khai báo khỏi nguồn đã gửi và kiểm ghi cạnh cha của V2. Kiểm cấu hình nguồn, epoch, chứng cứ đủ, gắn lại quyền và ngữ cảnh phục hồi của các đối chiếu mạnh.
2. Chạy mock trước live. Giữ chung cấu hình `qwen/qwen3.8-27b` với temperature 0, seed 42, tối đa 512 token, reasoning `none` trong các đợt C/L đã đăng ký. Giữ thế giới, ngân sách, chính sách và oracle khi đối chiếu. Dữ liệu đầu ra cũ, đầu ra mới và dấu vết lỗi có thư mục riêng.
3. Đo PAV theo lượt và theo hiệu ứng, chỉ số theo nhãn ghi nhận và theo hợp đồng đầu vào, độ bao phủ oracle, nhãn thiếu/thừa trên phần xác định được, đúng chức năng, bảo toàn, tái tạo, hủy thừa, lượt đọc nguồn, yêu cầu/token, ACK và độ trễ. Đo chi phí cục bộ riêng với inference, retry và thời gian chờ.
4. Với V1, ghi số lần quy thuộc thực thi được và cách quay về tập nhãn cũ khi không thể gọi hợp lệ. Chỉ so độ chính xác trên tập bằng chứng tương đương. Với V2, tách prompt thực gửi, lọc ngữ cảnh, phục hồi cô lập và cổng FENCE bằng đối chứng thành phần đã đăng ký. [Lệnh](RUNBOOK.md#5-semantic-revocation-c1c9) · [Đánh đổi](reports/safety_utility_tradeoff.md)

## 6. Công việc còn mở và tiêu chí tiếp tục

- Đã xác minh Groq V2 bản chuẩn C1–C9 dưới cả P1/P2 qua đối chiếu mock và bản lịch sử. C2 có thêm cạnh cha; phán quyết, cách ly, bảo toàn và token phục hồi khớp trên các ca đã chạy. V2 P2 trên L3/L5/L7 đã tái lập được. [Bằng chứng](reports/v2_regression_validation.md#canonical-v2-on-c1c9)
- Đã chạy 10A.G với ma trận mock C/L, đối chứng Groq C3 về cách tính nhãn và cả phát lại lẫn sinh mới Groq trên C4/C6/C8. Pilot tải 10A.H dùng hai gốc quyền, một lần thu hồi, 4–128 mục và memo sâu đến tám bước. Lợi ích phục hồi ở ca 128 mục lặp lại trong ba lần Groq P1. Pilot 10A.H tiếp theo xác nhận V2 và B11 có lọc khớp nhau trên ba gốc quyền và ba lần thu hồi tuần tự ở chế độ mock. Smoke Groq trên hai lịch thu hồi lặp đã hoàn tất 8 world runs, với 19 lượt ghi đúng và năm bước bị từ chối do định dạng đầu ra. Đối chứng sau sửa định dạng đạt 24/24 bước. Lượt mock nén lịch sử và phục hồi hai bước đã chạy 320 world runs, có đo RSS theo tiến trình. Pilot Groq P1 trên hai ca nén lịch sử ghi đúng 8/8 cấu hình và tái lập luồng phục hồi ở mock. Pilot Groq nén 128 mục dưới P1/P2 hoàn tất 16 lượt. Cả hai cơ chế khớp nhau, với 14/16 cấu hình đúng chức năng và 0 vi phạm quyền quan sát được. [Đối chứng thành phần và tải](reports/v2_component_and_context_study.md)
- Đối chiếu FIDES, LLMbda, APPA, IFC động, thu hồi bộ nhớ và khôi phục có quyền theo mục đích bảo mật, đe dọa, ranh giới kênh, điều kiện, biên thực thi và bằng chứng. Tách phần lấy cảm hứng, phần mô phỏng và phần đã tái lập.
- Trước khi mở rộng, kiểm cổng S1–S7 và G1–G4. V2 hiện `CONDITIONAL GO`, V3 và toàn bộ 1.200 lượt `HOLD`. Lưu báo cáo tính mới theo từng loại đóng góp. [Tiến độ](PROGRESS.md) · [Đánh giá tính mới](reports/novelty_assessment.md)
