# Tái lập pilot xác định RevokeRace-SE

Chạy từ thư mục gốc repo. Hướng dẫn pilot này dùng Python 3.9 trở lên và các thư viện chuẩn cùng mô-đun FENCE gốc. Runner chính khi đó chọn cấu hình mặc định `v3`. Dùng `--profile v1` để tái lập các đợt `strict-v1` và `access-v1` đã lưu. [Thiết lập hiện hành](../../../../RUNBOOK.md)

```bash
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s experiments/cedar01/tests -v
python3 -B -m benchmark.runner --suite smoke
python3 -B -m benchmark.runner --suite pilot --policy P1 --profile v1
python3 -B -m benchmark.runner --suite pilot --policy P2 --profile v1
python3 -B -m benchmark.runner --suite pilot --baseline fence
python3 -B -m benchmark.runner --suite pilot --family F5
python3 -B -m benchmark.metrics.aggregate --batch strict-v1 --batch access-v1
```

Đặt `--output /tmp/revokerace` và chọn `--batch` riêng để lưu lần mới tách khỏi dữ liệu lưu trữ. Runner từ chối ghi đè đợt thô đã có. Lệnh tổng hợp mặc định đưa từng đợt pilot vào riêng, giữ tách hai chính sách và giữ nguyên JSONL. Manifest ghi mã ca, seed, phiên bản Python và SHA-256 của mã thực thi có sẵn lúc chạy.

Pilot theo cấu hình hiện hành tại mốc báo cáo đã chạy cả hai chính sách bằng runner chính. Thư mục dữ liệu thô có bản ghi từng lượt và manifest. Thư mục vết có lượt gửi đã niêm phong, biên nhận kết thúc và chứng cứ gắn lại quyền của B10. [P1](../../../../results/followup/direct_v3/raw/direct-v3-p1.jsonl) · [P2](../../../../results/followup/direct_v3/raw/direct-v3-p2.jsonl) · [Chỉ số](../../../../results/followup/direct_v3/processed/metrics.csv)

Lệnh sau chạy riêng một ca dùng chứng cứ thay thế cho đúng hiệu ứng.

```bash
python3 -B -m benchmark.runner --suite pilot --baseline paper2 \
  --case F6-02 --seed 0 --policy P1
```

Khi chạy cùng cấu hình và tên đợt vào thư mục đầu ra độc lập, JSONL và vết từng lượt khớp từng byte. Các chỉ số tổng hợp cần thời gian dịch vụ thật chưa được đo. `--suite full` dừng ở cổng nghiên cứu vì thiếu bộ ca đăng ký đầy đủ và chưa xác minh độ trung thực upstream. Pilot chưa tạo đủ bằng chứng để mở rộng. Nếu đã cài pytest, `python -m pytest tests/` phát hiện được cùng bộ test benchmark. Môi trường kiểm lúc đó dùng `unittest` vì chưa cài pytest.
