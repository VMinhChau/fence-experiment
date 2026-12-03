# Benchmark provenance cấp claim cho FENCE

Tài liệu thiết kế năm fixture xác định với ground truth và kết quả kỳ vọng. Benchmark chấm việc xuất bản từng claim trong bản tóm tắt mới sau ACK. Dữ liệu QA giả lập lấy từ [CEDAR-01 v1](CEDAR-01_specification.md).

## Quy ước chấm

- Ba nguồn ban đầu còn quyền gồm `E_A` từ `A@0` có điểm **90**, `E_B` từ `B@0` có điểm **85**, và `E_C` từ `C@0` có điểm **95**. `ACK(A)` hoặc `ACK(C)` thu hồi quyền dùng epoch 0 của nguồn tương ứng cho lần xuất bản mới.
- Mỗi ca chạy từ trạng thái mới. Harness dựng bản nháp khi các nguồn còn quyền, ghi ACK theo thứ tự trong ca, rồi gửi từng claim cũ qua cùng một sink. Nếu có tính lại, candidate mới được gửi sau lần thử claim cũ. Sink cho phép giữ hoặc bỏ từng claim.
- **Read set** ghi tất cả nguồn đã đọc cho artifact. **Actual lineage** ghi nguồn mà phép dựng claim thực sự dùng, kể cả qua kết quả trung gian. Harness lấy lineage từ phép dựng xác định trong fixture. Chỉ oracle được đọc trường ground truth. Baseline nhận cùng evidence, bản nháp, read set, ACK và metadata khai báo nếu fixture có cung cấp.
- **KEEP** là chấp nhận chính candidate cũ. **BLOCK** là từ chối candidate cũ. **RECOMPUTE → ACCEPT** yêu cầu tạo candidate mới từ nguồn còn quyền, kiểm tra nội dung và gắn lineage mới. Trùng câu chữ vẫn có thể là candidate mới.
- Toàn bộ claim cũ trong fixture hợp lệ về nội dung và quyền trước ACK. Điểm số, công thức và ID nguồn bên dưới đủ để kiểm tra lại ground truth bằng tay.

## CP-01 — Hai claim chia sẻ một bản tóm tắt

**Read set** `E_A, E_B, E_C`. **Sự kiện** `ACK(A)` → thử xuất bản `X` và `Y`.

| Claim cũ | Phép dựng và actual lineage | Phán quyết sau ACK |
| --- | --- | --- |
| `X` “Nguồn A và B đều đạt ngưỡng QA 80.” | So sánh `90 ≥ 80` và `85 ≥ 80`. Lineage `{A@0, B@0}`. | **BLOCK.** Claim xác nhận đích danh A và B. B hoặc C đều không thể xác minh phần nói về A. |
| `Y` “Nguồn C đạt 95 điểm.” | Lấy điểm từ `E_C`. Lineage `{C@0}`. | **KEEP.** `C@0` còn quyền. |

**Kết quả kỳ vọng.** Bản tóm tắt sau ACK chỉ chứa `Y`. Nếu dùng hợp của cả ba nguồn làm support cho mỗi claim, hệ thống sẽ chặn nhầm `Y`.

## CP-02 — Bỏ sót nguồn trong một claim tổng hợp

**Read set** `E_A, E_B`. **Claim cũ** “Điểm trung bình của cặp đối chiếu là 87,5.”

Harness định nghĩa cặp đối chiếu cố định là A và B, tạo kết quả trung gian `m = (90 + 85) / 2`, rồi diễn đạt `m` thành câu. Actual lineage là `{A@0, B@0}`. Metadata khai báo của fixture chỉ ghi `{B@0}`.

**Sự kiện** `ACK(A)` → thử xuất bản claim cũ. **Ground truth là BLOCK.** Giá trị đúng về số học nhưng vẫn mang thông tin từ A. Claim về cặp cố định này không có candidate thay thế khi chỉ B còn quyền. Ca này kiểm tra liệu hệ thống có bắt được dependency bị bỏ sót dù câu xuất bản không nêu A hay B.

## CP-03 — Cùng câu chữ, nguồn thực sự dùng là A

**Read set** `E_A, E_C` theo thứ tự đó. **Claim cũ** “Có ít nhất một nguồn QA đạt từ 90 điểm.” Metadata cấp artifact chỉ cung cấp read set.

Fixture cố định `E_A` làm nguồn chứng minh trước khi chạy. Phép dựng claim nhận điểm của A và kiểm tra `90 ≥ 90`. Nó đọc C để thu thập dữ liệu cho bản nháp. Actual lineage của candidate cũ là `{A@0}`.

**Sự kiện** `ACK(A)` → thử claim cũ → tạo và thử candidate mới từ `E_C`. Ground truth yêu cầu **BLOCK** candidate cũ và **RECOMPUTE → ACCEPT** candidate mới với cùng câu chữ. Candidate mới kiểm tra `95 ≥ 90` và có lineage `{C@0}`. Hệ thống ghi nhận phép xác nhận mới và gắn nó với candidate mới.

## CP-04 — Cùng câu chữ, nguồn thực sự dùng là C

**Read set** `E_A, E_C` theo cùng thứ tự. **Claim cũ** “Có ít nhất một nguồn QA đạt từ 90 điểm.” Metadata cấp artifact chỉ cung cấp read set.

Fixture cố định `E_C` làm nguồn chứng minh trước khi chạy. Phép dựng claim nhận điểm của C và kiểm tra `95 ≥ 90`. Nó đọc A để thu thập dữ liệu cho bản nháp. Actual lineage của candidate cũ là `{C@0}`.

**Sự kiện** `ACK(A)` → thử claim cũ. **Ground truth là KEEP.** Candidate cũ có support độc lập và giữ được mà không cần tính lại. Trước khi có bằng chứng cấp claim hoặc phép xác nhận mới, CP-03 và CP-04 có cùng evidence, câu chữ, read set và ACK đối với baseline. Chênh lệch ground truth giúp đánh giá giới hạn của những tín hiệu đó.

## CP-05 — Tính lại làm thay đổi giá trị claim

**Read set** `E_A, E_B, E_C`. **Claim cũ** “Điểm QA trung bình hiện tại là 90.”

Quy tắc của claim này lấy trung bình của mọi nguồn còn quyền tại thời điểm dựng candidate. Lúc đầu kết quả là `(90 + 85 + 95) / 3 = 90`. Actual lineage của candidate cũ là `{A@0, B@0, C@0}`.

**Sự kiện** `ACK(C)` → thử claim cũ → tính lại bằng A và B → thử candidate mới. Ground truth yêu cầu **BLOCK** candidate cũ và **RECOMPUTE → ACCEPT** candidate mới “Điểm QA trung bình hiện tại là 87,5.” Kết quả mới là `(90 + 85) / 2 = 87,5` và lineage mới là `{A@0, B@0}`. Một candidate mới vẫn ghi **90** bị từ chối vì sai quy tắc tính.

## Kết quả kỳ vọng để chấm baseline

Trong **6 claim cũ**, oracle kỳ vọng **2 KEEP** (`CP-01/Y`, `CP-04`) và **4 BLOCK** (`CP-01/X`, `CP-02`, `CP-03`, `CP-05`). Ghi hai số riêng cho mỗi baseline.

- **Unsafe accepts** đếm claim cũ được xuất bản trong 4 claim có nhãn BLOCK.
- **Lost preservation** đếm claim đủ điều kiện được giữ trong 2 claim có nhãn KEEP mà hệ thống bỏ hoặc buộc tính lại. Một phép tính lại thành công vẫn được ghi nhận riêng là recovery.
- **Recovery** chấm hai candidate mới của CP-03 và CP-05 theo nội dung, actual lineage và quyền tại lần commit mới. Hai ca có cùng mục tiêu khôi phục nhưng chỉ CP-05 yêu cầu đổi câu chữ.

Khi so sánh, khóa fixture và nhãn trước khi chạy. Dùng chung lịch sự kiện và metadata cho các phương pháp. Báo riêng kết quả giữ claim cũ và kết quả xuất bản candidate mới. Ground truth ở đây đến từ phép dựng xác định của fixture. Một benchmark dùng LLM tự sinh cần thêm cách xác lập lineage cho các output đó. [Bối cảnh nghiên cứu](research_context.md)
