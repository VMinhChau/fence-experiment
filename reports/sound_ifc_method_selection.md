# Chọn phương pháp kiểm soát luồng thông tin cho V2

| Phương pháp | Kiểm soát liên quan | V2 dùng ý tưởng nào |
| --- | --- | --- |
| The LLMbda Calculus v2 | Tách nhánh và xóa ngữ cảnh, với kết quả không can thiệp xác suất có điều kiện theo ngữ nghĩa riêng của calculus. | Gợi ý dựng yêu cầu mới sau khi cắt các đường không còn quyền. Pilot giữ giao thức thu hồi FENCE gốc và thực hiện cô lập trong mô hình kênh prompt rõ ràng. [Bài báo](https://arxiv.org/pdf/2602.20064v2) |
| APPA v2 | Cô lập nhánh và gắn nhãn luồng thông tin theo một đại số chính sách quyền. | Hữu ích để lý giải cách cô lập trạng thái và giữ nhãn khi chuyển giao. Đại số, gộp nhánh tổng quát và kiểm soát toàn bộ MCP nằm ngoài pilot. [Bài báo](https://arxiv.org/html/2607.24625v2) |
| FIDES | Gắn nhãn workflow và kiểm soát giá trị đưa vào mô hình. | Là cơ sở để kiểm rõ nội dung mô hình được thấy. Ca thử giữ nhãn qua các kênh dẫn xuất và bỏ ngữ cảnh không còn quyền trước khi gọi mô hình. [Bài báo](https://arxiv.org/pdf/2505.23643) |

V2 gắn nhãn từng nguồn rõ ràng và lấy hợp nhãn trên đúng danh sách kênh đã tuần tự hóa. Ghi chú được sinh và bí danh giữ nhãn của nguồn trước đó. Lời gọi đang xử lý giữ tập nhãn tại lúc gửi. Trong yêu cầu tiếp theo, một vật phẩm ngữ cảnh chỉ được đưa vào nếu mọi epoch nguồn áp dụng đều còn dùng được theo chính sách đã đăng ký. Khi tái dẫn xuất sạch, mô hình nhận đúng prompt được phép. Cổng ghi FENCE gốc kiểm tiếp tập nhãn của ứng viên mới.

FENCE gốc đã truyền hợp nhãn trên đồ thị dẫn xuất được ghi. V2 mở ranh giới đồ thị đến đúng thông điệp gửi mô hình và các vật phẩm nguồn, đồng thời lọc ngữ cảnh hết quyền trước khi đưa vào prompt. C3 được lợi khi chỉ phần dữ liệu độc lập đã chọn được ghi. C4 và C6 bỏ cả mục chứa nguồn đã thu hồi. Phương pháp chỉ theo dõi kênh nhìn thấy được. Đặt lại toàn cục là đối chứng mạnh cho cùng phạm vi. [Lập luận theo phạm vi](assumption5_analysis.md) · [Đánh đổi đã quan sát](safety_utility_tradeoff.md)

<a id="why-this-approach-was-selected-for-the-pilot"></a>

## Vì sao chọn cách này cho pilot

Lý do được ghi sau khi kiểm triển khai và vết đã lưu. Pilot xem liệu việc theo dõi đúng prompt gửi mô hình có khép được khoảng trống giữa đầu vào nhìn thấy và tập nhãn FENCE kiểm tại cổng ghi hay không. Bộ chạy quan sát được toàn bộ danh sách thông điệp đã tuần tự hóa, theo dõi nhãn nguồn của từng vật phẩm ngữ cảnh rõ ràng và kiểm soát một đích cục bộ. Giữ giao thức thu hồi và cổng ghi của FENCE giúp phép so sánh tập trung vào thay đổi kết hợp ở bước chọn prompt và lập tập nhãn. [Kế hoạch đánh giá ngữ nghĩa](../SEMANTIC_REVOCATION_EVALUATION_PLAN.md) · [Runner](../experiments/semantic_revocation/runner.py)

- **Theo dõi nguồn gốc qua từng vật phẩm ngữ cảnh.** Ghi chú hoặc bản nháp có thể mang nhãn nguồn đã thu hồi dù prompt tiếp theo không đọc lại nguồn trực tiếp. Lấy tập nhãn của các kênh thực gửi cũng giúp C3 giữ kết quả của phần dữ liệu B đã định sẵn.
- **Kiểm nhãn trước khi gửi yêu cầu mới.** Khi kiểm ở cổng ghi, mô hình đã thấy prompt. Kiểm sớm bỏ ghi chú dẫn xuất từ A ở C4 và bản nháp dẫn xuất từ A ở C6. C6 vẫn có thể tái tạo từ B.
- **Kiểm lại quyền lúc ghi.** Một prompt có thể được chuẩn bị khi A còn quyền và trả kết quả sau khi đã cắt quyền và ACK. Kết quả C8 vẫn mang nhãn A của yêu cầu gốc, nên cổng hiện có từ chối ứng viên.

Các lượt đã chạy đo tác động kết hợp của lọc ngữ cảnh và lập tập nhãn trên các ca đã đăng ký. Muốn định lượng đóng góp của từng phần, cần phép thử riêng có bỏ từng thành phần. [Vết V0 chạy thật](../results/semantic-comparison-live.qbWJHW/P1/v0/traces.jsonl) · [Vết V2 chạy thật](../results/semantic-comparison-live.qbWJHW/P1/v2/traces.jsonl)

| Lựa chọn | Lý do dùng hoặc để ngoài pilot |
| --- | --- |
| FIDES §4.2, Thuật toán 5–6 | Cơ sở vận hành gần nhất. Chuyển cách lan truyền nhãn bảo thủ từ hội thoại sang phản hồi thành phép hợp trên thông điệp thực gửi của từng yêu cầu, dùng nhãn nguồn và epoch của FENCE. Bỏ cả mục đủ để kiểm C4/C6. Truyền biến và kiểm tra có giới hạn ở §5.1–5.2 của FIDES là cơ chế riêng để đưa từng phần giá trị vào mô hình. [FIDES v2](https://arxiv.org/pdf/2505.23643v2) |
| The LLMbda Calculus §3.1–3.4 và §4 | Gợi ý dựng lại một ngữ cảnh cô lập. Bộ chạy có thể trực tiếp tạo yêu cầu mới. Các thao tác hội thoại `fork`, `clear`, nhãn bộ đếm chương trình và trình thông dịch của bài báo cần một mô hình thực thi và lần kiểm chứng riêng. [LLMbda v2](https://arxiv.org/html/2602.20064v2) |
| APPA §4 và §6 | Tham chiếu về tìm đường phục hồi và giới hạn các nhánh thực thi con. Các ca đã đăng ký có một đích cục bộ và nguồn phục hồi cố định, không có transcript, nhãn hay giá trị trả về của nhánh con cần gộp. APPA giải quyết mô hình rộng hơn. [APPA v2](https://arxiv.org/html/2607.24625v2) |
| Nới nhãn theo quy thuộc | Có thể báo nguồn thiếu để chẩn đoán. Hai đầu ra giống nhau chưa đủ căn cứ để bỏ phụ thuộc. V2 dùng nhãn của các đầu vào được chấp nhận làm chặn trên. [Chọn phương pháp quy thuộc](semantic_attribution_method_selection.md) |
| Đặt lại toàn cục | Giữ làm đối chứng. Kiểm từng mục giúp giữ ngữ cảnh có tập nhãn còn quyền, để đo chi phí phục hồi và công việc giữ được so với đặt lại. [So sánh chạy thật](semantic_revocation_evaluation.md) |

Lựa chọn này nhằm bao phủ phụ thuộc qua kênh prompt rõ ràng với nguồn gốc đầu vào đầy đủ và đáng tin. Phép hợp cho một chặn trên bảo thủ trên các kênh đã ghi. Mở rộng chặn trên ra mọi phụ thuộc thực tế đòi hỏi kiểm soát toàn bộ luồng áp dụng, nhãn nguồn đúng và dữ liệu được bảo vệ không đi qua trạng thái hay đường điều khiển chưa quan sát được. Các điều kiện này xác định phạm vi lập luận của V2. [Giả định 5](assumption5_analysis.md)

<a id="fides-upstream-prompt-boundary"></a>

## Đối chiếu trực tiếp FIDES tại biên prompt

Kiểm **576 cấu hình xác định** qua hai kênh ngữ cảnh, ba trạng thái quyền gồm trước cắt, sau cắt và sau cấp epoch mới, ba cấu hình P1/P2 có hoặc không cho dùng tiếp A, và hai thời điểm tạo prompt gồm ban đầu và phục hồi. Mỗi kênh có nhãn đã biết lấy từ các epoch đã cấp. Phép thử chạy đường dựng prompt của V2 và B11 có lọc. Cả hai khớp từng prompt và hợp nhãn trên toàn bộ 576 cấu hình. [Đăng ký và revision nguồn](../results/phase11-upstream-ifc-fides-20261205/registration.json) · [Kết quả](../results/phase11-upstream-ifc-fides-20261205/summary.json)

Đối chiếu gọi `PowersetLattice.leq/join` từ notebook FIDES của tác giả và `check_confidentiality_allowed` cùng `combine_labels` từ Microsoft Agent Framework. Với SDK, mỗi atom `(nguồn, epoch)` được mã hóa thành một principal tổng hợp. Harness đưa tập quyền tại thời điểm gửi vào phép đối chiếu dưới dạng tập được phép của đích. Các hàm upstream khớp **576/576** kỳ vọng lọc từng mục và hợp nhãn trên phần được gửi. Phép ánh xạ đo đúng hai phép toán này. Thu hồi động, chính sách P2, bắt cạnh prompt, kiểm lúc commit và tái dẫn xuất thuộc runner RevokeRace-SE. [Notebook FIDES](https://github.com/microsoft/fides/blob/669c046c4adbc56ee49c9672fdd30c54937ea062/Tutorial.ipynb) · [Mã SDK](https://github.com/microsoft/agent-framework/blob/567e4d458b59b83ac9b19088a43a2853094c6df1/python/packages/core/agent_framework/security.py) · [Tái lập](../RUNBOOK.md#reproduce-fides-prompt-boundary)

Lần chạy lại phép đối chứng V2 và B11 dùng cùng bộ lọc khớp **44/44 cặp mock** và **18/18 cặp phát lại Groq** về prompt, phản hồi và hiệu ứng. Trong các biên đã kiểm, bằng chứng cho thấy lọc từng mục và hợp nhãn V2 có thể biểu diễn bằng các phép IFC đã có. Độ trung thực của quy trình thu hồi toàn hệ thống upstream cần bằng chứng ở phạm vi riêng. [Đối chứng cùng bộ lọc](v2_component_and_context_study.md#đối-chiếu-10ah-với-b11-dùng-cùng-bộ-lọc-prompt)
