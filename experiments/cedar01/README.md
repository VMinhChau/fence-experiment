# CEDAR-01 — B5 và bộ chấm độc lập

Gói này là thí nghiệm xác định, chạy riêng với triển khai FENCE hiện có.

<a id="model"></a>

## Mô hình

- `E_A`, `E_B` và `E_C` là các phê duyệt độc lập ở epoch 0 của ba nguồn quyền A, B và C.
- Chỉ được phát hành D1 khi ít nhất hai nguồn độc lập đồng ý.
- D2 chỉ phụ thuộc vào E_C.
- B5 là đối chứng do repo xây dựng từ các nghiên cứu trước. B5 kiểm quyền tại đích theo đúng thao tác và hiệu ứng, tính lại có chọn lọc dựa trên tập nhãn quyền và giữ quyết định nếu căn cứ của nó vẫn còn hiệu lực.
- Bộ chấm đọc bằng chứng thực sự đã dùng từ vết chạy, dựng lại biên đã xác nhận từ các sự kiện rồi kiểm quy tắc quyết định một cách độc lập. Nó không dùng tập nhãn hay biên do B5 khai báo.

Mô hình gồm một tiến trình và một đích được bảo vệ. B5 dừng ở mức đối chứng trừu tượng. Việc triển khai P1, P2 và REVISE, trạng thái quiescence phân tán, sự cố, kênh ngoài và môi trường chạy LLM đều nằm ngoài phạm vi mô hình.

<a id="run"></a>

## Chạy thử

Chạy từ thư mục gốc của repo.

```bash
python3 -m unittest discover -s experiments/cedar01/tests -v
python3 -m experiments.cedar01 --all
```

Runner ghi `results/cedar01_b5_all.json` và `results/cedar01_main_trace.csv`.

<a id="checkpoint-evaluation-artifact"></a>

## Gói tái lập đánh giá checkpoint

Dùng Python chuẩn để kiểm các vết lưu trữ từ thư mục gốc của repo.

```bash
python3 -m experiments.cedar01.checkpoint_artifact
python3 -m experiments.cedar01.checkpoint_retention_audit
```

Lệnh đầu kiểm sổ và các vết đối chứng. Lệnh thứ hai tính lại kết quả chính của bản thảo Paper 2 trong dự án. Từ bản ghi commit hiện hành đã ký, có 16 nhãn về việc giữ ứng viên gốc ở mức bất định. Khi có biên nhận đọc gốc hoặc quyền đáng tin tại lúc phê duyệt, bộ kiểm xác nhận tám lượt giữ ứng viên gốc và loại tám lượt còn lại. Trong bộ OpenHands công khai riêng, 15 lượt phục hồi dùng lại cùng Git revision và 0 lượt giữ hiệu ứng gốc.

[Bản thảo Paper 2 của dự án](../../docs/research_progress/2026-11-20_paper2_checkpoint_evaluation.md) mô tả các đợt đã đăng ký, phép kiểm chữ ký tùy chọn và cách phát lại runtime.

Thí nghiệm phát hành Git cục bộ ghi thẻ phát hành thật vào các kho bare tạm thời. Sau một hoặc hai lần gắn lại quyền, nó so sánh reflog phát hành, quyền liền trước, toàn bộ lịch sử cấp quyền và biên nhận đọc gốc. Cần Python chuẩn và Git hỗ trợ `git init --ref-format=files`.

```bash
python3 -m experiments.cedar01.git_release_audit --output /tmp/fence-git-release-audit.json
```

Thí nghiệm in-toto dùng bộ xác minh gốc trên sơ đồ layout đã mô tả, thay đổi có kiểm soát người ký được phép ở bước clone ban đầu hoặc cập nhật phiên bản. [Phụ thuộc tùy chọn và lệnh phát lại in-toto](../../docs/research_progress/2026-11-20_paper2_checkpoint_evaluation.md#artifact-verification)
