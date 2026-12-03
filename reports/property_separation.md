# Phân tách thuộc tính hình thức — Giai đoạn 6A

**FORMAL_NO_GO** cho tuyên bố FENCE bảo đảm an toàn thu hồi mạnh hơn trong phạm vi hiệu ứng và biên đã căn chỉnh. Không tìm thấy phân tách thuận hợp lệ. Lập luận kéo theo có điều kiện theo ánh xạ nguồn và biên. So sánh không giới hạn với toàn bộ bài báo và mọi cấu hình IETF còn **FORMAL_INCONCLUSIVE**.

## 1. Tìm kiếm có giới hạn

Bộ kiểm tra duyệt **2.657 tiền tố** và **1.440 vết hoàn tất** của 11 ngữ pháp ca thử. Giới hạn có một đích, một lần thu hồi, hai epoch cho gốc bị thu hồi, tối đa một lần tách nhánh, khởi động lại, token hàng đợi, hiệu ứng nguyên tử và không quá 11 sự kiện. Duyệt thứ tự topo rồi chấm cả commit lẫn từ chối. Chỉ loại thứ tự bất khả thi theo nhân quả trước khi kiểm giả định độc lập. Có 12 vết bị loại do đọc A@0 sau khi đã thu hồi trong lúc phục hồi.

| Thuộc tính đối chiếu | Vết áp dụng | Đối chiếu đúng, PARS sai | PARS đúng, đối chiếu sai | Ca chiều ngược có hiệu ứng thật sau ACK |
| --- | ---: | ---: | ---: | ---: |
| Paper 1 CTA | 1.428 | 0 | 246 | 5 |
| Paper 2 RQ tại ACK của FENCE | 900 | 0 | 12 | 6 |
| Paper 2 RQ tại lúc cấp chứng nhận đã quan sát | 20 | 0 | 0 | 0 |
| Cấu hình IETF Phần 9 | 1.428 | 0 | 246 | 5 |
| Cấu hình IETF Phần 10 | 1.428 | 0 | 246 | 5 |
| Cấu hình chung Phần 9/10 | 1.428 | 0 | 251 | 10 |

Tổng chiều ngược gồm cả commit trước ACK nằm ngoài mệnh đề PARS. Cột cuối chỉ lấy hiệu ứng thành công sau ACK. Đối chiếu RQ tại ACK lọc thêm tiền đề A5, A8, gồm việc tiếp nhận nguồn cũ sau rào chắn và chuyển đổi muộn vẫn giữ nguồn đã thu hồi. Chỉ ca hàng đợi phát sinh chứng nhận sau khi xác minh đã kết thúc, nên 20 vết ở biên cấp chứng nhận có độ bao phủ hẹp. Không có phản ví dụ chiều ngược ở đây chưa chứng minh PARS đủ để cấp chứng nhận.

## 2. Lập luận kéo theo có điều kiện

Cho hiệu ứng $k$ tuyến tính hóa sau ACK hợp lệ của $(T,e)$, với nhãn cũ $a=(T,e')$, $e'<e$ thuộc $S(k)$. ACK theo sau thu hồi có hiệu lực và rào chắn ở đích. Xác thực, epoch đơn điệu và trùng miền hiệu ứng bảo đảm các thuộc tính xét cùng sự kiện. Giả định căn chỉnh đòi hỏi mọi bằng chứng đầy đủ cho $k$ chứa $a$ như phụ thuộc bắt buộc còn dùng. Chứa mọi nhãn FENCE trong tập bắt buộc là đủ cho lập luận. Mô hình thực thi kiểm điều kiện mạnh hơn là hai tập bằng nhau.

1. **Paper 1.** Bằng chứng bắt buộc chứa $a$ đã thu hồi. Kiểm quyền lúc commit nguyên tử thất bại, nên không thể có ứng viên đầy đủ hợp lệ tạo $k$.
2. **Paper 2.** Bằng chứng được chọn chứa $a$. Hiệu ứng thuộc phần theo gốc đã thu hồi và xảy ra sau rào chắn tương ứng, mâu thuẫn với RQ. Chứng nhận muộn vẫn phải loại hiệu ứng đã vượt rào. Sẵn sàng cấp chứng nhận ngay tại ACK cục bộ cần thêm chứng cứ về vật mang và token.
3. **IETF.** Phần 9 ở cấu hình đã chọn yêu cầu kiểm nghĩa vụ nguồn khi tiết lộ thực. Phần 10 ở cấu hình trực tuyến kiểm rào chắn, nguồn hiện hành và truy lại hiệu ứng thực. Cả hai chặn $k$ nếu $a$ bắt buộc.

Mâu thuẫn áp dụng cho mỗi lần thu hồi và hiệu ứng khớp ánh xạ. Điều kiện tương ứng vẫn phải kiểm khi đổi giao thức nhà cung cấp, biên thời gian, đích hoặc cách triển khai draft. Sổ sự kiện dùng để kiểm trung lập.

## 3. Chiều ngược

| Biên đối chiếu | Phân loại và nguyên nhân |
| --- | --- |
| PARS và CTA | `FENCE_WEAKER`. Nguồn B độc lập còn quyền theo PARS, trong khi phiên bản tài nguyên bắt buộc của hiệu ứng đã cũ. |
| PARS và sẵn sàng chứng nhận RQ tại ACK cục bộ | `FENCE_WEAKER`. Đích có thể chặn nguồn cũ và vẫn cho công việc B trong lúc token cũ còn đang chuyển hoặc thiếu receipt hoàn tất. |
| PARS và RQ chỉ tại lúc cấp chứng nhận | Kéo theo thuận có điều kiện. Chiều ngược ở biên cấp thực còn `UNKNOWN`. |
| PARS và cấu hình Phần 9/10 | `FENCE_WEAKER`. Nguồn còn quyền không thay thế hạn mức người nhận đã hết hoặc thế hệ tài nguyên cũ theo cùng chính sách ứng dụng và cùng hiệu ứng. |

Một đối chứng độ chính xác đọc A@0 và B@0 nhưng payload chỉ phụ thuộc B@0. Lan truyền bảo thủ của FENCE giữ cả hai nhãn. Cấu hình dựa trên phụ thuộc nhân quả đã xác minh có thể cho phép hiệu ứng, còn vị từ PARS trên nhãn cũ từ chối vết trung lập. Đó là phân tách giữa nhãn bảo thủ và sử dụng nhân quả chính xác, ngoài phân tách vi phạm vì dùng nguồn cũ. [Đối chứng](counterexample_validation.md)

Phát lại 672 lượt pilot trong thư mục khác khớp bản ghi và vết chạy từng byte. Kết quả hỗ trợ hồi quy, chi phí và bảo toàn trong phạm vi đã đo. Điều kiện tính mới về thuộc tính mạnh hơn và cổng mở rộng chưa đạt. [Tóm tắt tìm kiếm](../results/formal/search_summary.json) · [Vết đối chứng](../results/formal/counterexamples.jsonl) · [Ánh xạ nguồn](formal_property_mapping.md)
