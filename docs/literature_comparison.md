# FENCE — Đối chiếu nghiên cứu liên quan và kiểm chứng khoảng trống

**Ngày cập nhật** 15-11-2026  
**Dự án** *Revocation That Sticks: Post-Acknowledgment Authority Revocation across Agent Memory, Caches, Branches, and Tool Queues*  
**Loại tài liệu** Ghi nhận kết quả đối chiếu tài liệu và quyết định nghiên cứu. Xem [báo cáo tổng hợp benchmark](../reports/benchmark_results_summary.md) để biết kết quả thực nghiệm.

<a id="1-executive-summary"></a>

## 1. Tóm tắt kết luận

Các hướng như kiểm tra quyền tại thời điểm commit, xác nhận thu hồi sau khi dựng hàng rào, căn cứ cấp quyền dạng AND/OR, giữ lại công việc có căn cứ độc lập và tính toán lại có chọn lọc đều có tiền lệ. **Chưa xác nhận được tính mới của FENCE ở các cơ chế này.** CEDAR-01 hiện là kịch bản kiểm tra tính đúng đắn. Để trở thành phản ví dụ với nghiên cứu trước, kịch bản phải cho thấy một bảo đảm của nghiên cứu đó không giữ được dù các giả định đều thỏa.

Ứng viên cần kiểm chứng tiếp là cách theo dõi đúng nguồn gốc cấp quyền của nội dung qua biến đổi LLM và tác động của nguồn gốc bị thiếu hoặc sai đến phục hồi có chọn lọc. Một số công trình đã giải quyết những phần quan trọng của bài toán nguồn gốc.

**Thay đổi so với báo cáo 01-11-2026**

1. **P1 được đối chiếu theo arXiv v2, ngày 31-10-2026.** Cơ chế trọng tâm là kiểm tra quyền tại thời điểm commit (CTA) bằng **CommitGate**. Cơ chế cần một căn cứ đầy đủ, còn hiệu lực và khớp đúng tác động tại đích thực thi. CommitGuard và số liệu 54 tác vụ/270 lượt là của v1. [P1-v2, tóm tắt, §§3–4]
2. **REVISE (09-2026)** phục hồi workflow DAG theo quan hệ phụ thuộc khi có sửa đổi trong lúc chạy. Cơ chế tính lại có chọn lọc, giữ phần còn hợp lệ và kiểm tra lại khi commit. Bài có thử sửa đổi liên tiếp và các thứ tự xen kẽ giữa sửa đổi với commit. Bảo đảm giới hạn trong một tiến trình. [REVISE, §§3–4]
3. **PACMI (10-2026), Memory Provenance Laundering/PPMF, GenProve và AuthGraph** cung cấp bằng chứng về các bài toán nguồn gốc đã được nghiên cứu. Xem danh mục nguồn cuối tài liệu.
4. **Đổi căn cứ cấp quyền (rebind)** trong P2 giữ nguyên thao tác chuẩn hóa và đầy đủ mô tả tác động (effect envelope). Khi việc bỏ bằng chứng làm đổi payload hoặc quyết định, cần tính lại để tạo một phương án mới. [P2, §4.2]
5. **Khoản cấp quyền phái sinh có thời hạn** trong P1 v2 có thể tiếp tục hiệu lực đến hạn dù quyền nguồn đã bị thu hồi. Muốn thu hồi tức thời cần reservation có thể bị thu hồi hoặc quy trình commit có phối hợp. [P1-v2, §4.2]

<a id="2-scope-và-tiêu-chí-so-sánh"></a>

## 2. Phạm vi và tiêu chí so sánh

Bài toán đang xem xét cho FENCE

> Sau khi việc thu hồi được xác nhận, mọi lần commit mới được bảo vệ phải dùng quyền còn hiệu lực. Hệ thống cần giữ đúng phần công việc có quyền độc lập và tính lại các quyết định nghiệp vụ bị ảnh hưởng khi có thể.

Có hai lớp kiểm tra độc lập.

- **An toàn cấp quyền khi commit.** Kiểm quyền, phiên bản tiền đề, ràng buộc với đúng tác động, căn cứ cấp quyền và đích thực thi tại thời điểm commit theo chính sách đã công bố.
- **Tính đúng đắn của quyết định.** Kiểm đầu ra được tạo lại từ bằng chứng hiện được phép và thỏa quy tắc nghiệp vụ. Kết luận về tính đúng thực tế và tính đúng nghiệp vụ cần bằng chứng riêng ngoài kiểm tra quyền.

Bảo đảm áp dụng cho commit được bảo vệ qua đích thực thi đã đăng ký. Tác động vật lý đã được tiếp nhận trước hàng rào có thời điểm riêng. Mô hình chỉ xét ngăn commit mới và không giả định có thể hoàn tác tác động không thể đảo ngược.

<a id="3-core-papers-cơ-chế-assumptions-giới-hạn"></a>

## 3. Cơ chế, giả định và giới hạn của các bài chính

<a id="p1-v2--temporary-authority-permanent-effects-commit-time-authorization-for-llm-agents"></a>

### P1 v2 — *Temporary Authority, Permanent Effects: Commit-Time Authorization for LLM Agents*

- **Nguồn** Igor Santos-Grueiro, arXiv:2607.10487v2, 31-10-2026. [Tóm tắt](https://arxiv.org/abs/2607.10487v2) · [Toàn văn](https://arxiv.org/pdf/2607.10487v2).
- **Mục tiêu** Chỉ cho commit khi có ít nhất một căn cứ đầy đủ và còn hiệu lực cho đúng tác động. Căn cứ có dạng `grant ∧ current premises ∧ ready dependencies ∧ exact-effect binding ∧ eligible path`.
- **Cơ chế** CommitGate xét nhiều căn cứ ứng viên và dùng trọn vẹn một căn cứ. Đích thực thi kiểm tra căn cứ hoặc tiêu thụ quyền phái sinh dùng một lần trong cùng thao tác nguyên tử với tác động.
- **Giả định** Đích thực thi được bảo vệ, chính sách khai báo đủ điều kiện, bên cấp quyền đáng tin và bằng chứng được xác thực. Tác động đi vòng đích, quan hệ phụ thuộc thiếu trong chính sách, tính đúng của nội dung và khả năng phục hồi thành công nằm ngoài bảo đảm.
- **Ý nghĩa với FENCE** Reservation liên dịch vụ `q` có thể còn hiệu lực đến hạn sau khi quyền nguồn bị thu hồi. Để áp dụng PARS với chính sách thu hồi tức thời, xác nhận thu hồi và hàng rào cần bao phủ reservation liên quan, hoặc phải dùng reservation có phối hợp hay có thể thu hồi.
- **Phục hồi** P1 chặn commit hoặc tiếp nhận phương án mới do ứng dụng cung cấp. Việc tính lại quyết định nghiệp vụ thuộc về ứng dụng.
- **Thực nghiệm v2** Gồm 17 advisories cố định, nhiều workload về dịch vụ, giao dịch và môi trường thực thi cùng các chứng minh. Số liệu 54 tác vụ/270 lượt thuộc v1. [§§4–6]

<a id="p2--authorization-revocation-for-long-running-ai-agents-root-scoped-quiescence-under-delegation-and-asynchronous-execution"></a>

### P2 — *Authorization Revocation for Long-Running AI Agents: Root-Scoped Quiescence under Delegation and Asynchronous Execution*

- **Nguồn** Genliang Zhu và Chu Wang, arXiv:2609.21284v1, 18-09-2026. [Toàn văn](https://arxiv.org/html/2609.21284).
- **Mục tiêu** Xác nhận trạng thái đã chặn mọi đường tiếp tục dùng quyền gốc đã thu hồi trong hệ thống có ủy quyền, đối tượng mang quyền bất đồng bộ (carrier), kênh, hàng đợi và đích được bảo vệ. Bài gọi trạng thái này là *root-scoped quiescence*.
- **Cơ chế** Ngừng hiệu lực epoch của quyền gốc (root cut), dựng hàng rào bền vững tại từng đích, kiểm độ đầy đủ của carrier và danh mục, kiểm kê token trên kênh, theo dõi mốc hiệu lực phía nhà cung cấp và cấp chứng chỉ quiescence. Căn cứ tối tiểu dạng AND/OR cho phép đổi sang căn cứ độc lập.
- **Mốc xác nhận** Root cut là bước ngừng hiệu lực quyền gốc. Chứng chỉ quiescence chỉ được cấp khi đủ hàng rào, đã xác định phạm vi phụ thuộc khép kín và có đủ kiểm kê cùng bằng chứng.
- **Đổi căn cứ nguyên tử** `W'` phải đủ, đang có hiệu lực và loại trừ quyền gốc đã thu hồi. Thao tác và mô tả tác động giữ nguyên. Nếu chuyển từ `f(A,B,C)` sang `f(B,C)` làm đổi giá trị hoặc payload, đó là một phương án mới.
- **Giả định chính** A4 về độ đầy đủ của nguồn gốc và căn cứ, A5 về hàng rào ở đích, A6 về độ đầy đủ của danh mục, A7 về kiểm kê kênh, A8 về đổi căn cứ nguyên tử và A9 về trạng thái bền vững, đơn điệu. Thiếu dữ liệu hoặc có dữ liệu không kiểm chứng được thì trạng thái là `INDETERMINATE`.
- **Thực nghiệm** Sổ cái logic không dùng nhà cung cấp bên ngoài, 17 ca đã đăng ký và 44 kiểm tra biến thể ngữ nghĩa. Phạm vi thực nghiệm trực tiếp dừng ở sổ cái logic.

<a id="revise--validity-guided-recovery-for-online-revisions-in-agent-workflows"></a>

### REVISE — *Validity-Guided Recovery for Online Revisions in Agent Workflows*

- **Nguồn** Ruoling Qi và cộng sự, arXiv:2609.00643v1, 01-09-2026. [Toàn văn](https://arxiv.org/html/2609.00643).
- **Mục tiêu** Giữ phần công việc còn hợp lệ và tính lại phần bị ảnh hưởng bởi sửa đổi trong khi workflow DAG đang chạy.
- **Cơ chế** Ghi nhận phần dữ liệu đã đọc và điều kiện rẽ nhánh, lan truyền mất hiệu lực theo DAG và chọn các thao tác vòng đời `cancel / avoid / recompute / continue / reuse`. Khi nguồn gốc không rõ, cơ chế tính lại đoạn sau hoặc khởi động lại. Nhật ký phiên bản và khóa chung để tuần tự hóa sửa đổi với commit cho phép kiểm tra lại khi commit. Tác động từ công cụ được đưa qua bước chuẩn bị.
- **Đánh giá** Gồm 300 lượt với sửa đổi liên tiếp, cả hai thứ tự của cuộc đua giữa sửa đổi và commit, nguồn gốc không rõ và thay đổi nhánh điều khiển. Bài báo ghi nhận kết quả khớp oracle dùng phiên bản mới nhất và không có đầu ra hay tác động lỗi thời trong các lượt này. Phần đánh giá lớn hơn có nhiều workload phục hồi workflow.
- **Giới hạn** Chứng minh áp dụng cho tính hợp lệ và an toàn tác động trong một tiến trình, với bộ điều hợp và khả năng quan sát quan hệ phụ thuộc. Đồng thuận phân tán, phục hồi sự cố và quiescence theo quyền gốc nằm ngoài phạm vi. `effectSafe` thuộc ngữ nghĩa hợp lệ của REVISE.

<a id="selective-replay--forgetting-without-restarting-execution-state-unlearning-for-stateful-llm-agents"></a>

### Phát lại có chọn lọc — *Forgetting Without Restarting: Execution-State Unlearning for Stateful LLM Agents*

- **Nguồn** Chao Yao và cộng sự, arXiv:2609.04875v1, 04-09-2026. [Toàn văn](https://arxiv.org/html/2609.04875).
- **Mục tiêu** Tái tạo trạng thái thực thi như thể agent chưa từng thấy thông tin cần quên.
- **Cơ chế** Dùng nguồn gốc để tìm điểm thông tin đi vào, khôi phục checkpoint và phát lại đoạn sau với thông tin đã được loại bỏ. Quá trình có thể tái tạo trạng thái dẫn xuất qua bộ đệm, bộ nhớ và môi trường thực thi agent.
- **Giới hạn** Cần môi trường có thể phát lại và quan sát đủ ổn định. Hàng rào cấp quyền theo quyền gốc và hoàn tác tác động bên ngoài đã commit nằm ngoài phạm vi.

<a id="4-adjacent-provenance-work"></a>

## 4. Nghiên cứu liên quan về nguồn gốc thông tin

| Công trình | Đã thực hiện | Phần cần bằng chứng riêng |
|---|---|---|
| **PACMI** — arXiv:2610.05732 (2026) | Đồ thị nguồn gốc bộ nhớ có kiểu, lan truyền mất hiệu lực, dàn trạng thái hợp lệ, kiểm tra tiền đề và giữ bộ nhớ lịch sử. Đánh giá 100 ca cập nhật bộ nhớ/300 truy vấn. | Thu hồi quyền đến commit có tác động được bảo vệ. Các cạnh phụ thuộc được cung cấp trước lần cập nhật nên việc tự suy ra toàn bộ nguồn gốc qua biến đổi LLM bất kỳ vẫn cần kiểm chứng. |
| **Memory Provenance Laundering / PPMF** — arXiv:2607.29167 (2026) | Nền tảng giữ thông tin về nguồn và độ tin cậy qua gộp bộ nhớ. Hành động được kiểm soát theo quyền của bộ nhớ. | Bảo đảm tổng quát về căn cứ ngữ nghĩa của mọi quyết định tổng hợp qua nhiều bước biến đổi. |
| **GenProve** — ACL 2026 | Ghi nguồn gốc mức câu khi sinh văn bản (`Quotation`, `Compression`, `Inference`) và xây dựng tập đánh giá. | Giao thức thu hồi quyền gốc và commit nguyên tử. Việc dùng nguồn gốc văn bản làm căn cứ cấp quyền cần một quy tắc riêng. |
| **AuthGraph** — arXiv:2605.26497 (2026) | Đối chiếu nguồn gốc thực thi với đồ thị cấp quyền từ ý định người dùng để xử lý prompt injection tại nguồn tham số và lời gọi công cụ. | Bảo đảm thu hồi hoặc quiescence qua carrier bất đồng bộ và phục hồi đúng trạng thái sau xác nhận. |

Cột cuối ghi lại những phần cần kiểm chứng thêm dựa trên bằng chứng đã xem.

<a id="5-comparative-matrix-cho-fencecedar-01"></a>

## 5. Đối chiếu các cơ chế với FENCE và CEDAR-01

| Năng lực | P1 v2 | P2 | REVISE | Phát lại có chọn lọc | PACMI và nghiên cứu nguồn gốc |
|---|---|---|---|---|---|
| Quyền hiện hành cho đúng tác động khi commit | Đóng góp chính | Hàng rào tại đích và căn cứ được chọn | Kiểm lại tính hợp lệ nếu quyền được mô hình hóa thành sửa đổi | Ngoài bảo đảm chính | Ngoài bảo đảm chính |
| Quiescence sau khi ngừng quyền gốc qua carrier và kênh | Ngoài bảo đảm chính | Đóng góp chính | Chưa có chứng minh | Chưa có chứng minh | Chưa có chứng minh |
| Căn cứ cấp quyền có lựa chọn OR và điều kiện AND | Nhiều căn cứ hoàn chỉnh thay thế nhau | Các tập căn cứ tối tiểu kèm bằng chứng | Quan hệ phụ thuộc dữ liệu và điều khiển | Phát lại dựa vào nguồn gốc | Cạnh có kiểu hoặc trích dẫn |
| Đổi căn cứ, giữ nguyên tác động | Căn cứ còn hiệu lực có thể đủ cho đúng tác động | Đổi căn cứ nguyên tử cho cùng tác động | Dùng lại phần việc hợp lệ | Ngoài phạm vi giao thức | Ngoài phạm vi giao thức |
| Tính lại có chọn lọc trong workflow | Ứng dụng hoặc agent cung cấp phương án mới | Tính lại nghiệp vụ thuộc ứng dụng | Đóng góp chính | Phát lại theo giả định thông tin đã bị loại | Vô hiệu hóa, truy xuất hoặc sửa bộ nhớ |
| Nhiều lần vô hiệu hóa trong lúc tính toán | Commit nguyên tử bảo vệ bước cuối | Hàng rào và trạng thái quyền gốc đơn điệu | Đã thử sửa đổi liên tiếp | Có thể phát lại tiếp và cần hàng rào ở commit | Ngoài trọng tâm kiểm tra |
| Bảo toàn công việc | Dùng căn cứ hoàn chỉnh thay thế | Giữ phần có căn cứ độc lập | Dùng lại nhánh ngang hàng còn hợp lệ | Giữ đoạn đầu hoặc trạng thái còn nguyên hiệu lực | Giữ hiệu lực cho bộ nhớ độc lập hoặc lịch sử |
| Theo dõi đúng phụ thuộc ngữ nghĩa của mệnh đề do LLM sinh tùy ý | Cần chính sách và bằng chứng từ ứng dụng | Giả định A4 về độ đầy đủ | Cần quan sát dữ liệu và điều kiện đã đọc. Thiếu dữ liệu thì xử lý bảo thủ | Cần nguồn gốc để tìm điểm thông tin đi vào | Có các cách theo dõi cụ thể. Chưa kiểm chứng tính tổng quát |

“Đóng góp chính” chỉ bảo đảm trong mô hình và giả định của bài tương ứng. CEDAR-01 cần được đánh giá riêng.

<a id="6-cập-nhật-trạng-thái-ba-gap-ban-đầu"></a>

## 6. Trạng thái ba khoảng trống ban đầu

| Hướng | Bằng chứng đến 15-11-2026 | Quyết định |
|---|---|---|
| **A. Ngữ nghĩa phụ thuộc cấp hiện vật** | Đã có AND/OR, bằng chứng cấp quyền và khả năng giữ phần độc lập. Cách theo dõi nguồn gốc cấp quyền qua biến đổi ngữ nghĩa còn là giả thuyết. Cần đối chiếu PACMI, PPMF, GenProve, AuthGraph, duy trì tính đúng của tri thức và IFC. | **Giữ để kiểm chứng thêm.** Tính mới chưa được xác lập. |
| **B. Ngữ nghĩa xác nhận thu hồi và hàng rào ghi** | P2 đã có bước ngừng quyền gốc, hàng rào tại đích, xác định khép kín tập carrier và chứng chỉ quiescence. P1 v2 có commit được bảo vệ bằng thao tác nguyên tử. | **Bỏ khỏi danh sách đóng góp độc lập.** |
| **C. Benchmark sau xác nhận và quyết định dẫn xuất chạy đồng thời** | REVISE đã thử sửa đổi liên tiếp và phục hồi có chọn lọc. P1 v2/P2 bảo vệ quyền. Đối chứng kết hợp có khả năng xử lý CEDAR-01. | **Chồng lấn đáng kể.** Khoảng trống tích hợp riêng cho thu hồi quyền chưa được xác nhận. |

<a id="ghi-chú-về-strict-post-ack-và-derived-reservations"></a>

### Thu hồi tức thời sau xác nhận và quyền phái sinh

Bài kiểm thử cần quy định rõ liệu reservation hoặc quyền phái sinh từ quyền gốc cũ có còn được dùng sau xác nhận thu hồi. P1 v2 cho phép reservation tồn tại đến hạn. P2 yêu cầu chứng chỉ quiescence bao phủ các carrier trong danh mục bằng kiểm kê và hàng rào. Khi hợp đồng thử nghiệm mạnh hơn hợp đồng trong bài báo, hãy ghi rõ sự khác biệt về mốc xác nhận và bảo đảm trước khi diễn giải một lần từ chối hay cho phép commit.

<a id="7-cedar-01-relevance--research-value"></a>

## 7. CEDAR-01 kiểm tra điều gì

- **D1_old** dùng A/B/C. Sau khi thu hồi A và xác nhận, lần thử commit cũ phải bị từ chối tại đích được bảo vệ.
- **D1_new** được tính lại thực sự từ B/C và có thể có payload mới.
- Nếu B bị thu hồi và việc thu hồi được xác nhận trong khi D1_new đang chạy, D1_new phải bị từ chối theo trạng thái cấp quyền mới nhất và oracle ngữ nghĩa.
- **D2** chỉ phụ thuộc C nên tiếp tục dùng và commit được.
- Với đủ dữ liệu phụ thuộc và phạm vi bao phủ, đối chứng kết hợp theo kiểu P1 v2, P2 và REVISE có khả năng vượt ca. Đây là dự đoán theo cơ chế. Cần xem báo cáo thực nghiệm riêng để biết kết quả chạy.

Một ca kiểm chứng nguồn gốc khó hơn có thể đọc `read(A,B,C)` nhưng LLM khai báo sai `support={B,C}`. Kiểm tra có thể cho commit vì nhãn hợp lệ trong khi nội dung vẫn mang thông tin từ A. Ca này khảo sát chi phí và mức tin cậy của giả định nguồn gốc đầy đủ trong P1, P2 và REVISE. Muốn dùng nó làm phản ví dụ cho một bảo đảm của các công trình đó, cần xác nhận rằng ca kiểm thử đáp ứng các giả định của bảo đảm.

<a id="8-quyết-định-và-next-actions"></a>

## 8. Quyết định và các bước ở thời điểm đối chiếu

1. Chốt phiên bản tài liệu dùng cho từng baseline. Dùng đúng số liệu tương ứng với phiên bản của P1.
2. Dùng [đặc tả CEDAR-01](CEDAR-01_specification.md) để cố định quy tắc nghiệp vụ, tác động được bảo vệ, căn cứ cấp quyền, nguồn gốc dữ liệu thực tế, ngữ nghĩa thu hồi và xác nhận, thứ tự sự kiện và trạng thái kỳ vọng.
3. Kiểm trace tất định với một đích trước, sau đó mới thêm lịch xen kẽ đồng thời và ca thiếu nguồn gốc. Chỉ tích hợp LLM sau khi oracle đạt.
4. Đối chứng đề xuất ở thời điểm đó gồm Naïve, kiểm quyền và commit nguyên tử theo P1 v2, quiescence theo P2, phục hồi theo REVISE (ánh xạ thay đổi quyền vào thay đổi phiên bản), phát lại có chọn lọc nếu phù hợp và một đối chứng kết hợp mạnh. Các bản tự triển khai cần được mô tả là bản mô phỏng hoặc bản điều chỉnh.
5. Nếu đối chứng kết hợp vượt ca, đánh giá CEDAR-01 như kịch bản kiểm tra. Hướng kiểm chứng tiếp là độ tin cậy của nguồn gốc qua biến đổi LLM, với dữ liệu nguồn gốc chuẩn độc lập, lỗi bỏ sót và gán nhãn quá mức, cùng đối chiếu PPMF, GenProve và PACMI.
6. Danh sách 150 ca F1–F7 là danh sách thiết kế tại thời điểm này. Tỷ lệ vi phạm và bảo toàn công việc cần được lấy từ báo cáo chạy thực tế.

<a id="9-references-đã-kiểm-tra-nguồn-chính"></a>

## 9. Nguồn chính đã đối chiếu

- **[P1-v2]** Santos-Grueiro, *Temporary Authority, Permanent Effects: Commit-Time Authorization for LLM Agents*, arXiv:2607.10487v2, 31-10-2026. §§3–4, đặc biệt §4.2 về reservation phái sinh, và §5 về đánh giá. [Toàn văn](https://arxiv.org/pdf/2607.10487v2).
- **[P2]** Zhu và Wang, *Authorization Revocation for Long-Running AI Agents: Root-Scoped Quiescence under Delegation and Asynchronous Execution*, arXiv:2609.21284v1, 18-09-2026. §§3.4, 4.2, 4.3, 7. [Toàn văn](https://arxiv.org/html/2609.21284).
- **[REVISE]** Qi và cộng sự, *REVISE: Validity-Guided Recovery for Online Revisions in Agent Workflows*, arXiv:2609.00643v1, 01-09-2026. §§3.1–3.3, 4.1 và Phụ lục A. [Toàn văn](https://arxiv.org/html/2609.00643).
- **[Replay]** Yao và cộng sự, *Forgetting Without Restarting: Execution-State Unlearning for Stateful LLM Agents*, arXiv:2609.04875v1, 04-09-2026. Các mục về phương pháp và giới hạn. [Toàn văn](https://arxiv.org/html/2609.04875).
- **[PACMI]** Wang và cộng sự, *PACMI: Provenance-Aware Cascading Memory Invalidation for Long-Term LLM Agents*, arXiv:2610.05732v1, 05-10-2026. §§1, 3–5 và Phụ lục A. [Toàn văn](https://arxiv.org/html/2610.05732).
- **[PPMF]** Xu và cộng sự, *Memory Provenance Laundering in LLM Agents: A Non-Amplification Firewall for Persistent Memory*, arXiv:2607.29167, 2026. [Tóm tắt](https://arxiv.org/abs/2607.29167).
- **[GenProve]** Wei và cộng sự, *GenProve: Learning to Generate Text with Fine-Grained Provenance*, ACL 2026. [ACL Anthology](https://aclanthology.org/2026.acl-long.228/).
- **[AuthGraph]** Wang, Li và Tian, *Aligning Provenance with Authorization: A Dual-Graph Defense for LLM Agents*, arXiv:2605.26497, 2026. [Tóm tắt](https://arxiv.org/abs/2605.26497).

Các kết luận ở đây giới hạn trong mô hình, giả định của từng công trình và phạm vi các nguồn liệt kê.
