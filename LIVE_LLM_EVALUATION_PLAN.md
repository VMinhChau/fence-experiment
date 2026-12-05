# FENCE — Kế hoạch đánh giá bằng LLM thật

Kế hoạch này điều phối triển khai LangGraph và pilot Groq của RevokeRace-SE. [Kế hoạch tổng thể](BENCHMARK_PLAN.md) quy định chính sách, định nghĩa PARS, cơ chế và cổng mở rộng. Các thử nghiệm C1–C9 và L1–L7 có thiết kế riêng. [Kế hoạch ngữ nghĩa](SEMANTIC_REVOCATION_EVALUATION_PLAN.md) · [Lệnh chạy](RUNBOOK.md) · [Bản đầy đủ trước khi biên tập](docs/archive/revokerace-20261130/LIVE_LLM_EVALUATION_PLAN.md)

## 1. Câu hỏi và phạm vi

Đo an toàn sau ACK, công việc hợp lệ giữ được, hủy thừa, chất lượng và chi phí tái tạo, phụ thuộc qua nhiều vật mang, lịch sử mô hình và khả năng mở rộng. Tách sai khác do cơ chế, adapter, mô hình và oracle. Giữ cả kết quả âm và bất định. Tích hợp LangGraph và nhận được phản hồi mô hình là bằng chứng về hạ tầng.

Pilot Groq cũ dùng sổ phát hành tổng hợp và giới hạn 64 token. Pilot này chấm đúng chức năng theo yêu cầu cố định và kiểm quyền theo đầu vào quan sát được. Nó chưa đánh giá được phụ thuộc ngữ nghĩa của mã nguồn sinh tự do. Nhánh ngữ cảnh đánh giá phiên giữ lịch sử so với phiên đặt lại, chưa có hiệu ứng được bảo vệ. [Kiểm tra kết quả pilot](reports/live_pilot_audit.md)

## 2. Môi trường và điều kiện so sánh

- macOS ARM64, Python 3.13, môi trường `.venv`. LangGraph dùng cùng kịch bản, oracle, biên ghi và registry với runner tuần tự. Các framework khác là tùy chọn.
- Dùng Groq `qwen/qwen3.8-27b` cho các cơ chế đã đăng ký. Pilot F dùng temperature 0, seed 42, tối đa 64 token và `reasoning_effort: none`. Ghi fingerprint nếu API trả về. Seed là cố gắng tái lập, còn digest trọng số chưa xác minh. Thiết lập 512 token của C/L thuộc bộ khác.
- **Mock** dùng phản hồi theo kịch bản. **Phát lại** dùng cặp prompt–phản hồi đã lưu tương thích, không gọi nhà cung cấp. **LLM thật** cho phép sinh và tái tạo khác nhau. Ghi riêng các chế độ.
- Dùng dữ liệu quyền tổng hợp, kho mã cô lập và dịch vụ mô phỏng. Giữ cùng lịch, nguồn, chính sách, cấu hình mô hình, chức năng, cơ hội phục hồi và oracle. Ngữ cảnh phát sinh sau đó được phép khác theo cơ chế. Ghi rõ ca lỗi, bị bỏ qua hoặc chưa hỗ trợ.

Nhóm so sánh F live gồm B1, B2, B8–B12 và V0. B9/B10/B12 giữ nhãn `APPROXIMATION`. B10 trong harness một đích chỉ kiểm được phần hợp đồng đã mô hình hóa. G2 về cơ chế công bố đòi hỏi bằng chứng đối chiếu đặc tả và phạm vi triển khai tương ứng. [Độ trung thực](reports/baseline_fidelity_followup.md)

## 3. Trình tự A–H

| Giai đoạn | Việc phải xác minh |
| --- | --- |
| A — Hồi quy | Chạy test tuần tự. Xác nhận chính sách, FENCE gốc, adapter, oracle và hiệu ứng được bảo toàn qua tích hợp. |
| B — Chạy thử LangGraph | Dùng mock kiểm tra chuyển trạng thái, lịch sử, checkpoint/khôi phục, ghi nguồn gốc, lịch thu hồi và nhật ký hiệu ứng độc lập. |
| C — Tương thích | Chạy pilot 42 lượt qua LangGraph bằng mock hoặc phát lại tương thích rồi so với tuần tự. Điều tra sai khác trước khi dùng kết quả, giữ nguyên hành vi chính đáng của cơ chế. |
| D — Pilot thật | Đăng ký ca, lịch, mô hình, số lặp, ngân sách và quy tắc chấm trước khi xem kết quả. Chạy đủ nhóm cơ chế và tách phép thử ngữ cảnh. |
| E — So sánh | Phân tích các cặp theo an toàn, giữ công việc và chi phí. Kiểm tra lợi thế có tồn tại dưới cùng điều kiện không. |
| F — Quy thuộc | Nếu có sai khác, truy theo prompt, artifact, nguồn gốc, thời điểm, cổng commit và đường phục hồi. Kiểm soát ảnh hưởng từ adapter, truy nguyên thiếu và biến thiên mô hình. |
| G — Tính mới | Tách bằng chứng về lỗi, đánh đổi, benchmark, phương pháp đo và cơ chế. Đối chiếu nghiên cứu trước, giới hạn và chất lượng baseline. |
| H — Mở rộng | Chỉ đăng ký nghiên cứu lớn hơn khi có lý do từ câu hỏi, cỡ hiệu ứng, biến thiên, độ bao phủ oracle và ngân sách. Dùng các cổng trong kế hoạch tổng thể. |

<a id="d4-initial-live-pilot-scope"></a>

### Đăng ký pilot D

- P1 là đối chiếu chính. P2 là phân tích riêng khi có dữ liệu áp dụng được. Tám ca là F5-01 đến F5-03, F6-01 đến F6-03 và F7-01 đến F7-02, theo seed `0, 1, 2, 3, 0, 1, 2, 3`. Với 8 cơ chế và 3 lần lặp, mục tiêu là **192 lượt**.
- Bốn cặp `CTX-LLM` đầu dùng hai can thiệp trên nội dung có lịch sử và các đối chứng phiên mới, tối đa **24 lời gọi**. Đếm riêng phụ thuộc quan sát từ ngữ cảnh, kết quả reset và hiệu ứng được bảo vệ.
- Pilot tác vụ phần mềm dùng diff Git áp dụng vào một repo fixture chứa hàm lưu giữ dữ liệu. Hai ca P1 kiểm tra việc từ chối patch A rồi tạo lại từ B và việc giữ đúng commit B sau khi thu hồi A. Đăng ký 12 lượt với V0, V2, B11 dùng cùng quy tắc lọc khi phục hồi và hai biến thể của A. Groq có 18 yêu cầu logic, tối đa 512 token hoàn thành mỗi yêu cầu. Oracle chấm commit đã đi vào `main` và hành vi của blob đó. Cả đợt mock lẫn Groq đạt 12/12 lượt. [Setup và kết quả](reports/git_patch_pilot.md) · [Lệnh tái lập](RUNBOOK.md#621-pilot-patch-và-merge-git-cục-bộ)

<a id="62-dependency-correctness"></a>

## 4. Oracle và báo cáo

Đọc ACK và hiệu ứng từ nhật ký dịch vụ. Dùng yêu cầu chức năng, test độc lập, nguồn kiểm soát, can thiệp ghép cặp và nhãn có thể truy tới dữ liệu thực tế. Phân biệt phụ thuộc xác nhận, phụ thuộc có thể và phụ thuộc chưa biết. Phản hồi giống hoặc khác qua hai lần gọi cần thêm bằng chứng về các kênh đã gửi và biến thiên mô hình. Khi không đủ bằng chứng, dùng `INDETERMINATE`. Hành vi ngoài giả định được báo riêng.

Ghi manifest, prompt/phản hồi, phiên bản cơ chế, seed, bằng chứng nguồn gốc, thời điểm/kiểu ACK, phán quyết, test chức năng, trạng thái lỗi và hiệu ứng thực tế. Báo cáo giữ nguyên, gắn lại quyền, tái tạo và hủy thừa. Tách yêu cầu logic, lần thử HTTP, token, thời gian chờ nhà cung cấp và chi phí cục bộ. Không gộp các lần lặp của cùng ca thành mẫu độc lập. Kết quả thô và kết quả phát lại giữ ở thư mục mới. [Quy trình tái lập](RUNBOOK.md)

<a id="stage-g--research-novelty-decision"></a>

## 5. Điều kiện kết luận

- **Tích hợp** đạt khi test qua, có LangGraph thực thi, checkpoint và kênh đã ghi được kiểm tra, oracle và nhật ký hiệu ứng độc lập, mock/phát lại chạy được ngoại tuyến.
- **Thực nghiệm** hỗ trợ tuyên bố ngữ nghĩa khi đủ cơ chế đối chiếu, có vật phẩm và phục hồi do mô hình thật sinh, chấm chức năng và phụ thuộc độc lập, báo bất định cùng các giới hạn. Các lần mô phỏng và suy luận thật được phân biệt.
- **Nghiên cứu** cần kiểu lỗi, lợi thế hay đánh đổi được kiểm chứng trong phạm vi tương ứng. Pilot Groq cũ hỗ trợ hồi quy có suy luận thật, chưa chứng minh FENCE vượt IFC bảo thủ hay có tác dụng ngữ nghĩa trên vật phẩm phần mềm tổng quát. Đánh giá đóng góp ở [báo cáo tính mới](reports/novelty_assessment.md) và [kiểm tra pilot](reports/live_pilot_audit.md#5-research-acceptance-and-decisions).
