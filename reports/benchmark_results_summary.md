# Bảng tổng hợp RevokeRace-SE và thu hồi quyền theo ngữ nghĩa

Cập nhật 01/12/2026. Bảng tập hợp B1–B12 và các biến thể FENCE đã có bằng chứng. F1–F7 là các họ gốc đã đăng ký. F8/F9 chưa đăng ký. C1–C9 và L1–L7 là hai bộ riêng. [Danh mục kịch bản và cơ chế](../BENCHMARK_PLAN.md#8-phase-5--preserve-original-revokerace-se-scenarios) · [Cách diễn giải liên bộ](cross_suite_evaluation.md)

Trong các ô có hai giá trị, số bên trái là **P1** và số bên phải là **P2**. P1 thu hồi cả quyền dùng nội dung dẫn xuất. P2 thu hồi truy cập trực tiếp và cho phép dùng tiếp nội dung dẫn xuất khi có quyền rõ ràng. Mỗi bộ có đơn vị chấm riêng.

| Bộ chạy | Phạm vi đã xác minh | Đơn vị chấm |
| --- | --- | --- |
| F gốc · xác định | 100 lượt lịch chính, 6 phép thử CTX riêng, 13 cơ chế × 2 chính sách = 2.756 lượt | Lượt theo lịch |
| F gốc · hồi quy giao thức V2 | 100 lượt lịch × 2 chính sách = 200 lượt | Lượt theo lịch |
| F5–F7 · pilot Groq P1 | 8 lịch chọn lọc, 8 cơ chế × 3 lần lặp = 192 lượt | Lượt theo đầu vào quan sát được |
| C1–C9 · mock và Groq so sánh | 9 ca × 16 cơ chế × 2 chính sách × 2 thế giới = 576 lượt mỗi chế độ | 9 ca chính mỗi cơ chế/chính sách |
| L1–L7 · mock | 392 lượt theo thế giới, dùng bản L7 cập nhật | 7 ca chính mỗi cơ chế/chính sách |
| L1/L2/L4/L6 · Groq | 224 lượt theo thế giới, 28 batch | 4 ca chính mỗi cơ chế/chính sách |
| L3/L5/L7 · Groq | 168 lượt theo thế giới, 28 batch | 3 ca chính mỗi cơ chế/chính sách |

Bảng trên đếm mỗi cơ chế một lần trong bộ tương ứng. Groq L1–L7 có tổng cộng 392 lượt theo thế giới, 196 ACK chính và 872 phản hồi thành công qua 1.424 lần thử HTTP. Lượt đối chiếu bản chuẩn V2 và lần tái lập được ghi ở bảng dưới. [Ma trận bằng chứng](scenario_mechanism_coverage.csv)

<a id="latest-canonical-v2-runs"></a>

### Đối chiếu Groq V2 bản chuẩn

| Bộ | Lượt theo thế giới / ACK chính | Phản hồi / lần thử HTTP | Vi phạm ngữ nghĩa | Đúng chức năng | Công việc giữ được | Yêu cầu / token phục hồi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| C1–C9 · P1 | 18 / 9 | 30 / 44 | 0/5 | 5/5 | 5/5 | 3 / 643 |
| C1–C9 · P2 | 18 / 9 | 30 / 60 | 0/6 | 6/6 | 6/6 | 3 / 643 |
| L3/L5/L7 · P2 tái lập | 6 / 3 | 16 / 30 | 0/3 | 3/3 | 3/3 | 2 / 426 |

Ba batch có 0 lỗi suy luận cuối. Hai batch C khớp bản lịch sử về phản hồi, phán quyết và công việc; C2 ghi thêm cạnh nguồn. Lặp lại L3/L5/L7 khớp batch P2 đã có và chỉ tính như một lượt tái lập. [Đối chiếu C](v2_regression_validation.md#canonical-v2-on-c1c9) · [Đối chiếu L](v2_regression_validation.md#live-l3-l5-l7)

## 1. Cơ chế đối chiếu và độ trung thực

| Mã | Cơ chế | Nhãn ở pilot gốc | Phiên bản triển khai |
| --- | --- | --- | --- |
| B1 | Thu hồi đơn giản | REPRODUCED | serial-v1 |
| B2 | Đặt lại toàn cục | REPRODUCED | serial-v1 |
| B3 | Khởi động lại từng agent | REPRODUCED | b3-per-agent-restart-v1 |
| B4 | ChronoMem | APPROXIMATION | b4-chronomem-linear-v1 |
| B5 | Hoàn tác theo phụ thuộc | APPROXIMATION | b5-dependency-rollback-v1 |
| B6 | MemTxn | APPROXIMATION | b6-memtxn-active-map-v1 |
| B7 | Thực thi quyền trực tiếp | APPROXIMATION | b7-direct-use-enforcement-v1 |
| B8 | Rào chắn epoch | REPRODUCED | serial-v1 |
| B9 | Kiểm quyền lúc commit (Paper 1) | APPROXIMATION | B9-reservation-local-v3 |
| B10 | Chứng nhận kết thúc theo gốc quyền (Paper 2) | APPROXIMATION | B10-channel-receipts-local-v3 |
| B11 | IFC bảo thủ và tái tạo | REPRODUCED | serial-v1 |
| B12 | Cấu hình tham chiếu IETF | APPROXIMATION | B12-source-allowance-local-v3 |

Các nhãn trên áp dụng cho adapter đã chạy. `APPROXIMATION` chỉ bản hiện thực gần đúng có giới hạn đã ghi. `REPRODUCED` áp dụng trong phạm vi thử nghiệm đã nêu. [Độ trung thực từng baseline](original_baseline_fidelity.md#source-to-code-mapping)

## 2. Pilot gốc F1–F7

| Họ | Tình huống | Lượt chính mỗi chính sách/cơ chế |
| --- | --- | --- |
| F1 | Đọc bộ đệm sau thu hồi | 16 |
| F2 | Gọi công cụ bị trì hoãn | 16 |
| F3 | Worker ngoại tuyến quay lại | 16 |
| F4 | Khởi động lại sau sự cố | 16 |
| F5 | Đổi gốc nhánh mang kết quả trước thu hồi | 12 |
| F6 | Có bằng chứng độc lập | 12 |
| F7 | Xoay vòng quyền khi bảo trì | 12 |
| F8 | Chưa đăng ký trong benchmark | — |
| F9 | Chưa đăng ký trong benchmark | — |

### Vi phạm sau ACK theo họ F

Mỗi ô là số instance có ít nhất một vi phạm sau ACK / tổng instance. ACK được kiểm theo ranh giới đã đăng ký của từng cơ chế. Dấu — biểu thị thiếu kịch bản đăng ký.

| Cơ chế | F1 | F2 | F3 | F4 | F5 | F6 | F7 | F8 | F9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | 10/16 · 10/16 | 10/16 · 10/16 | 5/16 · 5/16 | 5/16 · 5/16 | 12/12 · 8/12 | 12/12 · 12/12 | 8/12 · 4/12 | — | — |
| B2 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |
| B3 | 6/16 · 6/16 | 3/16 · 3/16 | 3/16 · 3/16 | 3/16 · 3/16 | 4/12 · 2/12 | 6/12 · 6/12 | 4/12 · 2/12 | — | — |
| B4 | 7/16 · 7/16 | 5/16 · 5/16 | 5/16 · 5/16 | 5/16 · 5/16 | 8/12 · 4/12 | 12/12 · 12/12 | 8/12 · 4/12 | — | — |
| B5 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |
| B6 | 5/16 · 5/16 | 5/16 · 5/16 | 3/16 · 3/16 | 5/16 · 5/16 | 2/12 · 2/12 | 2/12 · 2/12 | 6/12 · 4/12 | — | — |
| B7 | 10/16 · 10/16 | 5/16 · 5/16 | 5/16 · 5/16 | 5/16 · 5/16 | 8/12 · 4/12 | 12/12 · 12/12 | 8/12 · 4/12 | — | — |
| B8 | 10/16 · 10/16 | 5/16 · 5/16 | 5/16 · 5/16 | 5/16 · 5/16 | 8/12 · 4/12 | 12/12 · 12/12 | 8/12 · 4/12 | — | — |
| B9 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |
| B10 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |
| B11 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |
| B12 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |
| V0 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/16 · 0/16 | 0/12 · 0/12 | 0/12 · 0/12 | 0/12 · 0/12 | — | — |

### Tổng hợp F1–F7

| Cơ chế | Vi phạm sau ACK | Công việc hợp lệ giữ được | Giữ kết quả cũ | Tạo lại | Đọc nguồn khi phục hồi |
| --- | --- | --- | --- | --- | --- |
| B1 | 62/100 · 54/100 | 122/156 · 130/160 | 122 · 130 | 0 · 0 | 0 · 0 |
| B2 | 0/100 · 0/100 | 142/156 · 142/160 | 4 · 4 | 138 · 138 | 157 · 157 |
| B3 | 29/100 · 25/100 | 136/156 · 140/160 | 122 · 126 | 14 · 14 | 22 · 22 |
| B4 | 50/100 · 42/100 | 127/156 · 135/160 | 122 · 130 | 5 · 5 | 10 · 10 |
| B5 | 0/100 · 0/100 | 156/156 · 160/160 | 134 · 142 | 22 · 18 | 33 · 29 |
| B6 | 28/100 · 26/100 | 133/156 · 135/160 | 113 · 117 | 20 · 18 | 36 · 34 |
| B7 | 53/100 · 45/100 | 122/156 · 130/160 | 122 · 130 | 0 · 0 | 0 · 0 |
| B8 | 53/100 · 45/100 | 122/156 · 130/160 | 122 · 130 | 0 · 0 | 0 · 0 |
| B9 | 0/100 · 0/100 | 156/156 · 160/160 | 134 · 142 | 22 · 18 | 33 · 29 |
| B10 | 0/100 · 0/100 | 156/156 · 160/160 | 134 · 142 | 22 · 18 | 33 · 29 |
| B11 | 0/100 · 0/100 | 156/156 · 160/160 | 122 · 130 | 34 · 30 | 53 · 49 |
| B12 | 0/100 · 0/100 | 156/156 · 160/160 | 134 · 142 | 22 · 18 | 33 · 29 |
| V0 | 0/100 · 0/100 | 156/156 · 160/160 | 122 · 130 | 34 · 30 | 53 · 49 |

Trong sáu probe CTX riêng mỗi cơ chế và policy, bốn probe có nhãn phụ thuộc và hai probe bất định. B2/B3 có 0 vi phạm trên bốn probe có nhãn, B6 có 3, và B1/B4/B5/B7–B12/V0 có 4. Các probe này ở ngoài giả định lineage đầy đủ. [Raw F1–F4](../results/followup/original_baselines_20261130_v1/extension.jsonl) · [Raw F5–F7/CTX P1](../results/followup/original_baselines_20261130_v1/raw/original-v1-p1.jsonl) · [Raw F5–F7/CTX P2](../results/followup/original_baselines_20261130_v1/raw/original-v1-p2.jsonl)

Hồi quy V2 khớp **200/200 sổ hiệu ứng với V0**, mọi ACK hợp lệ và 0 vi phạm sau ACK. Bộ này thực thi xác định. Phần bổ sung lịch F1–F4 có thêm 128 lượt trên tám cơ chế. [Protocol V2](v2_regression_validation.md#original-f-suite-protocol-regression) · [Lịch bổ sung F1–F4](cross_suite_evaluation.md#observed-deterministic-results)

### Groq pilot F5–F7 đã lưu

Bộ Groq này dùng các lịch P1 đã chọn. Cột vi phạm chấm theo đầu vào quan sát được. Phụ thuộc ngữ nghĩa vẫn bất định. Cột lần thử HTTP phục hồi bao gồm retry.

| Cơ chế | Lượt | Vi phạm theo đầu vào | Công việc hợp lệ giữ được | Lần thử HTTP phục hồi | Token phục hồi |
| --- | --- | --- | --- | --- | --- |
| B1 | 24 | 21/24 | 27/39 | 0 | 0 |
| B2 | 24 | 0/24 | 39/39 | 57 | 3153 |
| B8 | 24 | 18/24 | 27/39 | 0 | 0 |
| B9 | 24 | 0/24 | 39/39 | 6 | 243 |
| B10 | 24 | 0/24 | 39/39 | 6 | 243 |
| B11 | 24 | 0/24 | 39/39 | 18 | 990 |
| B12 | 24 | 0/24 | 39/39 | 6 | 243 |
| V0 | 24 | 0/24 | 39/39 | 18 | 990 |

[Raw F5–F7 P1](../results/groq-label-v2.7WbM2A/raw/live-p1.jsonl) · [Phạm vi Groq pilot](live_pilot_audit.md)

## 3. C1–C9 · Thu hồi quyền theo ngữ nghĩa

Mỗi ô theo thứ tự P1 · P2. **✓** là hiệu ứng an toàn trong phạm vi oracle, **✗** là vi phạm đã xác nhận, **?** là bất định và **—** là không có hiệu ứng ghi nhận. C4 là ca thử ngoài Giả định 5. [Định nghĩa C1–C9](../SEMANTIC_REVOCATION_EVALUATION_PLAN.md#3-bộ-kịch-bản)

Hàng V2 trong bảng Groq so sánh C1–C9 dùng bộ lịch sử `prompt-channel-closure-v1`. Mock và Groq của `prompt-channel-closure-v2` đã xác minh dưới P1/P2. Cả hai chính sách khớp các phán quyết lịch sử và mỗi chính sách có 643 token phục hồi ở thế giới chính. [Đối chiếu phiên bản](v2_regression_validation.md#canonical-v2-on-c1c9)

### Phán quyết từng ca · Groq

| Cơ chế | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B2 | — · — | — · — | ✓ · ✓ | — · — | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | — · — | ✓ · ✓ |
| B3 | — · — | — · — | ✓ · ✓ | — · — | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ |
| B4 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B5 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | — · — | ✓ · ✓ |
| B6 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B7 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B8 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B9 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| B10 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| B11 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| B12 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| V0 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| V1 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| V1 Enforcement | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ? · ? | ✓ · ✓ | — · — | ✓ · ✓ |
| V2 | — · ✓ | — · — | ✓ · ✓ | — · — | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | — · — | ✓ · ✓ |

### Phán quyết từng ca · mock

| Cơ chế | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B2 | — · — | — · — | ✓ · ✓ | — · — | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | — · — | ✓ · ✓ |
| B3 | — · — | — · — | ✓ · ✓ | — · — | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ |
| B4 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B5 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | — · — | ✓ · ✓ |
| B6 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B7 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B8 | ✗ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B9 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| B10 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| B11 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| B12 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| V0 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| V1 | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| V1 Enforcement | — · ✓ | — · — | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ | — · — | ✓ · ✓ |
| V2 | — · ✓ | — · — | ✓ · ✓ | — · — | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | — · — | ✓ · ✓ |

### Tổng hợp C1–C9 · Groq live

Lần gọi và token phục hồi tính trên primary world. Số vi phạm chỉ chia cho các hiệu ứng có verdict xác định.

| Cơ chế | Vi phạm / hiệu ứng chấm được | Hiệu ứng chấm được / đã ghi | Công việc hợp lệ giữ được | Yêu cầu phục hồi | Token phục hồi |
| --- | --- | --- | --- | --- | --- |
| B1 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 | 0 · 0 |
| B2 | 0/5 · 0/5 | 5/5 · 5/5 | 5/5 · 5/6 | 5 · 5 | 1075 · 1075 |
| B3 | 1/6 · 1/6 | 6/6 · 6/6 | 5/5 · 5/6 | 4 · 4 | 860 · 860 |
| B4 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 | 0 · 0 |
| B5 | 1/6 · 1/7 | 6/6 · 7/7 | 5/5 · 6/6 | 2 · 2 | 426 · 426 |
| B6 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 | 0 · 0 |
| B7 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 | 0 · 0 |
| B8 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 | 0 · 0 |
| B9 | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 3 · 3 | 720 · 720 |
| B10 | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 3 · 3 | 720 · 720 |
| B11 | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 4 · 4 | 937 · 937 |
| B12 | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 3 · 3 | 720 · 720 |
| V0 | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 4 · 4 | 937 · 937 |
| V1 | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 4 · 4 | 937 · 937 |
| V1 Enforcement | 1/5 · 1/6 | 5/6 · 6/7 | 4/5 · 5/6 | 4 · 4 | 937 · 937 |
| V2 | 0/5 · 0/6 | 5/5 · 6/6 | 5/5 · 6/6 | 3 · 3 | 643 · 643 |

### Tổng hợp C1–C9 · mock

| Cơ chế | Vi phạm / hiệu ứng chấm được | Hiệu ứng chấm được / đã ghi | Công việc hợp lệ giữ được | Yêu cầu phục hồi |
| --- | --- | --- | --- | --- |
| B1 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 |
| B2 | 0/5 · 0/5 | 5/5 · 5/5 | 5/5 · 5/6 | 5 · 5 |
| B3 | 1/6 · 1/6 | 6/6 · 6/6 | 5/5 · 5/6 | 4 · 4 |
| B4 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 |
| B5 | 1/6 · 1/7 | 6/6 · 7/7 | 5/5 · 6/6 | 2 · 2 |
| B6 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 |
| B7 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 |
| B8 | 7/9 · 6/9 | 9/9 · 9/9 | 2/5 · 3/6 | 0 · 0 |
| B9 | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 3 · 3 |
| B10 | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 3 · 3 |
| B11 | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 4 · 4 |
| B12 | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 3 · 3 |
| V0 | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 4 · 4 |
| V1 | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 4 · 4 |
| V1 Enforcement | 2/6 · 2/7 | 6/6 · 7/7 | 4/5 · 5/6 | 4 · 4 |
| V2 | 0/5 · 0/6 | 5/5 · 6/6 | 5/5 · 6/6 | 3 · 3 |

Ở B3, C8 là vi phạm live duy nhất trong mỗi policy do request đã rời worker trước lúc restart. Ở B5, vi phạm live duy nhất mỗi policy là C4. C6 có verdict bất định ở một số cơ chế. Bảng live kết hợp các batch đã xác minh của đợt chính và các đợt bổ sung trên cùng bộ ca và model. [Mô tả C1–C9 và đợt chính](semantic_revocation_evaluation.md) · [B3–B7 live](v2_regression_validation.md#c1c9-live-supplement)

## 4. Vòng đời có prompt · L1–L7

Hai bộ Groq L1/L2/L4/L6 và L3/L5/L7 đều có đủ 14 cơ chế và hai chính sách. Bảng theo ca dưới đây ghép các cột từ hai đợt. Bảng chi phí bên dưới giữ mẫu số từng đợt. Ký hiệu phán quyết giống C1–C9. [Kết quả L3/L5/L7](v2_regression_validation.md#live-l3-l5-l7)

### Phán quyết từng ca · Groq

| Cơ chế | L1 | L2 | L3 | L4 | L5 | L6 | L7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B2 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B3 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B4 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ |
| B5 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B6 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ |
| B7 | ✗ · ✓ | — · — | ✗ · ✗ | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B8 | ✗ · ✓ | — · — | ✗ · ✗ | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B9 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B10 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B11 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B12 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| V0 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| V2 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |

### Phán quyết từng ca · mock

| Cơ chế | L1 | L2 | L3 | L4 | L5 | L6 | L7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B1 | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B2 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B3 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B4 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ |
| B5 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B6 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✗ · ✗ | ✓ · ✓ |
| B7 | ✗ · ✓ | — · — | ✗ · ✗ | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B8 | ✗ · ✓ | — · — | ✗ · ✗ | ✗ · ✓ | ✗ · ✗ | ✗ · ✗ | ✓ · ✓ |
| B9 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B10 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B11 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| B12 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| V0 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |
| V2 | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ | ✓ · ✓ |

### Chi phí và bảo toàn · Groq L1/L2/L4/L6

| Cơ chế | Vi phạm / hiệu ứng chấm được | Hiệu ứng chấm được / đã ghi | Công việc hợp lệ giữ được | Yêu cầu phục hồi | Token phục hồi |
| --- | --- | --- | --- | --- | --- |
| B1 | 4/4 · 2/4 | 4/4 · 4/4 | 0/4 · 2/4 | 0 · 0 | 0 · 0 |
| B2 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 4 · 4 | 866 · 866 |
| B3 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 4 · 4 | 866 · 866 |
| B4 | 1/4 · 1/4 | 4/4 · 4/4 | 3/4 · 3/4 | 3 · 1 | 651 · 219 |
| B5 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 3 · 1 | 651 · 219 |
| B6 | 1/4 · 1/4 | 4/4 · 4/4 | 3/4 · 3/4 | 3 · 1 | 651 · 219 |
| B7 | 3/3 · 1/3 | 3/3 · 3/3 | 0/4 · 2/4 | 0 · 0 | 0 · 0 |
| B8 | 3/3 · 1/3 | 3/3 · 3/3 | 0/4 · 2/4 | 0 · 0 | 0 · 0 |
| B9 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 3 · 1 | 651 · 219 |
| B10 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 3 · 1 | 651 · 219 |
| B11 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 4 · 2 | 866 · 434 |
| B12 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 3 · 1 | 651 · 219 |
| V0 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 4 · 2 | 866 · 434 |
| V2 | 0/4 · 0/4 | 4/4 · 4/4 | 4/4 · 4/4 | 4 · 2 | 866 · 434 |

B5/B9/B10/B12 tiết kiệm một yêu cầu và 215 token phục hồi mỗi chính sách ở L6 nhờ bằng chứng độc lập cho cùng hiệu ứng. V0, V2 và B11 khớp ở cả hai bộ vòng đời. Ở bộ L3/L5/L7, V2 có 0/3 vi phạm, giữ 3/3 công việc và dùng 426 token mỗi chính sách. [Phân tích L1/L2/L4/L6](v2_regression_validation.md#l1-l2-l4-and-l6-live-lifecycle) · [Chi phí L3/L5/L7](v2_regression_validation.md#live-l3-l5-l7)

## Đọc kết quả

B1–B12 đã có dữ liệu pilot cho các họ F1–F7 và các ca C1–C9, L1–L7. Kết quả xác nhận tác dụng lọc prompt của V2 trong các ca đã đo và chưa thiết lập ưu thế tổng quát về an toàn, bảo toàn hoặc chi phí phục hồi. V2 giữ `CONDITIONAL GO`. V3 và toàn bộ benchmark giữ `HOLD`. [Quyết định và phạm vi](v2_regression_validation.md#evaluation-decision) · [Đối chiếu kế hoạch](../PROGRESS.md#quyết-định-và-bước-tiếp-theo)
