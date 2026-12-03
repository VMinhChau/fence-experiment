# Lệnh hủy Temporal Nexus cho biết gì về một lần ghi?

Temporal Nexus đã truyền lệnh hủy từ bên gọi đến bên thực thi trong cả 10 lượt hủy có chờ tác vụ kết thúc. Hai lịch chạy hủy trước khi ghi và hủy sau khi đã ghi kết thúc ở cùng trạng thái và có cùng chuỗi loại sự kiện ở cả hai bên trong 5/5 cặp. Chỉ sổ ghi tại đích cho biết ca nào đã lưu dữ liệu. Kết quả này đo phạm vi của một dạng bằng chứng trên workflow thật chạy cục bộ. Chưa có bằng chứng đủ để mở bài dài.

## Thiết kế

Dùng Temporal CLI 1.6.0, Server 1.30.0 và Go SDK 1.39.0 trên máy cục bộ. Workflow bên gọi giao một Nexus Operation cho workflow ở namespace khác. Workflow bên thực thi gọi một Activity có thể lưu một bản ghi thử vào file JSONL riêng. Activity định kỳ gửi heartbeat, theo dõi tín hiệu hủy, và bật `WaitForCancellation`. Bên gọi dùng `NexusOperationCancellationTypeWaitCompleted` để chờ kết quả hủy của operation, kể cả sau khi ngữ cảnh workflow đã nhận yêu cầu hủy. Đây là cấu hình phối hợp của cả hai bên được lựa chọn cho phép thử. [Vòng đời và hủy Nexus](https://docs.temporal.io/nexus/operations) · [Hướng dẫn Go SDK](https://docs.temporal.io/develop/go/nexus/feature-guide)

Mỗi lượt chờ server ghi `NexusOperationStarted` và Activity báo đã sẵn sàng. Bộ điều phối giữ thứ tự bằng tín hiệu đồng bộ. Khi cần ghi trước lệnh dừng, bộ điều phối đợi Activity ghi và đồng bộ file xong, rồi giữ Activity chưa trả kết quả. Những mốc `stop_requested`, `stop_request_returned` và `caller_closed_observed` cũng được ghi xuống file để xác định thứ tự thực trong từng lượt. Trình chấm độc lập đọc lại các mốc, lịch sử Temporal và nhãn đăng ký cho bốn lịch chạy. Thống kê là số lần lặp lại có kiểm soát trên cùng phiên bản, cấu hình và workload.

Điểm ghi trong phép thử là lần `fsync` thành công cho bản ghi thử. Phản hồi API là mốc hệ điều phối nhận kết quả gọi API. Trạng thái workflow kết thúc đến từ Temporal. Phép thử không cài đặt thu hồi quyền ở bên phát hành quyền, không có rào chặn ghi tại đích và không cấp chứng chỉ quiescence. Các mốc này được ghi riêng để không đánh đồng chúng với ACK của FENCE hay P2. Phạm vi là một Activity biết phối hợp và một đích ghi được kiểm soát, nằm ngoài ma trận CEDAR-01 v1. [Ranh giới bảo đảm của P2](https://arxiv.org/html/2609.21284)

## Kết quả của 20 lượt

| Lịch chạy | Bên gọi | Bên thực thi | Sổ ghi tại đích | Lượt khớp nhãn |
| --- | --- | --- | --- | ---: |
| Chạy bình thường | `Completed` | `Completed` | Một bản ghi trước khi workflow bên gọi đóng | 5/5 |
| `Cancel` khi Activity đang chờ trước pha ghi | `Canceled` | `Canceled` | Không có bản ghi | 5/5 |
| `Cancel` sau khi đã ghi, trước khi Activity trả kết quả | `Canceled` | `Canceled` | Một bản ghi trước yêu cầu hủy | 5/5 |
| `Terminate` bên gọi khi Activity đang chờ | `Terminated` | `Completed` | Một bản ghi sau khi đã xác nhận bên gọi đóng | 5/5 |

Ở hai dòng `Cancel`, bên gọi đều có `NexusOperationCancelRequestCompleted` và `NexusOperationCanceled`. Bên thực thi đều có `ActivityTaskCanceled` và kết thúc `Canceled`. Khi bỏ qua thời gian và chỉ so chuỗi loại sự kiện, hai lịch trùng nhau ở cả hai đầu trong 5/5 cặp. Đây là phép so trên chuỗi loại sự kiện quan sát được, với trường thời gian và nội dung chi tiết ngoài phép so. Mỗi bản ghi đích chỉ ra một lần ghi cụ thể và thứ tự của nó so với yêu cầu hủy.

Ca `Terminate` là đối chứng cho hành vi đã được tài liệu Temporal nêu. Dừng cưỡng bức bên gọi để lại tác vụ Nexus đã giao đang chạy. Phép thử chủ động cho tác vụ tiếp tục sau khi xác nhận bên gọi đã đóng. Giá trị kiểm tra của ca này là xem công cụ thu thập có nhận thấy một lần ghi sau mốc đóng của bên gọi. [Tài liệu về `Terminate`](https://docs.temporal.io/nexus/operations#termination)

## Quyết định nghiên cứu

Khi Activity phối hợp và chưa được phép ghi, hủy gốc có chờ kết thúc đưa hoạt động về trạng thái cuối. Khi bản ghi đã lưu trước hủy, trạng thái hủy xác nhận vòng đời của tác vụ và sổ ghi trả lời việc đã tạo hiệu ứng hay chưa. Cả hai là dữ liệu sẵn có trong phép thử. Chưa có đối chứng cho thấy chúng thiếu bằng chứng dưới một chính sách nghiệp vụ có sẵn, hoặc một phương án mới giải quyết mục tiêu với chi phí thấp hơn. P2 đã tách hủy, thu hồi quyền và rào ghi. AID-Guard đã kiểm tra trường hợp mất kết quả hoặc trạng thái đích không chắc chắn trên hợp đồng API. [P2](https://arxiv.org/html/2609.21284) · [AID-Guard](https://arxiv.org/abs/2608.21159)

Dừng ở mức phép thử nền. Chỉ đánh giá tiếp cho bài dài nếu có quy trình vận hành độc lập buộc ra quyết định về bản ghi sau hủy, nhưng cách hủy gốc có chờ và hồ sơ chuẩn của nơi ghi vẫn thiếu thông tin để ra quyết định đó. Khi có quy trình như vậy, cần cho phương án mới và đối chứng cùng quyền đọc hồ sơ, cùng thanh chắn và cùng mục tiêu, rồi đo tỷ lệ phân loại đúng hoặc chi phí xác minh. Hiện chỉ có một hệ thống workflow thật chạy cục bộ với tác vụ ghi tổng hợp. Kết quả chưa cho biết tần suất hoặc tác động trong vận hành thực tế.

## Chạy lại

Khởi động phiên bản Temporal CLI đã ghim trong một cửa sổ:

```sh
temporal server start-dev --ip 127.0.0.1 --port 17233 --headless --namespace fence-caller --namespace fence-handler
```

Từ thư mục `experiments/temporal_nexus`, đăng ký endpoint một lần cho mỗi máy chủ mới rồi chạy phép thử:

```sh
temporal --address 127.0.0.1:17233 operator nexus endpoint create --name fence-pilot --target-namespace fence-handler --target-task-queue fence-handler
go run . -output /tmp/fence-nexus-observations.json
python3 -B check_observations.py /tmp/fence-nexus-observations.json
python3 -B check_observations.py observations.json
```

[Chương trình chạy](../../experiments/temporal_nexus/main.go) · [Trình kiểm tra ngoại tuyến](../../experiments/temporal_nexus/check_observations.py) · [20 lượt quan sát](../../experiments/temporal_nexus/observations.json)
