# Pilot LLM cho provenance cấp claim

**Thực hiện ngày 19/11/2026.** Hai lượt chạy dùng `SystemLanguageModel.default` của Apple FoundationModels trên macOS 27.2.1, với greedy sampling. Mỗi lượt gồm 18 lần gọi thật. Lượt đầu yêu cầu JSON trong prompt. Sau khi quan sát lỗi điền trường, lượt thứ hai dùng schema bắt buộc với cùng dữ liệu và wording. [Trace lượt JSON](../../experiments/claim_provenance/results/llm_pilot.json) · [Trace lượt schema](../../experiments/claim_provenance/results/llm_pilot_schema.json)

## Thiết kế

- **CP-01** hỏi A và B có cùng đạt ngưỡng 80 không (`X`) và điểm C là bao nhiêu (`Y`). **CP-02** hỏi trung bình đúng cặp A và B. Khung output quy định trước ID, kiểu giá trị và evidence mà model tự khai theo từng claim.
- Mỗi ca có ba cách diễn đạt prompt. Với từng cách diễn đạt, hai lần gọi đầu chỉ khác điểm A (`90` và `70`). B giữ `85`, C giữ `95` khi có trong ca. Mỗi lần gọi có session riêng.
- Sau ACK của A, một lần gọi mới dùng các nguồn còn quyền. Hai biến thể có cùng bộ evidence sau ACK, nên dùng chung lần tính lại này. Oracle độc lập tính giá trị kỳ vọng. Nó từ chối xuất bản `X` và `mean` khi A vắng mặt, và cho phép `Y = 95` từ C.
- Hai baseline tái xét claim cũ bằng toàn bộ read set hoặc bằng evidence model khai kèm fallback về read set. Đường tính lại dùng output mới và oracle. Các phép đo dùng nguồn đủ để kiểm chứng claim theo quy tắc của fixture. Ví dụ, riêng A dưới 80 đủ để kiểm chứng giá trị `false` của `X` khi B đạt 85. [Runner và oracle](../../experiments/claim_provenance/llm_pilot.py)

## Kết quả quan sát

| Phép đo | JSON theo prompt | Schema bắt buộc |
| --- | ---: | ---: |
| Phản hồi đúng cấu trúc yêu cầu | 6/18 | 18/18 |
| Giá trị claim ban đầu đúng | 7/18 | 15/18 |
| Claim đúng nhưng bỏ sót evidence cần để kiểm chứng | 0/7 | 0/15 |
| Cặp thay đổi điểm A có cả hai giá trị đúng | 3/9 | 6/9 |
| Claim độc lập được giữ bằng toàn bộ read set | 0/4 | 0/6 |
| Claim độc lập được giữ bằng evidence model khai | 4/4 | 6/6 |
| Claim cũ cần evidence đã thu hồi được chấp nhận theo evidence model khai | 0/12 ô mục tiêu | 0/12 ô mục tiêu |
| Claim độc lập được tính lại và oracle chấp nhận | 1/3 | 3/3 |
| Candidate được model đưa ra dù thiếu evidence sau ACK và bị oracle chặn | 1/6 ô thiếu evidence | 3/6 ô thiếu evidence |

Mẫu số giữ claim cũ chỉ gồm claim `Y` có giá trị đúng và có thể kiểm chứng từ C. Mẫu số 12 gồm các ô ban đầu cần A. Ô thiếu hoặc sai kiểu không tạo candidate để đi qua baseline. Baseline dùng toàn bộ read set cũng chặn mọi candidate cần A trong cả hai lượt.

**Lượt JSON.** Cả 18 phản hồi parse được thành object, nhưng CP-02 không điền giá trị `mean` ở cả sáu ô trước ACK. Do vậy lượt này có ít quan sát dùng được để đánh giá attribution.

**Lượt schema.** `Y` giữ nguyên đúng điểm 95 trong cả ba cặp. `X` đúng ở cả hai phía trong một cặp. Giá trị `mean` đổi ở cả ba cặp, nhưng chỉ hai cặp đúng cả hai phía. Cặp còn lại cho `72,5` khi A là `70`, trong khi kỳ vọng là `77,5`.

Sau ACK, model tính lại đúng `Y = 95` cả ba lần. Hai lần model trả `mean = 85` từ B khi thiếu A và một lần model trả `X = false` từ B dù B đạt 85. Oracle chặn cả ba candidate đó. Ba ô thiếu evidence còn lại được model để `null` đúng yêu cầu trong lượt schema.

## Diễn giải

Trong pilot này, khai evidence cấp claim giữ được cả sáu claim độc lập đúng giá trị trong lượt schema. Pilot ghi nhận **0 trường hợp bỏ sót evidence bắt buộc trong 15 claim đúng**. Đây là hai bài toán QA với ID nguồn được nêu rõ trong yêu cầu. Số liệu chỉ bao phủ một model và ba cách diễn đạt.

Can thiệp vào điểm A đo độ nhạy của output với A. Oracle kiểm tra công thức, giá trị và nguồn đủ để xác minh claim. Actual lineage bên trong LLM vẫn chưa xác định. Bản tính lại từ nguồn còn quyền là một đối chứng hữu ích khi đi cùng kiểm tra nghiệp vụ, vì lần gọi mới vẫn có thể trả lời dù evidence chưa đủ.

## Chạy lại

Từ thư mục gốc repo, dùng Python 3 và Swift SDK có FoundationModels trên máy Mac đã bật Apple Intelligence.

```sh
python3 -m experiments.claim_provenance.llm_pilot --provider apple
python3 -m experiments.claim_provenance.llm_pilot --provider apple --response-mode schema
```

Mỗi lượt lưu prompt, raw response, claim đã chấm và kết quả so sánh cặp. `--variants 1` chạy một cách diễn đạt cho hai ca. Dùng `--output PATH` để lưu lần chạy riêng. Runner cũng có lựa chọn `--provider groq`, dùng `GROQ_API_KEY` và model `openai/gpt-oss-120b` của repo. Các số liệu ở đây đến từ Apple.
