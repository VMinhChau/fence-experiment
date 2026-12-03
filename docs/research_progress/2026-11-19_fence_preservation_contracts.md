# Bằng chứng hiện hành và lineage của candidate cũ sau thu hồi

**Kết quả nghiên cứu được kiểm chứng trong mô hình:** Có thể đo riêng việc giữ nguyên effect được phép và việc giữ một candidate có nguồn gốc vẫn hợp lệ. Hai lần chạy có thể cho cùng effect và cùng bảng kết quả trên mọi phép thử đầu vào, trong khi việc giữ candidate cũ sau cùng một ACK đòi hỏi hai quyết định ngược nhau. Benchmark dưới đây tái lập khác biệt đó và định lượng thông tin lịch sử mà hợp đồng nghiêm ngặt cần giữ.

## 1. Exact rebind giải quyết pilot QA hiện có

Runner chạy lại **6 trace đã lưu**. Mỗi effect mô phỏng gồm operation, đích và verdict đã mã hóa theo cùng một định dạng. C và D cung cấp bằng chứng mới cho đúng một effect. Sink so toàn bộ byte của effect trước khi kiểm tra epoch hiện hành của bằng chứng. Chỉ record thực thi có thẩm quyền mới cung cấp witness trong mô hình. Đây là phép thử logic một sink của exact rebind, với hợp đồng cho phép bằng chứng mới, độc lập cho effect bất biến. [Runner](../../experiments/claim_provenance/exact_rebind.py) · [Trace pilot gốc](../../experiments/claim_provenance/results/llm_projected.json)

- **5/5 claim `release` cũ đúng được giữ.** Operation, đích, payload và candidate ID được giữ. Digest của effect cũ trùng digest được witness mới ràng buộc.
- **1 candidate mới hợp lệ** thay claim `release` cũ sai. Verdict đổi nên bản cũ bị từ chối ở bước so effect.
- **6/6 claim `quality` cũ bị chặn** vì rule vẫn cần A. **0 effect sai được chấp nhận, 0 lần gọi LLM mới.** Những lần gọi tạo báo cáo ban đầu nằm trong trace cũ. [Kết quả exact rebind](../../experiments/claim_provenance/results/exact_rebind.json)

## 2. Hai hợp đồng cần hai oracle

- **Hợp đồng effect hiện hành.** Có thể tiếp tục candidate cũ nếu tồn tại witness độc lập, còn quyền và chứng minh đúng toàn bộ operation và effect bất biến. Lịch sử tạo candidate vẫn được lưu như cũ.
- **Hợp đồng lineage gốc.** Giữ candidate cũ cần thêm bằng chứng rằng không nguồn nào thực sự được dùng khi tạo candidate đã bị thu hồi. Nếu điều kiện này thiếu, có thể tạo candidate mới từ evidence còn quyền và giữ cùng giá trị hiển thị. Điều này bảo toàn kết quả hiện hành nhưng tạo một candidate mới.

Benchmark đặt hai hợp đồng cạnh nhau để phân biệt yêu cầu của ứng dụng. Nếu lineage gốc là một phần của điều kiện policy hoặc của payload bất biến, witness cho riêng verdict chưa đủ. Sáu ca kiểm soát bao gồm giữ đúng byte, đổi receipt dù verdict hiển thị giống nhau, đổi đích, đổi operation, thiếu witness và witness bị thu hồi sau lúc cấp. [Bộ mô phỏng](../../experiments/claim_provenance/provenance_identifiability.py) · [Kết quả JSON](../../experiments/claim_provenance/results/provenance_identifiability.json)

## 3. Phản ví dụ và cận thông tin

Xét một verdict `ready` nếu ít nhất một nguồn còn trong đầu vào xác nhận đạt. Mỗi nguồn có ba trạng thái `true`, `false` hoặc vắng mặt. Bộ đánh giá có thể đọc một tập nguồn do runtime chọn trước và chỉ đọc tiếp các nguồn còn lại nếu chưa thấy `true`. Ở lần tạo gốc, mọi nguồn đều trả `true`, nên lịch sử chỉ gồm tập được chọn đọc trước. Bảng đầu ra trên **mọi** tổ hợp trạng thái vẫn giống nhau cho mọi lựa chọn tập đọc.

Ví dụ với A và B, candidate thứ nhất thực sự đọc A và candidate thứ hai đọc B. Hai lần chạy đều có danh sách nguồn được cấp `{A, B}`, cùng operation, cùng payload `ready` và cùng bảng kết quả nếu thay hoặc bỏ nguồn khi chạy lại. Sau thu hồi A, B chứng minh đúng effect `ready` cho cả hai candidate. Theo hợp đồng lineage gốc, chỉ candidate đã đọc B được giữ. Một phương pháp chỉ nhận các quan sát chung buộc phải trả cùng quyết định cho cả hai. Nếu chấp nhận với xác suất `p`, nó chấp nhận sai ở ca đọc A với xác suất `p` và chặn nhầm ở ca đọc B với xác suất `1-p`.

**Cận trên và dưới khớp nhau trong họ ca này.** Gọi `k` là số tập nguồn có thể được dùng trong lần tạo một claim và `m` là số claim có thể chọn tập nguồn độc lập. Có `k^m` lịch sử. Hai lịch sử bất kỳ khác nhau ở một claim, và tồn tại một root nằm trong đúng một trong hai tập nguồn của claim đó. Thu hồi root này làm quyết định giữ claim khác nhau. Vì vậy, nếu root tương lai có thể là bất kỳ root nào và mọi quyết định đều phải đúng, thông tin lịch sử tin cậy phải phân biệt đủ `k^m` trạng thái. Cận dưới là `ceil(log2(k^m))` bit, và chỉ số của vector các tập đọc đạt cận đó trong cách mã hóa lý tưởng. Bảng đầu ra của mọi phép can thiệp không thay đổi cận. Chữ ký, khóa định danh và chi phí thu thập lineage nằm ngoài phép đếm này.

- Nếu mỗi claim dùng đúng một trong `n` nguồn thì `k = n`. Bốn nguồn và ba claim cần ít nhất **6 bit**.
- Nếu mỗi claim có thể dùng bất kỳ tập khác rỗng nào thì `k = 2^n − 1`. Bốn nguồn và ba claim có **3.375 lịch sử** và cần ít nhất **12 bit**.

## 4. Kết quả chạy xác định

Runner kiểm tra **3.069 phép đánh giá đầu ra** trên toàn miền giá trị và trạng thái vắng mặt, cùng **6/6** ca kiểm soát exact envelope. Họ một nguồn gồm 12 cấu hình và 3.436 quyết định xét lại claim cũ. Họ mọi tập khác rỗng gồm 9 cấu hình và 45.966 quyết định. Mỗi quyết định tương ứng một lịch sử, một lần thu hồi giả lập và một claim. Hai họ bao phủ các không gian riêng để khảo sát hai cận.

Ở họ mọi tập khác rỗng, oracle lineage yêu cầu giữ **21.294** claim cũ và chặn **24.672** claim cũ. Số liệu là đếm vét cạn trong fixture. [Kết quả JSON](../../experiments/claim_provenance/results/provenance_identifiability.json)

| Cách xử lý | Claim cũ giữ đúng theo lineage | Claim cũ chấp nhận sai nếu áp hợp đồng lineage | Claim cũ hợp lệ bị chặn | Candidate mới hợp lệ |
| --- | ---: | ---: | ---: | ---: |
| Theo toàn bộ nguồn đã cấp | 0 | 0 | 21.294 | 0 |
| Giữ nếu chạy lại cho cùng verdict | 21.294 | 24.672 | 0 | 0 |
| Exact rebind theo hợp đồng effect | 21.294 | 24.672 | 0 | 0 |
| Kiểm witness hiện hành và chỉ số lineage được runtime ghi | 21.294 | 0 | 0 | 0 |
| Replay từ nguồn còn quyền | 0 | 0 | 21.294 | 45.966 |

Exact rebind giữ **45.966/45.966 effect hợp lệ theo hợp đồng effect hiện hành** với 0 vi phạm hợp đồng đó. Con số 24.672 đo việc đổi sang yêu cầu lineage gốc trong khi vẫn dùng cùng quyết định chấp nhận. Đây là chênh lệch giữa hai yêu cầu, và không phải lỗi của P2 trong phạm vi hợp đồng của bài.

## 5. Phạm vi đóng góp và đối chiếu prior work

- **P1 v2 và P2** đã nghiên cứu bằng chứng hiện hành cho effect chính xác và exact rebind với witness độc lập. Benchmark dùng lại những ý tưởng đó làm đối chứng. Phép thử QA xác nhận chúng đủ khi rule đã cung cấp C và D. [P1 v2](https://arxiv.org/abs/2607.10487v2) · [P2](https://arxiv.org/abs/2609.21284)
- **ResidualAuth** cũng dùng lịch sử không phân biệt được và cận thông tin sau thu hồi. Bài toán của họ là trạng thái ủy quyền và lịch sử cạnh delegation. Họ ca ở đây giữ nguyên quyền hiện hành và hàm đầu ra, rồi thay lịch sử đọc của candidate. Kỹ thuật lập luận phân biệt trạng thái đã có prior work. [ResidualAuth](https://arxiv.org/abs/2609.08062)
- **Provenance và attribution** đã phân biệt output được bằng chứng hỗ trợ với quá trình thực sự sinh ra output. Nghiên cứu về forgetting cũng đánh giá khả năng xây lại trạng thái theo một lịch sử không có nguồn bị thu hồi. Benchmark ở đây áp dụng sự phân biệt đó vào adjudication candidate cũ, tách phép đo giữ identity khỏi việc tạo lại cùng kết quả, và đưa ra cận đếm cho một họ có sẵn các witness thay thế. [Implicit provenance](https://homepages.inf.ed.ac.uk/opb/papers/TODS2008.pdf) · [Citation faithfulness](https://arxiv.org/abs/2412.18004) · [Selective Replay](https://arxiv.org/abs/2609.04875)

**Claim có thể bảo vệ trong phạm vi hiện tại:** một benchmark với hai oracle và một cận chặt cho thông tin lineage cần giữ khi hỗ trợ mọi lần thu hồi một root trong họ fixture đã nêu. Kết quả là một ứng viên đóng góp về mô hình và đánh giá. Việc xác nhận tính mới ở cấp công bố cần đối chiếu sâu hơn với các bài về provenance và trạng thái sau thu hồi. Mô hình cung cấp ground truth bằng log đọc tin cậy. Việc thu lineage nội bộ cho output LLM tự do vẫn là câu hỏi mở.

## Chạy lại

Từ thư mục gốc repo, dùng Python 3 và thư viện chuẩn.

```sh
python3 -m experiments.claim_provenance.exact_rebind
python3 -m experiments.claim_provenance.provenance_identifiability
```

Lệnh đầu dùng các phản hồi LLM đã ghi trong pilot. Lệnh sau vét cạn fixture xác định. Cả hai ghi JSON vào `experiments/claim_provenance/results/` và hỗ trợ `--output PATH`.
