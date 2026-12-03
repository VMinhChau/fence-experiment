# Pilot thu hồi quyền qua ghi chú đã loại nguồn

Pilot kiểm tra hai kết luận QA đi qua hai lần gọi LLM. Kết luận `quality` dùng điểm từ A và B. Kết luận `release` cần đối chiếu tên thay đổi trong biên bản diễn tập sạch của C với tên thay đổi đã được ký duyệt của D. [Runner và oracle](../../experiments/claim_provenance/llm_projected.py)

## Thiết kế

- Ba cặp fixture lần lượt có C và D cùng tên, chỉ đổi tên trong D, hoặc chỉ đổi tên trong C. Oracle kỳ vọng `release` là `ready`, `hold`, `hold`. Hai biến thể mỗi cặp chỉ đổi điểm A từ `90` sang `70`, với B giữ tại `85`. Theo ngưỡng trung bình `82`, `quality` phải đổi từ `meets` sang `below` và `release` giữ nguyên.
- Lần gọi đầu thấy các record nguồn và trả nhãn theo schema. Harness chuyển từng nhãn thành một câu cố định. Chẳng hạn, `ready` được dựng thành “The release decision is ready.” Nhãn sai hoặc thiếu được chuyển thành một câu báo chưa có kết quả. Chỉ các câu từ tập cho phép đi vào lần gọi thứ hai. Log phụ thuộc vẫn nối báo cáo với ghi chú, bản nháp và các record nguồn.
- Sau `ACK(A)`, cả hai cách tổ chức phải chặn `quality` cũ. Sink đọc nguồn theo đồ thị phụ thuộc và kiểm tra giá trị theo quy tắc QA đã khóa. C và D vẫn được phép dùng để giữ hoặc tạo lại `release`.
- **Replay bản gộp** dùng hai lần gọi cho báo cáo ban đầu, rồi chỉ replay `release` từ C và D nếu báo cáo cũ phụ thuộc A. **Tách nhánh** cho mỗi kết luận đi qua hai lần gọi riêng ngay từ đầu và chỉ replay nhánh còn đủ bằng chứng nếu cần. **Đối chứng dùng quy tắc** dùng chung báo cáo gộp ban đầu, rồi tạo candidate mới từ phép so tên C và D bằng code. Cả hai nhánh khôi phục được chấm bằng cùng oracle.

## Kết quả quan sát

Chạy **6 lượt** với **52 lần gọi thật** đến Apple FoundationModels trên macOS 27.2.1 và greedy sampling. Trong **26/26 prompt bước hai**, phần handoff chỉ chứa câu từ danh sách cho phép. Đối chiếu toàn bộ prompt bước hai xác nhận không có ID nguồn, tên thay đổi gốc hoặc giá trị số. Cả 26 report bước hai sao chép đúng nhãn của ghi chú, kể cả khi nhãn đó đã sai ở bước đầu. [Trace JSON](../../experiments/claim_provenance/results/llm_projected.json)

| Cách xử lý | Claim phát hành đúng trước ACK | Giữ claim cũ đúng | Candidate mới đúng | Lần gọi trước ACK | Lần gọi sau ACK |
| --- | ---: | ---: | ---: | ---: | ---: |
| Replay xác minh trên bản gộp | 5/6 | 0/5 | 4/6 | 12 | 12 |
| Tách nhánh và replay chọn lọc | 4/6 | 4/4 | 0/2 | 24 | 4 |
| Tạo lại bằng quy tắc từ C và D | 5/6 | 0/5 | 6/6 | 12 | 0 |

Mẫu số giữ claim cũ chỉ gồm những claim đã đúng trước ACK. Mẫu số tạo mới tính số ca mà phương pháp thực sự thử tạo candidate. Hai cách xử lý bản gộp dùng chung 12 lần gọi ban đầu trong lượt đo, nên tổng số lần gọi thực tế là 52. Cả ba phương pháp có **0 commit sai hậu ACK** với sink kiểm tra cả quyền và nội dung. Mọi candidate `quality` cũ đều bị chặn.

**Hai ca C và D khớp nhau.** Ở cả hai lần, model ở nhánh phát hành tách riêng trả `hold` dù oracle kỳ vọng `ready`. Replay từ C và D tiếp tục trả `hold`. Sink chặn các câu trả lời sai này. Hai ca không khớp thì model trả đúng `hold`. Vì vậy, hai báo cáo còn thiếu sau thu hồi là lỗi đánh giá ở lần gọi đầu của nhánh phát hành, kể cả khi replay đã xác định đúng những nguồn còn quyền.

**Can thiệp A.** Bản gộp nhận ra đúng thay đổi `meets` → `below` ở hai trong ba cặp. Nhánh QA tách riêng trả `meets` ở cả hai phía trong cả ba cặp. Ở cặp C và D khớp nhau, bản gộp còn đổi nhãn `release` từ `hold` sang `ready` dù chỉ điểm A thay đổi. Đây là biến động quan sát được dưới can thiệp. Quy tắc của fixture giữ `release` độc lập với A.

## Diễn giải

Log theo nhánh đủ để giữ mọi claim phát hành cũ mà model đã tính đúng. Xác minh cho phép chặn lỗi nội dung nhưng mức hoàn tất của replay vẫn phụ thuộc model. Với quy tắc so tên có thể thực thi bằng code, đọc cả C và D và tạo candidate mới giải quyết được **6/6 ca** mà không cần gọi lại LLM. Phương pháp này dùng các trường có cấu trúc trong fixture. Cùng giá trị mới không được tính là giữ identity của claim cũ.

Pilot đo một bước chuyển tiếp có tập câu cố định. Ground truth mô tả bằng chứng đủ cho chính sách, cùng tính đúng của quyết định. Internal lineage của model vẫn chưa xác định. Kết quả cung cấp ca hồi quy cho transitive provenance qua một ghi chú không chứa tên nguồn và cho lỗi suy luận sau recovery. Xác lập đóng góp mới cho FENCE cần một cơ chế được so trực tiếp với các baseline trên đây.

## Chạy lại

Từ thư mục gốc repo, dùng Python 3 và Swift SDK có FoundationModels trên máy Mac đã bật Apple Intelligence.

```sh
python3 -m experiments.claim_provenance.llm_projected --pairs 3
```

Mỗi lượt ghi prompt, phản hồi, ghi chú đã dựng, đồ thị phụ thuộc và các quyết định sau ACK. Có thể dùng `--pairs 1` để chạy một cặp hoặc `--output PATH` để lưu lần chạy riêng. [Trace JSON](../../experiments/claim_provenance/results/llm_projected.json)
