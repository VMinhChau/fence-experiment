# Kiểm kê repo trước pilot

Mốc kiểm kê là checkout `b709638`. Một số thay đổi chưa được Git theo dõi đã có sẵn. Bảng phản ánh tình trạng tại mốc này. [Tiến độ hiện hành](../PROGRESS.md)

| Thành phần | Trạng thái | Bằng chứng cục bộ |
| --- | --- | --- |
| CEDAR-01 B5, bộ chấm và bộ chạy test | `IMPLEMENTED` | Bộ CEDAR chạy riêng qua 12 test đơn vị. Mô hình tuần tự có hợp đồng riêng. |
| Vật phẩm FENCE, phép hợp nhãn và kiểm epoch tối thiểu | `PARTIAL` | `authority/fence.py` có các phép cơ bản. Lớp này chưa có giám sát tiến trình ghi, gộp nhánh, cách ly, khôi phục lưu bền và tái tạo chạy thật của bản thảo gốc. |
| Bộ quản lý quyền | `PARTIAL` | `authority/manager.py` có cấp quyền, kiểm quyền, thu hồi và theo dõi epoch. Chú thích kiểu tại mốc này cần Python mới hơn để import theo cách thông thường. |
| Cổng ghi và giám sát PARS | `PARTIAL` | `gateway/commit.py` ghi quyết định adapter và không ghi hiệu ứng bên ngoài. `monitor/pars.py` tái dựng nguồn gốc từ vết cũ. Benchmark cần các sự kiện ACK và ghi hiệu ứng độc lập, có thẩm quyền. |
| Phát lại cơ chế thu hồi đơn giản, epoch và FENCE cũ | `PARTIAL` | `baselines/` và `scenarios/test_canonical.py` có ca dẫn xuất và kiểm lại tham chiếu chuẩn. Lệnh chạy thông thường dừng trước khi thực thi trên Python 3.9. |
| Agent chạy thật | `UNVERIFIED` | `main.py experiment` cũng dừng ở bước import trên Python 3.9. Python hệ thống chưa cài Agent Framework. Phiên bản ghim trong tệp UTF-16 không phản ánh phiên bản đã cài. |
| Bộ lập lịch, ca RevokeRace đã cố định và dữ liệu thô | `MISSING` | `scheduler/scheduler.py` là khung giữ chỗ. Bản thảo gốc liệt kê họ kịch bản và số lượt mục tiêu. Chưa tìm thấy manifest theo ca, lịch xen kẽ hay triển khai gốc. Bảng định lượng trong bản thảo là dự phóng. |
| Bản lưu CEDAR-01 | `UNVERIFIED` đối với RevokeRace | Các tệp JSON và CSV là dữ liệu CEDAR và các thí nghiệm tiếp nối theo chính sách riêng. |

Các lệnh đã chạy bằng Python 3.9.6 hệ thống.

- `python3 -m unittest discover -s experiments/cedar01/tests -v` qua 12/12 test.
- `python3 -m pytest -q` dừng ở bước import vì Python hệ thống thiếu pytest.
- `python3 -m scenarios.test_canonical` và `python3 main.py experiment` dừng khi Python đánh giá chú thích kiểu PEP 604 trong bộ quản lý quyền cũ.
