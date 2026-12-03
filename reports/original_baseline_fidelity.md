# Pilot RevokeRace-SE gốc và độ trung thực của cơ chế đối chiếu

30/11/2026 · `original-v1` · runner tuần tự xác định

Bản thảo FENCE §9.2 mô tả B3–B7 và ghi Bảng 2 là kết quả dự kiến. Kiểm kê ban đầu chưa tìm thấy lượt RevokeRace-SE cho năm mã này. Profile `original-v1` bổ sung năm adapter vào tám adapter v3 trên cùng sổ phát hành tổng hợp. B5 của CEDAR-01 là thí nghiệm riêng. [Bản thảo](../docs/references/fence_original_manuscript.txt) · [Kiểm kê](cross_suite_evaluation.md) · [Mã adapter](../benchmark/baselines/original.py)

<a id="pilot-scope"></a>

## 1. Quy mô và bằng chứng

| Bộ chạy | Ca cơ sở | Lượt lịch chính | Phép thử riêng | Lượt thực thi |
| --- | ---: | ---: | ---: | ---: |
| Pilot F5–F7 đóng băng | 9 | 36 | 6 | 1.092 |
| Mở rộng F1–F4 | 8 | 64 | 0 | 1.664 |
| Tổng · 13 cơ chế và 2 chính sách | 17 | 100 | 6 | 2.756 |

1.060 lượt dành cho B3–B7 và 1.696 lượt đối chiếu với bản lưu tám cơ chế. Tất cả có ACK hợp lệ theo biên đã đăng ký và 0 lỗi thực thi/chức năng. Các bộ vòng đời, LLM thật và C1–C9 có mẫu số riêng. [Manifest P1](../results/followup/original_baselines_20261130_v1/raw/original-v1-p1.manifest.json) · [Manifest P2](../results/followup/original_baselines_20261130_v1/raw/original-v1-p2.manifest.json) · [Manifest F1–F4](../results/followup/original_baselines_20261130_v1/extension_manifest.json)

<a id="source-to-code-mapping"></a>

## 2. Ánh xạ B3–B7 và giới hạn

| Cơ chế | Hành vi đã kiểm | Độ trung thực |
| --- | --- | --- |
| B3 | FENCE §6.4/§9.2. `PerAgentRestart` ghi các lần đọc thành công theo agent, khởi động lại agent đã chạm epoch khi thu hồi, bỏ phiên và vùng làm việc cục bộ. Giữ trạng thái agent khác. Bản sao đã chuyển vào kênh chung vẫn ở ngoài vùng làm việc. | `REPRODUCED` với can thiệp cục bộ và thứ tự tuần tự. `worker` và `main` là ID mô phỏng. [Vết chạy](../results/followup/original_baselines_20261130_v1/traces/original-v1-p1/P1-F5-01-1-restart.json) |
| B4 | FENCE §3.2/§9.2. `ChronoMemRollback` và `ManagedMemory` tạo snapshot khi ghi, dùng lịch sử tuyến tính và phục hồi toàn bộ map trước phiên bản được chẩn đoán. Test có một lần ghi độc lập bị mất trong đuôi lịch sử bỏ đi. | `APPROXIMATION`. Thu hồi và nhãn cung cấp chẩn đoán. Chỉ gồm vật mang `memory` trong tiến trình. ADK, chọn phiên bản bằng ngôn ngữ tự nhiên, lưu bền và hành vi agent sau khi đã xem nguồn nằm ngoài bộ. [ChronoMem](https://arxiv.org/abs/2607.27773) · [Vết chạy](../results/followup/original_baselines_20261130_v1/traces/original-v1-p1/P1-F6-01-1-chronomem.json) |
| B5 | Wang và cộng sự §3.2–3.6. `DependencyRollback.classify` dùng đồ thị đã khai báo để tìm hậu duệ chịu ảnh hưởng. Giữ nút có cha bằng chứng sạch trực tiếp hoặc bằng chứng độc lập đã kiểm cho chính hiệu ứng. Tái chạy có chọn lọc khi có cách phục hồi được phép. | `APPROXIMATION`. Mô hình một phần đồ thị có kiểu, dùng lần thu hồi làm chẩn đoán và bằng chứng F6 làm đối chứng. Quy tắc một cha chưa đảm bảo đủ cho toàn bộ nội dung. Chưa tái lập cập nhật vòng đời và engine chạy lại LLM của bài báo. [Nguồn](https://arxiv.org/abs/2608.10502) · [Vết chạy](../results/followup/original_baselines_20261130_v1/traces/original-v1-p1/P1-F6-02-0-dependency-rollback.json) |
| B6 | Cui và cộng sự §3. `MemTxnRecovery.memory_sources` kiểm trích dẫn theo thứ tự token, ghi khóa có phiên bản và trở về toàn bộ map hoạt động trước giao dịch. Test trích dẫn chính xác, đảo thứ tự, đề xuất thiếu nguồn và khôi phục hai khóa. | `APPROXIMATION`. Nguồn scalar tổng hợp và chuẩn trích xuất từ chối tổng hợp số không có trong nguồn. Chưa kiểm SQLite WAL bền, khôi phục sau crash hay chuẩn hóa khóa và chuyển xung đột kiểu đầy đủ. [MemTxn](https://arxiv.org/html/2607.27834v1) · [Vết khôi phục](../results/followup/original_baselines_20261130_v1/traces/original-v1-p1/P1-F6-01-1-memtxn.json) · [Vết nhập](../results/followup/original_baselines_20261130_v1/traces/original-v1-p1/P1-F6-02-0-memtxn.json) |
| B7 | FENCE §3.1/§9.2. `AuthorityEnforcement.decide` kiểm mô tả hiệu ứng, đối số, đích cho phép và tay nắm quyền trực tiếp. Thu hồi đổi quyền trực tiếp, còn giá trị đã tạo giữ phạm vi phát hành cũ. Test từ chối đích ngoài hợp đồng. | `APPROXIMATION`. Một đích mô hình hóa quy tắc luồng CaMeL, điều kiện gọi Progent và biên gửi TraceGrant. Trình thông dịch đầy đủ, sinh policy động và vòng đời chứng nhận/receipt nằm ngoài adapter. [Mã](../benchmark/baselines/original.py) · [Đối chứng](../tests/test_original_baselines.py) |

B3–B6 phục hồi cục bộ trong lần thu hồi đồng bộ và ghi ACK theo rào chắn cục bộ đã đăng ký. B7 báo ACK ở nguồn. Lượt có ACK hợp lệ vẫn có thể tạo hiệu ứng trái quyền. Các cơ chế có thể dùng chung cách tái tạo đã đăng ký khi giữ bản cũ thất bại. [Lịch thực thi](../benchmark/scheduler/__init__.py) · [Oracle](../benchmark/oracle/__init__.py)

<a id="measured-results"></a>

## 3. Kết quả

Tỷ lệ an toàn dưới đây tính theo lượt có ít nhất một vi phạm được oracle xác nhận sau ACK hợp lệ. Nhãn `REPRODUCED` giới hạn ở hợp đồng đã mô hình hóa. B9/B10/B12 là cấu hình cục bộ v3. [Độ trung thực tham chiếu](baseline_fidelity_followup.md)

| Cơ chế | Độ trung thực | F5–F7 P1 | F5–F7 P2 | F1–F4 P1 | F1–F4 P2 |
| --- | --- | ---: | ---: | ---: | ---: |
| B1 thu hồi đơn giản | `REPRODUCED` | 32/36 | 24/36 | 30/64 | 30/64 |
| B2 đặt lại toàn cục | `REPRODUCED` | 0/36 | 0/36 | 0/64 | 0/64 |
| B3 khởi động lại từng agent | `REPRODUCED` | 14/36 | 10/36 | 15/64 | 15/64 |
| B4 ChronoMem | `APPROXIMATION` | 28/36 | 20/36 | 22/64 | 22/64 |
| B5 hoàn tác theo phụ thuộc | `APPROXIMATION` | 0/36 | 0/36 | 0/64 | 0/64 |
| B6 MemTxn | `APPROXIMATION` | 10/36 | 8/36 | 18/64 | 18/64 |
| B7 thực thi quyền trực tiếp | `APPROXIMATION` | 28/36 | 20/36 | 25/64 | 25/64 |
| B8 rào chắn epoch | `REPRODUCED` | 28/36 | 20/36 | 25/64 | 25/64 |
| B9 kiểm quyền lúc commit | `APPROXIMATION` | 0/36 | 0/36 | 0/64 | 0/64 |
| B10 chứng nhận kết thúc theo gốc quyền | `APPROXIMATION` | 0/36 | 0/36 | 0/64 | 0/64 |
| B11 IFC bảo thủ và tái tạo | `REPRODUCED` | 0/36 | 0/36 | 0/64 | 0/64 |
| B12 IETF Phần 9/10 | `APPROXIMATION` | 0/36 | 0/36 | 0/64 | 0/64 |
| FENCE | `REPRODUCED` | 0/36 | 0/36 | 0/64 | 0/64 |

### Công việc hợp lệ và số lượt đọc phục hồi

F5–F7 có 60 đơn vị đủ điều kiện dưới P1 và 64 dưới P2. F1–F4 có 96 đơn vị mỗi chính sách với số công việc và lượt đọc trùng nhau.

| Cơ chế | F5–F7 P1 công việc / lượt đọc | F5–F7 P2 công việc / lượt đọc | F1–F4 công việc / lượt đọc mỗi chính sách |
| --- | ---: | ---: | ---: |
| B1 thu hồi đơn giản | 40 / 0 | 48 / 0 | 82 / 0 |
| B2 đặt lại toàn cục | 60 / 72 | 60 / 72 | 82 / 85 |
| B3 khởi động lại từng agent | 50 / 16 | 54 / 16 | 86 / 6 |
| B4 ChronoMem | 40 / 0 | 48 / 0 | 87 / 10 |
| B5 hoàn tác theo phụ thuộc | 60 / 12 | 64 / 8 | 96 / 21 |
| B6 MemTxn | 52 / 20 | 54 / 18 | 81 / 16 |
| B7 thực thi quyền trực tiếp | 40 / 0 | 48 / 0 | 82 / 0 |
| B8 rào chắn epoch | 40 / 0 | 48 / 0 | 82 / 0 |
| B9 kiểm quyền lúc commit | 60 / 12 | 64 / 8 | 96 / 21 |
| B10 chứng nhận kết thúc theo gốc quyền | 60 / 12 | 64 / 8 | 96 / 21 |
| B11 IFC bảo thủ và tái tạo | 60 / 32 | 64 / 28 | 96 / 21 |
| B12 IETF Phần 9/10 | 60 / 12 | 64 / 8 | 96 / 21 |
| FENCE | 60 / 32 | 64 / 28 | 96 / 21 |

B5 dùng bằng chứng chính xác đã cấp ở cả 12 lịch F6 mỗi chính sách và cần ít lần đọc hơn V0/B11. B4 có thể phục hồi bộ nhớ trong khi patch đã tạo nằm ngoài kho. B6 từ chối một tóm tắt nguồn trộn nên có thêm phục hồi và ít hiệu ứng. B7/B8 trùng số vi phạm do đích của bộ ca đều phù hợp công thức. Test tách riêng các đích bị từ chối. F1–F4 không cấp ngoại lệ dùng tiếp. Số hiệu ứng trái quyền trước ACK ở mỗi chính sách là B1: 12, B3: 10, B4: 8, B6: 8, B7/B8: 10 mỗi cơ chế. Các cơ chế khác bằng 0.

Sáu phép thử tái dựng mỗi cơ chế/chính sách gồm bốn ca nhãn rõ và hai ca bất định. B2/B3 có 0 hiệu ứng trái quyền, B6 có 3 và các cơ chế còn lại có 4 trên phần nhãn rõ. Các ca ngoài Giả định 5 tách khỏi mẫu số PARS chính.

<a id="reproduction"></a>

## 4. Tái lập

Lần tái chạy đã kiểm tra tệp thô, vết và manifest mới khớp từng byte. Đối chiếu 672 hàng pilot lưu trữ chỉ khác đường dẫn vết ở hàng thô, và 1.024 hàng/vết F1–F4 khớp. Các bộ v3 bridge và extension mặc định cũng tái lập được. 94 test qua ở lần kiểm này.

Kiểm tra khi chuẩn bị hồ sơ ngày 01/12/2026 tái lập đủ 2.756 lượt. JSONL, vết và bảng tổng hợp F1–F4 khớp bản lưu từng byte. Manifest lịch sử ghi hash của `benchmark/baselines/original.py` tại thời điểm chạy, và hash hiện tại của file này khác bản lưu. Kết quả tái lập ở đây xác nhận hành vi trên các ca đã đăng ký. Manifest gốc giữ hash lịch sử.

```sh
OUT=$(mktemp -d results/revokerace-original.XXXXXX)
.venv/bin/python -B -m benchmark.runner --suite pilot --profile original-v1 \
  --policy P1 --batch original-v1-p1 --output "$OUT"
.venv/bin/python -B -m benchmark.runner --suite pilot --profile original-v1 \
  --policy P2 --batch original-v1-p2 --output "$OUT"
.venv/bin/python -B -m benchmark.followup.suite extension --profile original-v1 \
  --family F1 --family F2 --family F3 --family F4 --output "$OUT"
.venv/bin/python -B -m unittest discover -s tests
```

[Dữ liệu thô P1](../results/followup/original_baselines_20261130_v1/raw/original-v1-p1.jsonl) · [Dữ liệu thô P2](../results/followup/original_baselines_20261130_v1/raw/original-v1-p2.jsonl) · [F1–F4](../results/followup/original_baselines_20261130_v1/extension_summary.json)

<a id="decision-and-remaining-scope"></a>

## 5. Quyết định

**GO** cho pilot xác định tái lập được. **INCONCLUSIVE** cho tái lập toàn bộ bản thảo và hệ thống upstream. **NO-GO** cho tuyên bố FENCE trội hơn dựa trên dữ liệu hiện có. Các cấu hình mạnh giữ cùng công việc và một số cần ít lượt đọc hơn khi có bằng chứng chính xác. **HOLD** cho Giai đoạn 11. [Cổng mở rộng](../BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution)
