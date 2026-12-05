# Kiểm tra pilot Groq F5–F7 sau khi chạy

**Kết luận của pilot 29/11/2026.** Đạt mục tiêu tích hợp, suy luận thật và hồi quy trên tác vụ sổ phát hành tổng hợp. Kết quả mô phỏng khớp từng lượt tương ứng. Bằng chứng này chưa thiết lập ưu thế của FENCE hoặc kiểu lỗi mới trong tác vụ phần mềm. Nghiên cứu khả thi trên vật phẩm phần mềm thật giữ `CONDITIONAL GO`. Mở rộng quy mô từ riêng pilot này `NO-GO`.

## 1. Bộ đã kiểm chứng

8 ca F5–F7 P1, một lịch mỗi ca, 8 cơ chế và 3 lần lặp tạo 192 lượt. Đối chiếu 26 hash nguồn, 32 hàng số liệu, 192 bản ghi thô và 33 dòng CSV tính cả tiêu đề. Tất cả 192 vết ghi việc mở lại checkpoint SQLite và ACK hợp lệ theo hợp đồng cục bộ của từng cơ chế. Cả 327 hiệu ứng đúng chức năng. Journal có **528 phản hồi thành công**, **732 lần thử HTTP**, **204 lỗi 429 phục hồi được** và 0 lỗi suy luận cuối. API trả về cùng ID Qwen, có 7 fingerprint và chưa xác minh digest trọng số. [Manifest](../results/groq-label-v2.7WbM2A/raw/live-p1.manifest.json) · [Dữ liệu thô](../results/groq-label-v2.7WbM2A/raw/live-p1.jsonl) · [Chỉ số](../results/groq-label-v2.7WbM2A/processed/metrics.csv) · [Journal](../results/groq-label-v2.7WbM2A/traces/live-p1/model_requests.jsonl)

| Cơ chế (24 lượt mỗi loại) | Lượt vi phạm theo đầu vào quan sát | Đơn vị hợp lệ / 39 | Giữ nguyên / tái tạo | Lượt đọc phục hồi | Phản hồi phục hồi | Token phục hồi | Lần thử HTTP |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B1 | 21 | 27 | 27 / 0 | 0 | 0 | 0 | 75 |
| B8 | 18 | 27 | 27 / 0 | 0 | 0 | 0 | 78 |
| B2 | 0 | 39 | 0 / 39 | 45 | 39 | 3.153 | 135 |
| V0, B11 (mỗi cơ chế) | 0 | 39 | 27 / 12 | 18 | 12 | 990 | 96 |
| B9, B10, B12 (mỗi cơ chế) | 0 | 39 | 36 / 3 | 3 | 3 | 243 | 84 |

Giữ nguyên có tính gắn lại quyền cho cùng hiệu ứng. Token phục hồi gồm vào và ra ở yêu cầu phục hồi, ngoài chi phí chuẩn bị bằng chứng trước thu hồi. Mỗi cơ chế có chín phản hồi tạo bằng chứng thay thế trước thu hồi ở F6. Các số đo chưa bao gồm chi phí chuẩn bị bằng chứng thực tế, xác minh chứng nhận hoặc thông lượng. Ba lần lặp của cùng ca có liên hệ với nhau.

## 2. Mô hình đã sinh gì, oracle đã chấm gì

- **Sinh dữ liệu.** 528 lời gọi dùng một chỉ dẫn cố định và một nhãn với một hoặc hai số nguyên. Có chín chuỗi thông điệp và chín phản hồi khác nhau, chẳng hạn `report:20`. Mọi phản hồi dài năm token và 6–13 ký tự, nằm xa giới hạn 64 token. Bộ này tạo giá trị sổ phát hành, không chỉnh sửa repo. [Luồng tạo dữ liệu](../benchmark/live/workflow.py#L32)
- **Vật mang.** 1.080 sự kiện chuẩn bị có 624 cạnh cha trực tiếp. Mỗi cặp giữ nguyên byte hiệu ứng khi đổi nhãn vật mang. Checkpoint được mở lại trong cùng tiến trình với monitor và đích. Điều đó kiểm được trạng thái graph và vật phẩm đã lưu. [Lịch vòng đời](../benchmark/scheduler/__init__.py#L179)
- **Phục hồi và chức năng.** Bộ ca đăng ký dữ liệu đọc, nguồn thay thế, đường tái tạo và kết quả đích. Cả 72 phản hồi phục hồi thật khớp câu trả lời của tác vụ. Oracle chấm trường hiệu ứng dự kiến độc lập, điều kiện quyền và ghi trùng. Khả năng build, test và phục hồi chức năng từng phần của patch nằm ngoài tác vụ. [Manifest ca](../benchmark/scenarios/__init__.py#L56) · [Oracle](../benchmark/oracle/__init__.py#L186)
- **Ngữ nghĩa.** Runner chấm `OBSERVED_INPUT_CONTRACT`, ghi 153 `AUTHORIZED` và 39 `POST_ACK_VIOLATION` theo hợp đồng đầu vào. Các trường vi phạm ngữ nghĩa đặt `null` và cả 192 lượt có phụ thuộc ngữ nghĩa chưa giải được. Giá trị bất định bằng 0 ở một số nhóm CSV dùng cột phán quyết đầu vào. [Phạm vi runner](../benchmark/runner/__init__.py#L140) · [Mẫu số](../benchmark/metrics/aggregate.py#L15)

Mock và phát lại ngoại tuyến khớp cả 192 lượt ở lịch, hiệu ứng, quyết định, ACK, bảo toàn và số đọc nguồn. Cả 528 văn bản phản hồi khớp. Thử sửa bản sao của journal cho thấy một phục hồi V0 sai giá trị tạo `RECOVERY_FAILURE` và chỉ giữ 1/2 công việc. Đổi giá trị chứng cứ thay thế B10 làm mất gắn lại chính xác, còn câu trả lời phục hồi riêng cho phép giữ 2/2. Các đối chứng được chấm riêng. Ở bộ prompt-v1 trước đó, 327 hiệu ứng sai chức năng do mô hình xuất từ `LABEL` theo nghĩa đen. [Nhật ký kiểm tra prompt](../PROGRESS.md#paced-groq-live-pilot-and-release-prompt-audit)

## 3. Vì sao các nhóm khác nhau

**V0 và B11** lấy hợp nhãn của đọc và cha trên cùng đồ thị. Với một nguồn có epoch đơn điệu, cùng chính sách và quyền trực tiếp, kiểm biên epoch của V0 và kiểm tập đã thu hồi của B11 cho cùng quyết định. Cả hai gọi cùng đường phát lại ở harness. Tất cả 24 cặp bằng nhau về quyết định, hiệu ứng, giữ/tái tạo, lượt đọc, lần thử và token. Phân vùng, nhiều bên ghi, độ mịn nhãn khác và thử lại hậu duệ sau cách ly vẫn chưa được kiểm tra. [Phân tích runner xác định](benchmark_followup.md#why-fence-ties-conservative-ifc)

**F6** cung cấp sẵn bằng chứng độc lập cho cùng hiệu ứng. Paper 2 v1 Định lý 12 cho phép gắn lại quyền nguyên tử. FENCE gốc kiểm tập nhãn đã ghi rồi tái dẫn xuất nếu nhãn lỗi thời. B9 kiểm toàn bộ chứng cứ ở lần commit, B10 dùng chứng nhận quiescence kiểu một đích, B12 kiểm nguồn và epoch theo cấu hình phát hành trực tuyến. Ba adapter vẫn là `APPROXIMATION`. Bộ này chưa đo bảo lưu có hạn, quiescence phân tán, hạn mức người nhận hoặc chế độ ngoại tuyến. B11 chỉ đại diện cho cách hợp nhãn bảo thủ và tái tạo ở cấp vật phẩm. [Độ trung thực v3](baseline_fidelity_followup.md#third-local-profiles)

## 4. Phép thử giữ ngữ cảnh

Đã chấm lại 24 yêu cầu của bốn cặp Groq. Can thiệp thay riêng dấu nguồn tổng hợp. Phiên giữ lịch sử trả đúng dấu từng thế giới, còn cả tám phiên mới trả `NONE`. Cả tám phản hồi gieo lịch sử trả `ACK`. Không có hiệu ứng được bảo vệ. Bằng chứng áp dụng cho ảnh hưởng của lịch sử được đưa vào yêu cầu và nằm ngoài Giả định 5 của FENCE gốc. Phép thử không thực hiện thu hồi quyền thật hay xóa thông tin đã học. Mục tiêu gốc 30 probe vẫn tách riêng. [Đầu vào](../results/followup/llm_inputs.json) · [Điểm](../results/groq-live.SdlGbs/traces/context-pilot/context_score.json)

Runner đã chọn riêng `CTX-LLM-05/06` với `--context-case`. Lượt Groq trên Mac hoàn tất **12/12 yêu cầu**, với **2/2 cặp có ảnh hưởng của lịch sử quan sát được** và **4/4 lượt reset trả `NONE`**. Đã kiểm tra hash yêu cầu và chấm lại từ prompt cùng phản hồi thô. Tổng cộng hai bộ Groq có đủ 6 cặp và 36 phản hồi. [Điểm Groq](../results/phase10-ctx-extension-groq.VcgAYK/traces/ctx-05-06/context_score.json) · [Điểm mock](../results/phase10-context-extension-mock-20261204/traces/ctx-05-06/context_score.json)

<a id="5-research-acceptance-and-decisions"></a>

## 5. Quyết định và hướng kiểm chứng

- **GO** cho hồi quy LangGraph/Groq và phép thử phụ thuộc lịch sử trên bốn cặp đã quan sát. Gắn lại quyền trong F6 là đối chứng hữu ích và phù hợp với đặc tả đã công bố.
- **NO-GO** cho tuyên bố V0 vượt B11 hoặc phát hiện phương pháp mới từ bộ này. B9/B10/B12 có cùng bảo toàn và ít token phục hồi hơn. Giữ giới hạn độ trung thực khi diễn giải.
- **INCONCLUSIVE** cho an toàn ngữ nghĩa, chức năng patch, biến đổi liên vật phẩm, tính tổng quát của ngữ cảnh và khả năng mở rộng. Benchmark có bằng chứng tái lập trong phạm vi đã đăng ký.
- Nếu đặt câu hỏi về patch, đăng ký nghiên cứu nhỏ riêng. Cho mô hình tạo diff trên worktree cô lập và dùng ít nhất một vật phẩm trung gian. Kiểm diff bằng test hành vi đóng băng, can thiệp nguồn ghép cặp, bằng chứng độc lập cho đúng hiệu ứng, trường hợp hiệu ứng khác và trường hợp chưa biết. Đo chi phí chuẩn bị bằng chứng, ghi ngưỡng token và lý do dừng để tách cắt ngắn. [Kế hoạch LLM](../LIVE_LLM_EVALUATION_PLAN.md) · [Đóng góp](novelty_assessment.md) · [Hồi quy hình thức](property_separation.md)

## Tái lập đối chứng

Chạy mock và phát lại vào thư mục mới theo [runbook](../RUNBOOK.md). Dùng journal `results/groq-label-v2.7WbM2A/traces/live-p1/model_requests.jsonl` cho `--replay-file`. So `ledger`, `oracle` và `mechanism_events`. Trường `violation` của mock tương ứng `observed_input_policy_violation` của live.

Kiểm tra hồ sơ ngày 01/12/2026 phát lại đủ 192 lượt bằng journal đã lưu và khớp ledger, oracle, quyết định cơ chế cùng các chỉ số bảo toàn và phục hồi. Phát lại dùng phản hồi Groq đã ghi, với 0 lần gọi API. Checkout hiện khớp 20/26 hash nguồn của manifest live lịch sử. Kết quả xác nhận khả năng tái lập các phán quyết đã kiểm qua bản ghi, và manifest ghi phiên bản nguồn lúc thu thập dữ liệu.

<a id="local-live-evaluation-readiness"></a>

### Hồi quy LangGraph và các batch trước khi sửa prompt

- **Hồi quy ngoại tuyến.** Khớp từng byte 1.344 bản ghi thô và vết chạy tuần tự v1/v3 trên P1/P2. Sau khi cài LangGraph 1.0.4 và SQLite checkpointer 3.0.1 trong `.venv`, 40 lượt smoke, 336 lượt tương thích P1 và phép phát lại F6-02 khớp runner tuần tự. [Kết quả tương thích](../results/langgraph.bmIboP/traces/compat-p1/compatibility.json)
- **Groq trước khi sửa prompt.** Đợt P1 đầu nhận 123 phản hồi qua 671 lần thử và gặp 548 lỗi 429; chỉ ba lượt hoàn toàn không gặp lỗi suy luận. Đợt giãn nhịp nhận 528 phản hồi qua 538 lần thử, khôi phục cả 10 lỗi 429. Prompt v2 sau đó vượt smoke F6-02 với 12 lời gọi và bảo toàn 6/6 đơn vị qua ba lượt FENCE. [P1 ban đầu](../results/groq-live.SdlGbs/processed/metrics.csv) · [P1 sau giãn nhịp](../results/groq-paced.VmkYyK/processed/metrics.csv) · [Smoke prompt v2](../results/groq-label-v2.7WbM2A/raw/label-check.jsonl)
