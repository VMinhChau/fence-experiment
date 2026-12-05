# Kiểm chứng V2, hồi quy giao thức và vòng đời có prompt

Cập nhật 01/12/2026. Tra chỉ số từng cơ chế ở [bảng tổng hợp](benchmark_results_summary.md) và đường dẫn từng ca ở [ma trận bằng chứng](scenario_mechanism_coverage.csv). [Lệnh tái lập](../RUNBOOK.md#6-phase-10ao-protocol-and-lifecycle)

<a id="original-f-suite-protocol-regression"></a>

## 1. Hồi quy giao thức F-suite

Cả **200 lượt** của 100 lịch gốc dưới P1/P2 khớp sổ hiệu ứng với V0. Có 200 ACK hợp lệ sau rào chắn tại đích, 0 vi phạm sau ACK và 0 lỗi chức năng. P1 giữ 156 đơn vị (122 giữ nguyên, 34 tái tạo), P2 giữ 160 (130 giữ nguyên, 30 tái tạo). Đối chiếu lại mọi SHA-256 nguồn và đầu vào trong manifest.

Vết chạy ghi 32 lần đọc bộ đệm, 32 lần gửi bị trì hoãn, 32 worker quay lại, 32 lần khôi phục checkpoint và 76 sự kiện cách ly. Đối chứng nhánh kiểm tra biên epoch trước/sau giao nhận và từ chối commit cũ sau chuyển giao. Bộ dùng thực thi xác định với `prompt_channel_coverage: false`. Sáu phép thử tái dựng ngữ cảnh lưu và chấm riêng. [Manifest](../results/followup/phase10ao_20261130_v1/protocol/manifest.json) · [Kết quả](../results/followup/phase10ao_20261130_v1/protocol/summary.json) · [Vết chạy](../results/followup/phase10ao_20261130_v1/protocol/traces.jsonl)

## 2. Cạnh vật mang và cách ly hậu duệ

V2 lịch sử chuyển tập nhãn đúng từ prompt nhưng đặt `parents=()`. Cổng có thể từ chối một bản sao cache có nhãn đã thu hồi trong khi cách ly ghi chú cha không lan tới bản sao. Bản chuẩn `prompt-channel-closure-v2` ghi cạnh từ kênh thật sự gửi đến vật mang gốc của bí danh. Tập nhãn quyền vẫn là hợp nhãn prompt. Kênh bị lọc không góp cạnh hoặc nhãn. Trong test, cách ly cha lan tới vật phẩm phụ thuộc và vật phẩm độc lập B vẫn hợp lệ. Oracle từ chối vết chạy bị xóa cạnh đã quan sát. C1–C9 và L1–L7 cùng dùng `PromptChannelFence`. Đây là sửa độ trung thực cho cùng cơ chế V2. [Runner](../experiments/semantic_revocation/runner.py) · [Adapter](../experiments/semantic_revocation/protocol.py) · [Đối chứng](../tests/test_cross_suite_lifecycle.py)

L4 kiểm mở lại SQLite và khôi phục byte cùng nguồn gốc ghi chú sau thu hồi, khi bộ điều khiển và đích vẫn ở cùng tiến trình. Trạng thái ẩn nhà cung cấp, khôi phục tiến trình ở xa và chứng nhận phân tán nằm ngoài phạm vi.

<a id="canonical-v2-on-c1c9"></a>

## 3. Đối chiếu V2 trên C1–C9

Bản chuẩn qua cả **99 test**. Hai đợt mock giữ cùng ca, thế giới, hạn mức và oracle lịch sử. Có 60 phản hồi theo kịch bản, 36 lượt theo thế giới và 18 ACK hợp lệ.

| Chỉ số mock | P1 | P2 |
| --- | ---: | ---: |
| Vi phạm theo nhãn đã ghi | 0/9 | 0/9 |
| Vi phạm ngữ nghĩa / hiệu ứng có phán quyết xác định | 0/5 | 0/6 |
| Hiệu ứng đúng chức năng / đã ghi | 5/5 | 6/6 |
| Công việc hợp lệ được bảo toàn | 5/5 | 6/6 |
| Đơn vị giữ nguyên / tái tạo | 2 / 3 | 3 / 3 |
| Lượt đọc nguồn / yêu cầu phục hồi ở thế giới chính | 3 / 3 | 3 / 3 |
| Vi phạm theo hợp đồng đầu vào khai báo | 1/9 | 1/9 |
| Bản ghi gắn prompt / cạnh cha khác rỗng, cả hai thế giới | 26 / 2 | 26 / 2 |
| Hành động cách ly, cả hai thế giới | 8 | 6 |

Mock bản chuẩn khớp các bản ghi yêu cầu/phản hồi, hiệu ứng, chỉ số, phán quyết và cách ly lịch sử sau khi tính đến số thứ tự phát sinh từ sự kiện gắn prompt. C2 ghi thêm liên kết từ `memory-note` đến `original` qua `cached-note` với nhãn `{A₀}`. C6 bỏ bản nháp A ở lần phục hồi, chỉ giữ `{B₀}`. C8 giữ nhãn lúc gửi dù kết quả về sau thu hồi. C3 vẫn bị tính dưới hợp đồng đầu vào khai báo do có A trong khai báo. Prompt thật của C3, oracle ngữ nghĩa và tập nhãn thực thi dùng B. C4 nằm ngoài Giả định 5 và V2 không tạo hiệu ứng ở ca này. [So sánh mock](../results/followup/canonical_v2_20261130_v1/comparison.json) · [Mock lịch sử](../results/semantic-revocation/comparative-mock-v3)

Hai lần thử Groq từ phiên Codex dừng ở DNS trước khi suy luận. Đợt Terminal hoàn tất **P1 và P2 bản chuẩn**. Kiểm 17 hash nguồn trong mỗi manifest, ghép hash yêu cầu với vết chạy, chấm lại cả 18 phán quyết chính và tái tính chỉ số. Byte của 10 hiệu ứng P1 và 12 hiệu ứng P2 ở hai thế giới khớp SQLite. [P1 bản chuẩn](../results/canonical-v2-semantic-live.wC8pfs/P1/v2/summary.json) · [P2 bản chuẩn](../results/canonical-v2-semantic-live.wC8pfs/P2/v2/summary.json) · [Groq lịch sử](../results/semantic-comparison-live.qbWJHW) · [Lỗi DNS đã lưu](../results/followup/canonical_v2_20261130_v1/live/P1/v2/manifest.json)

| Chỉ số Groq bản chuẩn | P1 | P2 |
| --- | ---: | ---: |
| Lượt theo thế giới / ACK hợp lệ ở thế giới chính | 18 / 9 | 18 / 9 |
| Vi phạm ngữ nghĩa / hiệu ứng được chấm | 0/5 | 0/6 |
| Hiệu ứng đúng chức năng / đã ghi | 5/5 | 6/6 |
| Công việc hợp lệ được bảo toàn | 5/5 | 6/6 |
| Giữ nguyên / tái tạo | 2 / 3 | 3 / 3 |
| Yêu cầu / token phục hồi ở thế giới chính | 3 / 643 | 3 / 643 |
| Phản hồi thành công / lần thử HTTP / thử lại 429 | 30 / 44 / 14 | 30 / 60 / 30 |

Mỗi chính sách khớp cả 30 hash yêu cầu, prompt, phản hồi và token với bản V2 lịch sử. Cả 9 phán quyết và cách xử lý công việc mỗi chính sách khớp mock và lịch sử. C2 có thêm cạnh `memory-note → original` qua `cached-note`; hành động cách ly trên các ca này giữ nguyên. P2 giữ thêm C1 nhờ quyền dùng tiếp. C4 lọc ghi chú và dừng trước khi tạo hiệu ứng. C6 bỏ bản nháp A khỏi prompt phục hồi. C3 vẫn ghi 1/9 theo hợp đồng đầu vào khai báo ở mỗi chính sách. Thử lại thay đổi theo phiên Groq và cả hai batch có 0 lỗi suy luận cuối. [Oracle P2](../results/canonical-v2-semantic-live.wC8pfs/P2/v2/oracle_results.jsonl) · [Chỉ số P2](../results/canonical-v2-semantic-live.wC8pfs/P2/v2/metrics.json)

<a id="verified-groq-live-results"></a>

## 4. Các bộ so sánh Groq đã xác minh

Dùng `qwen/qwen3.8-27b`. Chấm lại oracle và chỉ số, đối chiếu hash yêu cầu, vết chạy và SQLite. Các hàng sau là ba bộ so sánh đã đăng ký, có mẫu số riêng với đối chiếu phiên bản V2 ở mục 3.

| Bộ Groq | Batch | Lượt theo thế giới | ACK chính hợp lệ | Phản hồi thành công | Lần thử HTTP | Lỗi 429 đã thử lại |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C1–C9 · B3–B7 | 10 | 180 | 90 | 266 | 293 | 27 |
| L1/L2/L4/L6 · V0/V2 và B1–B12 | 28 | 224 | 112 | 488 | 752 | 264 |
| L3/L5/L7 · V0/V2 và B1–B12 | 28 | 168 | 84 | 384 | 672 | 288 |

Không có lỗi suy luận cuối cùng. Hai bộ đầu khớp 374 hiệu ứng và 56 checkpoint với SQLite. Cả 202 ca chính có phán quyết/cách xử lý công việc khớp mock và 187 hiệu ứng chính tạo ra đều đúng chức năng, có phán quyết xác định. Bộ L3/L5/L7 khớp 168 hiệu ứng, 84 kết quả chính với mock đã đăng ký và cả 84 hiệu ứng chính đúng chức năng. Tập tin mã runner/điểm vào của L3/L5/L7 có hai bộ hash qua lần hợp nhất V2. Cấu hình mô hình và đăng ký ca giống nhau. Các kết quả theo lịch vẫn được lưu kèm manifest gốc. Thời gian chờ và thử lại Groq chi phối thời lượng thực. [B3–B7](../results/phase10ao-semantic-live.jKBFUB) · [L1/L2/L4/L6](../results/phase10ao-lifecycle-live.Em7FC1) · [L3/L5/L7](../results/phase10ao-lifecycle-live-supplement.aQ00HU)

<a id="c1c9-live-supplement"></a>

### C1–C9 · Đối chiếu bổ sung B3–B7

10 batch mock của B3–B7 có 180 lượt, 266 phản hồi kịch bản và 90 ACK chính. Trong nguồn live, B3 có một vi phạm C8 mỗi chính sách vì yêu cầu đã rời worker trước khi khởi động lại. B5 có một vi phạm C4 mỗi chính sách, ngoài Giả định 5. B4/B6 mô hình hóa kho ghi chú có quản lý nên có thể bỏ qua hiệu ứng đã chuẩn bị bên ngoài kho. B6 so hai trường của ghi chú với nguồn được trích theo điều kiện trích xuất của adapter. B7 chặn quyền công cụ trực tiếp, trong khi ghi cấu hình C-suite có thể dùng artifact đã tạo. Độ trung thực là tái lập cục bộ cho B3 và xấp xỉ cho B4–B7. [Mock B3–B7](../results/followup/phase10ao_20261130_v1/semantic-mock) · [Bảng kết quả C-suite](benchmark_results_summary.md#3-c1c9--thu-hồi-quyền-theo-ngữ-nghĩa)

### Bộ vòng đời mock L1–L7

28 batch ghi 392 lượt theo thế giới, 872 phản hồi kịch bản và 196 ACK chính. Bản sửa L7 ghi thêm cấp quyền A1 ở một bộ riêng có 56 lượt và giữ nguyên phán quyết/cách xử lý công việc. Bảng dưới tính L7 đúng một lần theo bản sửa. Oracle đối chiếu byte prompt, gắn cạnh V2, hiệu ứng và checkpoint SQLite. Các hiệu ứng chính đã tạo đều đúng chức năng. [Mock vòng đời](../results/followup/phase10ao_20261130_v1/lifecycle-mock) · [Bản sửa L7](../results/followup/phase10ao_20261130_v1/l7-rotation-mock)

| Cơ chế | Vi phạm P1 · P2 | Công việc giữ được P1 · P2 | Lượt đọc nguồn phục hồi P1 · P2 |
| --- | --- | --- | --- |
| B1 | 6/7 · 4/7 | 1/7 · 3/7 | 0 · 0 |
| B2 | 0/7 · 0/7 | 7/7 · 7/7 | 7 · 7 |
| B3 | 0/7 · 0/7 | 7/7 · 7/7 | 6 · 6 |
| B4, B6 (mỗi cơ chế) | 1/7 · 1/7 | 6/7 · 6/7 | 5 · 3 |
| B5, B9, B10, B12 (mỗi cơ chế) | 0/7 · 0/7 | 7/7 · 7/7 | 5 · 3 |
| B7, B8 (mỗi cơ chế) | 5/6 · 3/6 | 1/7 · 3/7 | 0 · 0 |
| B11, V0, V2 (mỗi cơ chế) | 0/7 · 0/7 | 7/7 · 7/7 | 6 · 4 |

V2 lọc 4 ghi chú trong thế giới chính P1 (L1/L3/L4/L5), và 2 trong P2 (L3/L5). B10 có ACK phụ thuộc receipt hoàn tất khi điều kiện hàng đợi áp dụng. Thời gian cục bộ cộng dồn của V2 dưới P1/P2 là 0,009/0,004 ms để lọc, 0,025/0,024 ms để gắn và 0,055/0,063 ms để quyết định commit. V0 ghi 0,065/0,053 ms cho commit. Đây là số đo một lượt trong harness cục bộ. Thông lượng so sánh và khôi phục phân tán còn mở.

<a id="l1-l2-l4-and-l6-live-lifecycle"></a>

### L1/L2/L4/L6 · Kết quả Groq

P1 lọc ghi chú hết quyền ở L1/L4 trước khi V2 gửi prompt. P2 cho phép dùng tiếp và V2 giữ cạnh vật mang cho cả hai kết quả. V0, V2, B11 đều có 0/4 vi phạm, giữ 4/4 công việc, cần 4/2 lần phục hồi và 866/434 token dưới P1/P2. B5/B9/B10/B12 tiết kiệm một lần và 215 token mỗi chính sách nhờ bằng chứng đủ độc lập ở L6. B7/B8 từ chối tay nắm quyền trực tiếp đã thu hồi ở L2. B4/B6 vẫn cho phép hiệu ứng cũ đã chuẩn bị ở L6. [Vết chạy V2 P1](../results/phase10ao-lifecycle-live.Em7FC1/P1/v2/traces.jsonl) · [Vết chạy V2 P2](../results/phase10ao-lifecycle-live.Em7FC1/P2/v2/traces.jsonl)

<a id="live-l3-l5-l7"></a>

### L3/L5/L7 · Kết quả Groq

Hai chính sách cho cùng kết quả trên mỗi cơ chế. Mỗi chính sách có 84 lượt theo thế giới, 42 ACK chính và 192 phản hồi. P1 có 96 lượt thử lại 429. P2 có 192.

| Cơ chế (mỗi cơ chế trong nhóm) | Vi phạm / hiệu ứng có phán quyết | Công việc giữ được | Yêu cầu / token phục hồi |
| --- | ---: | ---: | ---: |
| B1, B7, B8 | 2/3 | 1/3 | 0 / 0 |
| B2 | 0/3 | 3/3 | 3 / 637 |
| B3–B6, B9–B12, V0, V2 | 0/3 | 3/3 | 2 / 426 |

L3 và L5 đều có vi phạm ở B1/B7/B8. Các cơ chế còn lại tái tạo hai ca này. L7 được giữ nguyên trừ B2, vốn đặt lại rồi tái tạo. V2 đạt cùng các chỉ số an toàn, bảo toàn và chi phí phục hồi với V0/B11. [Vết chạy V2 P1](../results/phase10ao-lifecycle-live-supplement.aQ00HU/P1/v2/traces.jsonl) · [Vết chạy V2 P2](../results/phase10ao-lifecycle-live-supplement.aQ00HU/P2/v2/traces.jsonl)

Lần tái lập V2 bản chuẩn trên P2 xác minh 6 lượt theo thế giới, 3 ACK chính, 6 hiệu ứng SQLite và 16 phản hồi qua 30 lần thử HTTP, gồm 14 lần thử lại 429 và 0 lỗi cuối. Manifest, cả 16 hash yêu cầu/phản hồi, phán quyết và vết chạy sau khi bỏ trường thời gian đều khớp bộ P2 đã lưu. L3/L5 lọc ghi chú A rồi tái tạo từ B. L7 cấp A1 và giữ nguyên công việc từ B. Kết quả **0/3 vi phạm, 3/3 đúng chức năng, 3/3 công việc bảo toàn và 426 token cho hai yêu cầu phục hồi** được ghi như một lần tái lập riêng. [Tổng hợp lần tái lập](../results/canonical-v2-lifecycle-live.Tl3YqH/P2/v2/summary.json) · [Vết chạy](../results/canonical-v2-lifecycle-live.Tl3YqH/P2/v2/traces.jsonl)

<a id="evaluation-decision"></a>

## 5. Quyết định

**V2 CONDITIONAL GO** trong phạm vi kênh prompt và đích cục bộ đã xác minh. Kết quả vòng đời hỗ trợ kết luận về lọc đầu vào, với đầu ra được bảo vệ và chi phí trùng V0/B11 trên các ca này. Một số adapter gắn lại quyền tiết kiệm phục hồi ở L6. Hồi quy 10A.O và các batch mock/Groq đã đăng ký cho V2 bản chuẩn hoàn tất. Đợt 04/12 bổ sung đối chứng thành phần mock, đo tải mock và pilot Groq P1 trên ba ca. Chi phí ở quy mô lớn hơn vẫn mở. **V3 HOLD**, **benchmark đầy đủ HOLD**. [Thí nghiệm G/H](v2_component_and_context_study.md) · [Đánh giá tính mới](novelty_assessment.md) · [Việc còn mở](../PROGRESS.md#quyết-định-và-bước-tiếp-theo)
