# Kiểm tra độ trung thực của các cơ chế đối chiếu

Các adapter của pilot ban đầu được lưu theo phiên bản. V2/v3 trong báo cáo này là profile cục bộ của nhóm cơ chế đối chiếu, khác phiên bản triển khai cơ chế V2. Đối chứng dùng dữ liệu và HMAC xác định. Chúng kiểm hành vi thử nghiệm, chưa xác minh mật mã hay triển khai upstream.

<a id="initial-local-profiles"></a>

## Profile cục bộ của pilot ban đầu

Pilot đầu có 12 test cơ chế và 13 test oracle đạt trên Python 3.9.6. B1/B2/B8, FENCE và B11 được tái lập trong mô hình một tiến trình. B1/B8 là đối chứng âm bỏ qua tái chạy theo hợp đồng. FENCE dùng chính sách dùng tiếp P2 của adapter. B9/B10/B12 là `APPROXIMATION` với chứng cứ kiểu boolean ở B9, một kênh tổng hợp ở B10 và chính sách tiết lộ cục bộ ở B12. Mọi adapter nhận cùng quan sát, lựa chọn tái tạo và chứng cứ độc lập đã cấp trước. G2 có bằng chứng cho hành vi cục bộ đã kiểm. [Đặc tả nguồn](baseline_specifications.md) · [Kết quả v1](pilot_results.md)

## Bổ sung trong profile cục bộ v2

| Cơ chế và nguồn | Khoảng trống của pilot và hành vi bổ sung | Giới hạn |
| --- | --- | --- |
| B9, Paper 1 v2 §3.1, §4.1–4.3 và Hình 3 | Năm cờ boolean ban đầu thiếu xác thực kiểu chứng cứ, tính nhất quán và quyền hiện hành. Đợt sau ký năm trường bằng bên cấp khác nhau, gắn cùng ID và chính hiệu ứng. Cổng kiểm lại bên cấp, kiểu, tính nhất quán, phạm vi, phiên bản tài nguyên, phụ thuộc và đường truy cập. Đối chứng có chứng cứ thật nhưng khác ứng viên, trạng thái đã cũ và ứng viên mới đầy đủ. | Khóa và bên cấp tổng hợp. Ghi hiệu ứng tuần tự trong tiến trình. Chưa chạy chứng minh Lean, tranh chấp khi triển khai, ID thực hay bảo lưu liên dịch vụ. Hiện vật tác giả không truy cập được lúc kiểm. |
| B10, Paper 2 v1 §3.4, §4.2–4.5, §5 và §6.1 | Kiểm danh sách byte đang chờ chưa xác minh mọi giao nhận đã kết thúc. Đợt sau đóng băng tập token theo gốc ở lần thu hồi, từ chối đăng ký token cũ mới, đòi trạng thái cuối, độ đầy đủ và rào chắn đối với vật mang liên quan. Oracle dựng lại token từ truy nguyên và sự kiện. Có chứng cứ đủ cho chính hiệu ứng thì gắn lại đúng hiệu ứng. | Một đích và một kênh được đăng ký. Chưa kiểm chữ ký biên nhà cung cấp, kết hợp nhiều nhà cung cấp, quét ổn định, sổ phục hồi lỗi hoặc chương trình tác giả. |
| B12, IETF Phần 9/10 -00, Phần 9 §8.8, §8.10, §8.15 và Phần 10 §18.15–18.18 | Bổ sung kiểm digest của hiệu ứng thực, đích/purpose/generation hiện hành và điều kiện đủ quyền, truy nhãn theo cha, chứng cứ đúng hiệu ứng, hạn mức còn lại và tiêu thụ hiệu ứng một lần cùng bước ghi. Đối chứng có điều kiện không rõ, truy nguyên qua biến đổi và dùng lặp. | Cấu hình tiết lộ trực tuyến đã chọn. Chưa xác minh môi giới định danh, quản lý khóa, sổ phân tán, cưỡng chế từ xa và mọi điều kiện của hai draft. Bằng chứng thay thế dùng theo chính sách của bộ ca. |

Bridge v2 có 576 lượt, extension có 1.792 lượt. B10 trì hoãn chứng nhận ban đầu ở 8/36 P1 và 6/36 P2 trong bridge, 10/112 P1 và 9/112 P2 trong extension. Cả 2.368 lượt có ACK cuối đúng phạm vi và không có lỗi chức năng. Điều kiện G2 đạt với hành vi cục bộ đã kiểm. [Mã adapter](../benchmark/baselines/adapters.py) · [Đối chứng](../tests/test_followup.py)

<a id="third-local-profiles"></a>

## Profile cục bộ v3

| Cơ chế | Bổ sung đã kiểm | Giới hạn còn lại |
| --- | --- | --- |
| B9, Paper 1 v2 §4.2 | Chứng cứ hiện hành phát hành bảo lưu gắn grant, đúng hiệu ứng, phiên bản tài nguyên/chính sách, hết hạn và nonce một lần. SQLite kiểm trạng thái rồi ghi hiệu ứng và nonce trong một giao dịch. Kiểm bảo lưu hợp lệ trước thu hồi, từ chối cấp sau thu hồi, lỗi phạm vi/phiên bản/hết hạn và từ chối dùng lặp sau mở lại. | Đối chứng có thời gian và chính sách dẫn xuất hữu hạn. Bộ so sánh chung vẫn dùng P1/P2 đã đăng ký. Bên cấp chứng cứ và nonce nạp trong tiến trình. |
| B10, Paper 2 v1 §5.4–5.7 | Thu hồi niêm phong bản ghi gửi. ACK cần receipt kết thúc tích hợp xác thực cho từng token và rào chắn đúng vật mang ở đích. Đối chứng thiếu receipt, nhầm vật mang, sửa payload. Scheduler độc lập dựng tập token trước thu hồi. | Một kênh và một đích. Kết hợp nhà cung cấp, chứng cứ bền theo thứ tự, receipt commit trước rào chắn, thử cấp lại chứng nhận và 17 ca của tác giả chưa tái lập. |
| B12, Phần 9 §4.8 và Phần 10 §18.15–18.16 | Tính hạn mức theo người nhận và nguồn gốc, loại trùng giữa tổ tiên và epoch. Gắn lại đúng hiệu ứng vẫn giữ kế toán tiết lộ ban đầu. Đích tự từ chối chứng cứ hoặc tay nắm epoch dưới biên. | Phí đơn vị trong chính sách trực tuyến. Ca không cấu hình trần xem như không giới hạn. Sổ bền, cấp quyền suy luận, lưu giữ định danh và thực thi từ xa/ngoại tuyến chưa xác minh. |

Bảo lưu B9 và hạn mức hữu hạn B12 chỉ dùng trong đối chứng riêng. B11 giữ cách IFC bảo thủ đã đăng ký. Bridge v3 (576 lượt) và extension v3 (1.792) có 2.368 ACK cuối hợp lệ, không lỗi chức năng. B10 hoãn ACK 14 và 19 lần, với 28 và 114 bản ghi gửi đã niêm phong, đều có receipt. Kết quả thô khớp v2 ngoài phiên bản ba profile. P1 có 32 so với 12 lượt đọc ở bridge, 70 so với 56 ở extension, tương ứng V0/B11 và B9/B10/B12. Cả năm có 0 vi phạm sau ACK trong so sánh này. Hai lần chạy v3 khớp từng byte. [Bridge](../results/followup/fidelity_v3/bridge_summary.json) · [Extension](../results/followup/fidelity_v3/extension_summary.json) · [Mã v3](../benchmark/baselines/fidelity.py) · [Kiểm thử](../tests/test_baseline_fidelity.py)

B9/B10/B12 tiếp tục là `APPROXIMATION`. Độ trung thực upstream **INCONCLUSIVE**, tuyên bố FENCE trội hơn **NO-GO** trong dữ liệu này. LangGraph dùng cùng registry và biên hiệu ứng. Kết quả suy luận thật có báo cáo riêng. [Pilot Groq](live_pilot_audit.md) · [Tái lập](../RUNBOOK.md)
