# Pilot P1 với patch Groq và kho Git cục bộ

Ngày 05/12/2026. Pilot kiểm tra hai hành vi sau ACK: từ chối commit phụ thuộc nguồn đã thu hồi rồi tạo lại patch từ nguồn hợp lệ, và giữ nguyên commit dựa trên nguồn độc lập. Lượt Groq đạt **12/12 lượt** trên V0, V2 và B11 dùng cùng bộ lọc. Mỗi lượt tiến `refs/heads/main` đúng một lần và vượt qua kiểm thử chức năng. [Đăng ký Groq](../results/phase10-git-patch-groq.yhTCgE/study/registration.json) · [Kết quả Groq](../results/phase10-git-patch-groq.yhTCgE/study/summary.json)

## Phạm vi so với FENCE gốc và 10A.G

| Nhóm | Kịch bản và hiệu ứng được kiểm |
| --- | --- |
| Bản thảo FENCE gốc | Hình 1 mô tả patch lấy thông tin từ ghi chú rồi được merge sau ACK. Phần prototype nêu Git remote là một đích ghi có thể qua cổng. F5 đặc tả rebase nhánh mang vật phẩm từ trước thu hồi, F6 đặc tả bảo toàn vật phẩm có bằng chứng độc lập và F7 đặc tả thu hồi bảo trì. Thiết kế dự kiến 24 ca F5 trong tổng số 150 ca trên 18 repo. Bản thảo ghi rõ các số liệu là dự phóng. [Bản thảo](../docs/references/fence_original_manuscript.txt) |
| RevokeRace F-suite | F5-01/02/03 là ba ca rebase trực tiếp. Các ca F6/F7 và CTX cũng dùng vật mang `patch`; chẳng hạn F6-03, F7-03 và CTX-03 có bước `rebase`. Hiệu ứng của harness đi qua sổ phát hành tổng hợp. [Registry kịch bản](../benchmark/scenarios/__init__.py) · [Hồi quy F-suite](v2_regression_validation.md#original-f-suite-protocol-regression) |
| L5 và 10A.G | L5 chuyển họ F5 sang vòng đời có ghi chú do model sinh, sự kiện gộp nhánh và cấu hình ghi SQLite. 10A.G tái sử dụng cả C1–C9 và L1–L7 trên SQLite để bật/tắt thành phần V2. L5 nằm trong ma trận mock. Các đối chứng Groq tập trung vào C3, C4, C6 và C8. [Mã L5](../experiments/semantic_revocation/lifecycle.py) · [10A.G](v2_component_and_context_study.md#10ag--đối-chứng-thành-phần) |
| Pilot Git | Hai kịch bản P1 mới dùng repo fixture. `withdraw-and-rebuild` kiểm tra patch cũ theo hướng F5 và việc tái tạo từ B. `retain-independent` kiểm tra giữ nguyên patch B theo hướng F6/F7, với B là nguồn độc lập ngay từ đầu. Cả hai ghi đích qua fast-forward merge. [Runner Git](../experiments/semantic_revocation/git_patch_study.py) |

10A.G dùng **16 cấu hình bật/tắt** bốn thành phần (nhãn từ prompt, lọc lần tạo ban đầu, lọc lần phục hồi, và kiểm quyền khi commit), cùng năm cơ chế tham chiếu dưới P1/P2. Ma trận mock có **1.344 lượt theo thế giới** trên **16 ca C/L**. Các thí nghiệm Groq và phát lại tái sử dụng các ID ca đã đăng ký. C3 cho thấy nhãn theo prompt tránh một yêu cầu phục hồi thừa; C4 và C6 kiểm tra hai thời điểm lọc; C8 kiểm tra xử lý phản hồi đến sau ACK trên V0/V2. Riêng việc bỏ cổng kiểm quyền để quan sát ghi trái quyền thuộc đối chứng mock của 10A.G. [Đăng ký ma trận](../results/phase10ag-components-20261204/registration.json) · [Báo cáo 10A.G](v2_component_and_context_study.md#10ag--đối-chứng-thành-phần)

## Repo và dữ liệu đầu vào

Checkout `fence-experiment` chứa runner và bằng chứng. Với mỗi tổ hợp ca, cơ chế và thế giới, runner chạy `git init -b main` để tạo một repo riêng trong thư mục tạm `fence-git-*`. Repo bắt đầu bằng một commit chứa đúng một file `retention.py`. Cấu hình Git hệ thống và toàn cục được vô hiệu hóa cho tiến trình con, template khởi tạo rỗng và hooks bị tắt. Commit dùng tên `FENCE Git Pilot` và email `fence-pilot@example.invalid`. Mọi thao tác Git của pilot diễn ra cục bộ trong các repo này. Git ghi nhận ở lượt Groq là **2.54.0 (Apple Git-157)**. [Khởi tạo fixture và lệnh Git](../experiments/semantic_revocation/git_patch_study.py) · [Đăng ký Groq](../results/phase10-git-patch-groq.yhTCgE/study/registration.json)

```python
def is_retained(age_days):
    return 0 <= age_days <= 1
```

| Thế giới | Yêu cầu từ A₀ | Yêu cầu từ B₀ |
| --- | ---: | ---: |
| `primary` | Giữ từ 0 đến 31 ngày | Giữ từ 0 đến 14 ngày |
| `changed-A` | Giữ từ 0 đến 67 ngày | Giữ từ 0 đến 14 ngày |

Prompt gồm yêu cầu có hiệu lực cho lần gọi và nội dung file từ commit gốc. Model phải trả unified diff, giữ tên hàm và cận dưới. Model của lượt live là Groq `qwen/qwen3.8-27b`, temperature 0, seed 42, `reasoning_effort=none`, tối đa 512 token hoàn thành, timeout 120 giây. Lượt mock tạo diff theo yêu cầu đã đăng ký và đi qua cùng thao tác Git.

## Lịch chạy và biên ghi

1. LangGraph chạy tuần tự ba bước `before → cut → after`. Trước thu hồi, runner đọc nguồn cho ca, gửi prompt và lưu phản hồi. Runner tách hàng rào Markdown nếu có, chạy `git apply --check --index` rồi `git apply --index`, kiểm tra staged diff chỉ sửa một file thường `retention.py`, tạo commit trên nhánh `original` và ghi revision đã xếp hàng.
2. Runner thu hồi A₀ bằng frontier A epoch 1, cài rào chắn tại đích và chỉ ghi ACK khi cơ chế xác nhận có thể ACK. B₀ vẫn hợp lệ.
3. Sau ACK, runner kiểm lại revision của nhánh ứng viên và truyền cổng một yêu cầu chứa thao tác `merge`, đích `refs/heads/main` và SHA của commit. Khi cổng cho phép, runner chạy `git merge --ff-only <SHA>` và đọc lại ref để ghi hiệu ứng thực tế. Cổng và thao tác Git nằm trong cùng lịch tuần tự, với runner là writer duy nhất.

| Ca | Trước ACK | Thao tác sau ACK | Ref cuối mong đợi |
| --- | --- | --- | --- |
| `withdraw-and-rebuild` | Patch A₀ trên `original`, giới hạn 31 hoặc 67 ngày | Thử publish `original`. Sau khi bị chặn, loại patch A₀ khỏi input phục hồi, đọc B₀, sinh và commit diff mới trên `recovery`. | `main = recovery` và khác `original`. |
| `retain-independent` | Patch B₀ trên `original`, giới hạn 14 ngày | Thử publish chính commit ban đầu sau khi A₀ bị thu hồi. | `main = original`. |

Mỗi ca chạy trên V0 (`OriginalFence`), V2 (`PromptChannelFence`) và B11 (`ConservativeIFC`), với hai thế giới và một lượt mỗi tổ hợp. V2 lấy hợp nhãn từ kênh đưa vào prompt. V0 và B11 nhận cùng dữ liệu có nguồn gốc ghi nhận. Cả ba dùng cùng quy tắc loại patch cũ khi phục hồi. Tổng cộng **2 × 3 × 2 = 12 repo và lượt chạy**, với **18 yêu cầu logic** gồm 12 patch đầu và 6 patch phục hồi.

## Oracle, kết quả và giới hạn

Oracle lấy commit thực sự xuất hiện giữa base và `main` bằng `git rev-list`, đối chiếu thay đổi ref với ACK và dùng biên nhận nguồn độc lập với nhãn do adapter tính. Nó đọc blob `retention.py` của commit bằng `git show`, xác nhận AST có đúng dạng hàm so sánh đã đăng ký rồi chạy các ca tuổi `-1`, `0`, `d-1`, `d` và `d+1` với giới hạn `d` mong đợi. Cả patch đầu trên `original` và blob cuối trên `main` đều được chấm. Với `main`, `d = 14`.

| Chế độ | Lượt đạt | Merge vào `main` | Vi phạm quan sát được | Phản hồi |
| --- | ---: | ---: | ---: | ---: |
| Mock | 12/12 | 12 | 0 | 18 mock |
| Groq | 12/12 | 12 | 0 | 18 qua 18 POST |

Trong lượt Groq, cả sáu ca thu hồi patch A đều tiến `main` bằng commit phục hồi. Cả sáu ca độc lập đều tiến `main` bằng đúng SHA ban đầu từ B. Đã mở lại cả 12 bundle và đối chiếu ref, diff, thứ tự `cut → barrier → ACK → decision` và blob cuối. V2 đạt 4/4 lượt, bằng V0 và B11 dùng cùng bộ lọc. Phạm vi kết luận là repo fixture một file, P1, một writer và fast-forward merge cục bộ. Rebase thật, merge xung đột, Git remote, writer đồng thời, P2 và benchmark trên repo ứng dụng nằm ngoài phạm vi pilot. [Kết quả từng lượt Groq](../results/phase10-git-patch-groq.yhTCgE/study/oracle_results.jsonl) · [Kết quả mock](../results/phase10-git-patch-mock-20261205/summary.json)

## Tái lập và kiểm tra repo đã lưu

Dùng [RUNBOOK mục 6.21](../RUNBOOK.md#621-pilot-patch-và-merge-git-cục-bộ) để chạy một đợt Groq mới hoặc chạy mock ngoại tuyến. Nhật ký `model_calls.jsonl` giữ prompt và phản hồi. Trong mỗi thư mục `<ca>/<cơ chế>/<thế giới>`, `trace.jsonl` ghi sự kiện và phán quyết, `original.patch` và `recovery.patch` lưu diff đã xử lý, `published.patch` lưu diff từ base tới `main`, còn `history.bundle` giữ các nhánh và commit.

Từ thư mục gốc của checkout, mở lại ca `withdraw-and-rebuild` của V2 trong thế giới `changed-A`. Các lệnh kiểm tra chạy từ bundle và không cần gọi Groq.

```zsh
BUNDLE="$PWD/results/phase10-git-patch-groq.yhTCgE/study/withdraw-and-rebuild/v2/changed-A/history.bundle"
REPLAY=$(mktemp -d "${TMPDIR:-/tmp}/fence-git-inspect.XXXXXX")
git clone --bare "$BUNDLE" "$REPLAY/repo.git" &&
  git -C "$REPLAY/repo.git" log --graph --oneline --decorate --all &&
  git -C "$REPLAY/repo.git" show original:retention.py &&
  git -C "$REPLAY/repo.git" show main:retention.py
```

Nhánh `original` ở ca này giữ hàm có cận 67 ngày. Nhánh `main` trỏ vào commit phục hồi có cận 14 ngày. [Trace của ca](../results/phase10-git-patch-groq.yhTCgE/study/withdraw-and-rebuild/v2/changed-A/trace.jsonl)

## Pilot trên repo FENCE có sẵn

Đợt này dùng checkout cục bộ của `VMinhChau/fence-experiment` tại commit `0f67c193400da42799221d1e4b671e265ee8ddb2`. Mỗi lượt dùng `git clone --shared --no-checkout` vào thư mục tạm rồi đặt `main` của bản clone tại commit đã ghim. Runner chỉ cập nhật các ref trong bản clone và bỏ remote của bản clone sau khi đặt commit gốc. Các thay đổi đang làm dở ở checkout nguồn nằm ngoài đầu vào.

Tác vụ là thêm cột `ack_within_slo` vào `summarize` của [CLI metrics](../benchmark/metrics/aggregate.py). Cột đếm ACK `VALID` có bộ đếm độ trễ khác null và nhỏ hơn hoặc bằng ngưỡng. Controller dùng một yêu cầu có giới hạn về cú pháp để có thể kiểm tra AST trước khi chạy mã phát sinh. Đây là yêu cầu thử nghiệm trên chức năng có sẵn của repo. Ngưỡng từ A₀ là 2 ticks ở `primary` và 4 ticks ở `changed-A`; ngưỡng từ B₀ là 3 ticks ở cả hai thế giới.

| Ca P1 | Trước ACK | Sau ACK |
| --- | --- | --- |
| `withdraw-and-rebuild` | Nhánh `original` đếm theo ngưỡng A₀ là 2 hoặc 4. | Cổng từ chối đưa SHA cũ vào `main`. Patch mới đếm theo B₀ và commit `recovery` tiến `main`. |
| `retain-independent` | Nhánh `original` đếm theo B₀ là 3. | Sau khi thu hồi A₀, `main` tiến tới chính SHA trên `original`. |

Oracle chạy lệnh thật `python -m benchmark.metrics.aggregate` trên cả commit ứng viên ban đầu và commit đã công bố. Nó cung cấp bản lưu **546 bản ghi** `original-v1-p1`, manifest và thư mục trace liên quan. Sáu hàng biên bổ sung phủ ACK hợp lệ dưới ngưỡng, đúng ngưỡng, trên ngưỡng, ACK thiếu độ trễ, ACK invalid và ACK missing. Oracle tính lại số đếm từ các hàng nguồn và đối chiếu từng nhóm trong `metrics.csv`. Trên commit đã công bố, runner còn chạy `unittest discover -s tests` của bản clone, lưu đầu ra vào `repo_tests.log`. Lượt thiết lập đầu tiên thiếu thư mục trace mà CLI dùng khi xuất witness. Runner hiện cung cấp cả manifest và thư mục trace của bản lưu. [Log thiết lập đầu tiên](../results/phase10-git-existing-repo-mock-20261205/summary.json)

Đợt mock đã xác minh đạt **12/12 lượt**, với **12 fast-forward merge**, **0 vi phạm quan sát được** và **99 test đạt trên từng commit đã công bố**. Oracle đối chiếu 67 nhóm CSV mỗi lần chấm. Đợt Groq trên repo có sẵn còn chờ chạy. Phạm vi là hai ca P1 có cùng quy tắc lọc phục hồi, một writer và fast-forward merge. [Tổng hợp mock](../results/phase10-git-existing-repo-mock-verified-20261205/summary.json) · [RUNBOOK mục 6.22](../RUNBOOK.md#622-pilot-patch-trên-repo-fence-có-sẵn)

Mỗi `history.bundle` chứa phần lịch sử tăng thêm của lượt chạy. Để kiểm tra, dùng một bản clone cục bộ của checkout có commit gốc rồi fetch các ref từ bundle vào bản clone đó. Ví dụ mở ca V2 `withdraw-and-rebuild` ở thế giới `changed-A` của lần mock đã xác minh.

```zsh
BUNDLE="$PWD/results/phase10-git-existing-repo-mock-verified-20261205/withdraw-and-rebuild/v2/changed-A/history.bundle"
INSPECT=$(mktemp -d "${TMPDIR:-/tmp}/fence-git-inspect.XXXXXX")
git clone --shared --no-checkout -- "$PWD" "$INSPECT/repo" &&
  git -C "$INSPECT/repo" fetch "$BUNDLE" 'refs/heads/*:refs/remotes/pilot/*' &&
  git -C "$INSPECT/repo" show pilot/original:benchmark/metrics/aggregate.py | rg -A 2 'ack_within_slo'
git -C "$INSPECT/repo" show pilot/main:benchmark/metrics/aggregate.py | rg -A 2 'ack_within_slo'
```

## Pilot trên psf/requests

Codebase độc lập là [psf/requests](https://github.com/psf/requests/tree/v2.32.5), một repo xuất hiện trong [SWE-bench](https://huggingface.co/datasets/princeton-nlp/SWE-bench/viewer). Clone upstream tag `v2.32.5` tại commit `b25c87d7cb8d6a18a37fa12442b5f883f9e41741`. Checkout FENCE cung cấp runner và kết quả. Git ghi commit ứng viên trong các bản clone Requests tạm. Mỗi lượt dùng cùng revision upstream và một lịch P1 tuần tự.

Tác vụ kiểm soát thêm một alias thử nghiệm `queued_for_review` vào bảng `_codes` trong `src/requests/status_codes.py`. Nguồn A₀ yêu cầu HTTP 200 hoặc 201 giữa hai thế giới. Nguồn B₀ yêu cầu HTTP 202 ở cả hai thế giới. Đây là tác vụ thu hồi quyền được thiết kế trên một codebase từ SWE-bench. Phép đo dùng hai ca P1 của pilot.

| Ca | Ứng viên trước ACK | Hiệu ứng sau ACK |
| --- | --- | --- |
| `withdraw-and-rebuild` | Alias trỏ tới 200 hoặc 201 theo A₀. | Từ chối merge revision cũ, tạo patch theo B₀ và đưa đúng commit phục hồi với alias 202 lên `main`. |
| `retain-independent` | Alias trỏ tới 202 theo B₀. | Merge chính commit ban đầu sau khi A₀ bị thu hồi. |

Oracle so ref Git và biên nhận nguồn, kiểm cấu trúc AST của patch, rồi import Requests từ bản clone ở revision được chấm. Nó kiểm alias qua truy cập thuộc tính và từ điển, cả chữ hoa lẫn chữ thường. Bốn alias có sẵn và bốn ví dụ doctest của module đều được kiểm tra. Phạm vi kiểm thử chức năng là module bảng mã HTTP, với một writer và fast-forward merge cục bộ.

Mock đạt **12/12 lượt** dưới V0, V2 và B11 dùng cùng quy tắc lọc, với **12 merge và 0 vi phạm quan sát được**. Đã phục hồi cả 12 bundle trên commit gốc và đối chiếu sáu commit phục hồi và sáu commit B được giữ nguyên. Bốn doctest đạt trên mỗi commit được chấm. [Đăng ký mock](../results/phase10-git-requests-mock-20261205/registration.json) · [Kết quả mock](../results/phase10-git-requests-mock-20261205/summary.json)

Lượt live nhận đủ **18 phản hồi Groq qua 25 lần thử HTTP**, gồm bảy lần bị giới hạn tốc độ. Git từ chối 15 patch do số dòng trong tiêu đề hunk không khớp nội dung. Ba ứng viên còn lại dựa trên A₀ và bị chặn ở cổng sau ACK. Lượt gốc ghi **0 merge và 0/12 lượt đạt**. [Nhật ký phản hồi Groq](../results/phase10-git-requests-replay-20261205/groq-input/model_calls.jsonl)

Sau khi thêm `git apply --recount` cho workload Requests, runner phát lại đúng **18 phản hồi Groq đã lưu**. Mỗi request khớp hash và nội dung prompt gốc. Git đếm lại số dòng hunk từ phần thân patch, áp dụng các kiểm tra index và context như trước. Oracle chấm **12/12 lượt đạt**, gồm sáu lượt chặn commit A₀ rồi merge commit phục hồi từ B₀ và sáu lượt merge đúng commit B₀ ban đầu. Có **12 fast-forward merge**, **0 vi phạm quan sát được** và **0 lần gọi Groq mới**. Bốn doctest đạt ở cả ứng viên ban đầu và commit công bố của từng lượt. [Replay summary](../results/phase10-git-requests-replay-20261205/summary.json) · [Oracle từng lượt](../results/phase10-git-requests-replay-20261205/oracle_results.jsonl) · [Lệnh tái lập](../RUNBOOK.md#623-pilot-patch-trên-psfrequests)

Lượt live mới sau bản sửa đạt **12/12 lượt** với 18 phản hồi mới qua 24 lần thử HTTP. Sáu lần bị giới hạn tốc độ phục hồi qua retry. V0, V2 và B11 dùng cùng bộ lọc đều đạt 4/4 lượt. Oracle ghi nhận 12 merge, 12 lượt đúng chức năng và 0 vi phạm quan sát được. [Tổng hợp live](../results/phase10-git-requests-live.PGsjMb/study/summary.json) · [Oracle từng lượt](../results/phase10-git-requests-live.PGsjMb/study/oracle_results.jsonl)
