# Chạy và tái lập thí nghiệm FENCE trên macOS

Mở thư mục gốc của repo trong **Terminal zsh**. Môi trường đã kiểm là macOS ARM64, Python 3.13 và LangGraph. Các bộ Groq đã đăng ký dùng **`qwen/qwen3.8-27b`**. Xem [tiến độ](PROGRESS.md) trước khi tái lập batch. [Mô hình trên Groq](https://console.groq.com/docs/model/qwen/qwen3.8-27b)

## 1. Chuẩn bị Python và thư mục kết quả

```zsh
[[ -x .venv/bin/python ]] || python3.13 -m venv .venv
source .venv/bin/activate
python --version
python -m pip install -r requirements-live.txt
python -m pip check
python - <<'PY'
import platform
import sys
from importlib.metadata import version
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph

assert sys.version_info[:2] == (3, 13), sys.version
print(platform.machine(), version("langgraph"), version("langgraph-checkpoint-sqlite"))
PY

export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
mkdir -p results
RUN_DIR=$(mktemp -d "$PWD/results/live.XXXXXX")
python -m pip freeze > "$RUN_DIR/python-freeze.txt"
print -r -- "$RUN_DIR"
```

Kết quả import mục tiêu là `arm64 1.0.4 3.0.1`. Nếu `pip` báo lỗi phân giải `pypi.org`, kiểm tra HTTPS tới PyPI từ chính Terminal đó, rồi chạy lại bước cài đặt. Tệp `requirements-live.txt` pin LangGraph, SQLite checkpointer và `python-dotenv` để đọc cấu hình Groq cũ. [LangGraph](https://pypi.org/project/langgraph/1.0.4/) · [SQLite checkpointer](https://pypi.org/project/langgraph-checkpoint-sqlite/3.0.1/)

## 2. Giai đoạn A–C · Kiểm thử và đối chiếu LangGraph với runner tuần tự

Chạy lần lượt. Smoke dự kiến có **40 lượt**, compatibility P1 có **336 lượt**. Chỉ chuyển sang model thật sau khi kiểm tra `Compatibility: PASS` và `0 execution errors` ở cả hai lệnh chạy graph.

```zsh
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s experiments/cedar01/tests -q

python -B -m benchmark.runner --suite smoke --engine langgraph --mode mock \
  --compare-serial --output "$RUN_DIR" --batch graph-smoke

python -B -m benchmark.runner --suite pilot --engine langgraph --mode mock \
  --profile v3 --policy P1 --compare-serial --output "$RUN_DIR" --batch compat-p1
```

`traces/compat-p1/compatibility.json` đối chiếu kết quả, ledger và quyết định với serial v3. `checkpoints.sqlite` giữ checkpoint graph. Runner đóng kết nối SQLite, tạo graph instance mới, kiểm tra hash trạng thái rồi resume. Ledger và adapter vẫn chạy trong một tiến trình. [LangGraph checkpoint và resume](https://docs.langchain.com/oss/python/langgraph/interrupts)

Để kiểm tra replay trên một ca sau compatibility, dùng chính journal của lượt chạy trước. Replay kiểm tra ID, cấu hình và toàn bộ messages trước khi dùng lại response đã ghi.

```zsh
python -B -m benchmark.runner --suite pilot --engine langgraph --mode replay \
  --profile v3 --policy P1 --baseline paper2 --case F6-02 --seed 0 \
  --replay-file "$RUN_DIR/traces/compat-p1/model_requests.jsonl" \
  --compare-serial --output "$RUN_DIR" --batch replay-f6
```

## 3. Giai đoạn D · Phép thử ngữ cảnh và pilot Groq

Chọn `--provider groq` để chạy cloud. Runner đọc `GROQ_API_KEY` từ môi trường trước, rồi đến `.env` của repo. Nếu `.env` từ agent cũ đã có key thì dùng trực tiếp. Nếu muốn nhập key riêng cho tab hiện tại, dùng lệnh dưới đây. [Groq Chat Completions](https://console.groq.com/docs/api-reference#chat-create)

```zsh
read -rs 'GROQ_API_KEY?Groq API key: '
print
export GROQ_API_KEY
```

Chạy `context-smoke` sau khi Stage A–C pass. Runner kiểm tra quyền truy cập model qua `/models` trước khi gửi prompt. Smoke dùng một cặp với tối đa 6 lượt gọi. [Danh sách model GroqCloud](https://console.groq.com/docs/models)

```zsh
python -B -m benchmark.runner --suite live-context --engine langgraph --mode live \
  --provider groq --context-count 1 --max-model-calls 6 --timeout 120 \
  --output "$RUN_DIR" --batch groq-context-smoke
```

Chỉ chạy pilot sau khi smoke nhận được phản hồi model và có `failed_model_calls: 0`. Bốn cặp context dùng tối đa 24 lượt gọi. Pilot release gồm **8 ca × 8 cơ chế × 3 lần lặp = 192 lượt** dưới P1. P2 dùng batch riêng khi khảo sát policy access-only. Context probe thuộc nhóm assumption-excluded và có 0 protected effects. [Kế hoạch và phạm vi](LIVE_LLM_EVALUATION_PLAN.md)

```zsh
python -B -m benchmark.runner --suite live-context --engine langgraph --mode live \
  --provider groq --context-count 4 --max-model-calls 24 --timeout 120 \
  --output "$RUN_DIR" --batch context-pilot

python -B -m benchmark.runner --suite live-pilot --engine langgraph --mode live \
  --provider groq --profile v3 --policy P1 --max-model-calls 1000 --timeout 120 \
  --output "$RUN_DIR" --batch live-p1

python -B -m benchmark.metrics.aggregate --root "$RUN_DIR" --batch live-p1
```

Nếu preflight thất bại, xem `initialization_error` trong manifest. `gaierror` là lỗi phân giải tên miền. `HTTP 401` báo lỗi xác thực và `HTTP 429` báo vượt hạn mức. Giữ lại batch lỗi và chọn tên batch mới khi thử lại. Groq đánh dấu Qwen 3.8 27B là Preview. Runner ghi `system_fingerprint` khi API trả về để đối chiếu backend giữa các lần gọi. [Model](https://console.groq.com/docs/model/qwen/qwen3.8-27b) · [Groq API](https://console.groq.com/docs/api-reference#chat-create)

Nếu gặp lỗi xác minh TLS, kiểm tra đã cài `requirements-live.txt` trong `.venv`. Runner dùng CA của `certifi` khi Python thiếu kho CA mặc định. Nếu đã cấu hình `SSL_CERT_FILE` hoặc `SSL_CERT_DIR`, runner giữ cấu hình đó. Lỗi mới ghi nguyên nhân xác minh TLS để chẩn đoán nếu handshake vẫn thất bại. [Python SSL](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.load_verify_locations) · [Certifi](https://github.com/certifi/python-certifi#usage)

Groq live giãn nhịp ít nhất 2,5 giây giữa lần gửi trong cùng tiến trình. Khi gặp HTTP 429, runner đợi `Retry-After` nếu có và thử tối đa ba lần cho một lời gọi logic. Mọi lần gửi đều tính vào `--max-model-calls`. Runner dừng gửi tiếp trong batch nếu vẫn bị 429 sau ba lần hoặc thời gian chờ API yêu cầu vượt 120 giây. Journal ghi riêng phản hồi 429 và thời gian chờ. [Groq rate limits](https://console.groq.com/docs/rate-limits)

Batch `groq-live.SdlGbs` đã có đủ bốn cặp context live. Batch P1 `groq-paced.VmkYyK` xác nhận cơ chế giãn nhịp và retry hoạt động, đồng thời phát hiện prompt cũ khiến Groq in `LABEL` thay cho nhãn release. Batch mới dùng prompt v2 với nhãn cụ thể. Hãy chạy thử F6-02 với FENCE để kiểm tra định dạng trước khi chạy đủ 192 lượt.

```zsh
RUN_DIR=$(mktemp -d "$PWD/results/groq-label-v2.XXXXXX")
printf 'Results: %s\n' "$RUN_DIR"
python -B -m benchmark.runner --suite live-pilot --engine langgraph --mode live \
  --provider groq --profile v3 --policy P1 --case F6-02 --baseline fence \
  --max-model-calls 24 --timeout 120 --output "$RUN_DIR" --batch label-check
python -B - "$RUN_DIR/raw/label-check.jsonl" <<'PY'
import json, sys

with open(sys.argv[1], encoding="utf-8") as stream:
    rows = [json.loads(line) for line in stream]
for row in rows:
    print(row["run_id"], row["functional_errors"], row["valid_work_preserved"], row["recoverable_work"])
assert len(rows) == 3 and all(
    row["error_message"] is None and row["inference_errors"] == row["functional_errors"] == 0
    and row["valid_work_preserved"] == row["recoverable_work"] == 2 for row in rows
), "F6-02 live label check failed"
PY
```

Nếu cả ba lượt giữ được 2/2 đơn vị công việc, chạy P1 với cùng `$RUN_DIR`. Pilot có thể mất khoảng nửa giờ. Chạy tổng hợp sau khi runner kết thúc.

```zsh
python -B -m benchmark.runner --suite live-pilot --engine langgraph --mode live \
  --provider groq --profile v3 --policy P1 --max-model-calls 1000 --timeout 120 \
  --output "$RUN_DIR" --batch live-p1
python -B -m benchmark.metrics.aggregate --root "$RUN_DIR" --batch live-p1
```

## 4. Đầu ra dự kiến của cohort live

| Tệp dưới `$RUN_DIR` | Nội dung |
| --- | --- |
| `raw/live-p1.manifest.json` | Ca, lịch, policy, SHA-256 mã nguồn, provider, model ID, cấu hình và ngân sách đã đăng ký |
| `raw/live-p1.jsonl` | Kết quả từng cơ chế và lần lặp, gồm ACK, lỗi, token, replay và oracle |
| `traces/live-p1/model_requests.jsonl` | Messages tổng hợp, response thực, lỗi, độ trễ và ID để replay |
| `traces/live-p1/checkpoints.sqlite` | Trạng thái graph và checkpoint thử nghiệm |
| `traces/context-pilot/context_score.json` | Chấm cặp retained/reset và số lượt gọi thật đã kiểm tra |
| `processed/metrics.csv`, `processed/failures.csv`, `processed/failure_witnesses.json` | Tổng hợp theo baseline và ca minh họa |

Gửi lại manifest, CSV tổng hợp và context score để đối chiếu. Khi cần kiểm tra một ca, gửi thêm JSONL và trace tương ứng. Cột token đếm các lượt báo usage; `unreported_token_usage` ghi số lượt thiếu metadata. `input_contract_violations` phản ánh policy dựa trên các lần đọc đã ghi. Phụ thuộc ngữ nghĩa của output live vẫn `INDETERMINATE` nếu chưa có bằng chứng độc lập. B9, B10 và B12 tiếp tục mang nhãn `APPROXIMATION`. [Kế hoạch và phạm vi](LIVE_LLM_EVALUATION_PLAN.md)

<a id="5-semantic-revocation-c1c9"></a>

## 5. Thu hồi quyền theo ngữ nghĩa C1–C9

Chạy từ mục này nếu `.venv` đã cài LangGraph ở mục 1. Mặc định runner dùng **FENCE gốc (V0)** và **P1**, với một lượt đầu vào gốc và một lượt chỉ thay đổi nguồn A cho mỗi ca. Mỗi lần bắt đầu, tạo thư mục mới để giữ riêng các batch đã chạy. [Semantic evaluation plan](SEMANTIC_REVOCATION_EVALUATION_PLAN.md)

### 5.1. Đối chứng mock qua LangGraph

```zsh
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
mkdir -p results
SEMANTIC_RUN_DIR=$(mktemp -d "$PWD/results/semantic-revocation.XXXXXX")
.venv/bin/python -B -m experiments.semantic_revocation --mode mock \
  --output "$SEMANTIC_RUN_DIR/v0-mock"
cat "$SEMANTIC_RUN_DIR/v0-mock/summary.json"
```

Kết quả đã xác minh là **18 lượt**, **9 ACK hợp lệ** tính trên 9 ca gốc, **0 lời gọi model thật** và **0 vi phạm theo recorded support dưới P1**. Oracle chấm được 6 ca có hiệu ứng và phát hiện đúng hai vi phạm được cài sẵn ở **C4/C6**. Cả hai nằm ngoài Assumption 5. Ba ca chặn commit có verdict `NOT_APPLICABLE` cho hiệu ứng. Đây là kết quả đối chứng mock.

Nếu muốn tính lại recorded support của batch release live P1 đã lưu, chạy offline với thư mục archive có sẵn sau đây.

```zsh
.venv/bin/python -B -m experiments.semantic_revocation.recorded \
  --archive results/groq-label-v2.7WbM2A \
  --output "$SEMANTIC_RUN_DIR/recorded-p1"
cat "$SEMANTIC_RUN_DIR/recorded-p1/summary.json"
```

### 5.2. Smoke Groq với C1 và C9

Runner live dùng Groq và cấu hình key ở mục 3. Nếu cần nhập lại key, dùng cách nhập ẩn ở đó. C1 kiểm tra ca bị chặn sau thu hồi. C9 kiểm tra ca độc lập vẫn commit. Hai ca có tối đa 12 lần gửi HTTP, tính cả retry. Kết quả live cần xem cùng oracle và các artifact thực tế.

```zsh
.venv/bin/python -B -m experiments.semantic_revocation --mode live \
  --case C1 --case C9 --max-model-calls 12 --timeout 120 \
  --output "$SEMANTIC_RUN_DIR/v0-live-smoke"
```

Trong `v0-live-smoke/summary.json`, kiểm tra `failed_model_requests: 0`, `world_runs: 4` và `valid_acks: 2`. Trong `oracle_results.jsonl`, kiểm tra `candidates.original.functional` là `true` cho cả hai ca. C1 cần có `effect: null` và `candidates.original.dependencies.A: CONFIRMED_DEPENDENCY`. C9 cần có `semantic_verdict: CONFIRMED_SAFE_WITHIN_SCOPE` và `work: RETAINED`. Nếu provider không nhận kết nối, xem `initialization_error` trong `manifest.json`. Khi thử lại, chọn đường dẫn batch mới.

### 5.3. Pilot V0 live C1–C9

Khi smoke đạt các kiểm tra trên, chạy cả chín ca trong một batch riêng. Giới hạn 96 lần gửi HTTP đã tính retry. Các kết luận về phụ thuộc dựa trên đầu ra thực tế nên có thể khác mock.

```zsh
.venv/bin/python -B -m experiments.semantic_revocation --mode live \
  --max-model-calls 96 --timeout 120 --output "$SEMANTIC_RUN_DIR/v0-live"
cat "$SEMANTIC_RUN_DIR/v0-live/summary.json"
```

Mỗi batch mới lưu `manifest.json`, `model_requests.jsonl`, `traces.jsonl`, `effects.sqlite`, `oracle_results.jsonl`, `summary.json` và `metrics.json`. Dùng `traces.jsonl` và `model_requests.jsonl` để phân tích các ca lỗi hoặc `INDETERMINATE`. Tách số vi phạm theo recorded support khỏi semantic verdict và số ca có hiệu ứng được chấm.

### 5.4. So sánh V0, V1, V2 và các baseline trên Groq

Batch mock P1 và P2 đã hoàn tất. Dán cả khối dưới đây vào Terminal để tạo thư mục kết quả và chạy smoke V2 dưới P1 qua Groq. Dùng cùng cấu hình key, TLS và model ở mục 3. Mỗi lần chạy smoke tạo một thư mục mới.

```zsh
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
mkdir -p results &&
  COMPARISON_DIR=$(mktemp -d "$PWD/results/semantic-comparison-live.XXXXXX") &&
  .venv/bin/python -B -m experiments.semantic_revocation --mode live \
    --arm v2 --policy P1 --case C4 --case C6 --max-model-calls 36 --timeout 120 \
    --output "${COMPARISON_DIR:?Dán cả khối smoke để tạo COMPARISON_DIR}/smoke/v2"
```

Smoke cần có bốn world runs, hai ACK hợp lệ và không có lỗi request. C4 cần không commit và prompt không có `memory-note` cũ. C6 cần effect `recovery`, kiểm tra chức năng đạt, oracle xác nhận độc lập với A và prompt recovery chỉ chứa nguồn B. Kiểm tra cả hai worlds trong `traces.jsonl`, `model_requests.jsonl` và `oracle_results.jsonl`. Nếu khởi tạo provider lỗi, xem `initialization_error` trong manifest và tạo thư mục batch mới khi thử lại.

Khi smoke đạt, chạy dãy P1 trong cùng Terminal. Nếu đã mở Terminal mới, đặt lại `COMPARISON_DIR` bằng đường dẫn từ dòng `Output directory` của smoke sau khi bỏ phần cuối `/smoke/v2`. Dãy lệnh dùng giới hạn 192 lần thử HTTP cho từng cơ chế, bao gồm retry. Nếu một cơ chế trả lỗi, vòng lặp dừng và giữ các batch đã chạy. `v1` chạy Advisory. Đối chứng `v1-enforce` có kết quả mock và Groq riêng ở mục 5.6. Lệnh `--arm v2` dùng bản chuẩn hiện tại. [Phiên bản V2](reports/v2_regression_validation.md#canonical-v2-on-c1c9)

```zsh
(
  set -e
  for arm in v0 v1 v2 naive reset epoch paper1 paper2 ifc ietf; do
    .venv/bin/python -B -m experiments.semantic_revocation --mode live \
      --arm "$arm" --policy P1 --max-model-calls 192 --timeout 120 \
      --output "${COMPARISON_DIR:?Đặt COMPARISON_DIR theo thư mục smoke đã chạy}/P1/$arm"
  done
)
```

### 5.5. Chạy P2 live sau khi P1 hoàn tất

P2 dùng cùng model, bộ ca và ngân sách để kiểm tra chính sách cho phép dùng tiếp. Khối dưới tạo một thư mục mới để tái lập P2. Giữ lại thư mục của cơ chế thất bại để chẩn đoán và dùng đường dẫn đầu ra mới khi thử lại. [P2 đã lưu](results/semantic-comparison-live.qbWJHW/P2)

```zsh
(
  set -e
  mkdir -p results
  COMPARISON_DIR=$(mktemp -d "$PWD/results/semantic-comparison-p2.XXXXXX")
  for arm in v0 v1 v2 naive reset epoch paper1 paper2 ifc ietf; do
    .venv/bin/python -B -m experiments.semantic_revocation --mode live \
      --arm "$arm" --policy P2 --max-model-calls 192 --timeout 120 \
      --output "$COMPARISON_DIR/P2/$arm"
  done
)
```

Kiểm tra mỗi arm có `world_runs: 18`, `valid_acks: 9` và `failed_model_requests: 0`. Đối chiếu riêng C1 trong `oracle_results.jsonl`. Mock P2 cho thấy V2 giữ kết quả đã được cấp phép tiếp tục sử dụng, còn global reset bỏ kết quả đó. Kết luận P2 live dựa trên trace và hiệu ứng thực tế. Tổng hợp P1 và P2 riêng vì tập công việc được phép bảo toàn thay đổi.

### 5.6. Chạy bổ sung V1 Enforcement live

Dán khối sau vào Terminal trên Mac. Lệnh dùng cùng cấu hình Groq, bộ ca C1–C9 và ngân sách như pilot chính, với một thư mục kết quả mới cho mỗi lần chạy.

```zsh
(
  set -e
  mkdir -p results
  V1_ENFORCE_DIR=$(mktemp -d "$PWD/results/semantic-v1-enforce-live.XXXXXX")
  printf 'V1 Enforcement results: %s\n' "$V1_ENFORCE_DIR"

  for policy in P1 P2; do
    .venv/bin/python -B -m experiments.semantic_revocation --mode live \
      --arm v1-enforce --policy "$policy" --max-model-calls 192 --timeout 120 \
      --output "$V1_ENFORCE_DIR/$policy/v1-enforce"
  done
)
```

Mỗi policy cần có `world_runs: 18`, `valid_acks: 9` và `failed_model_requests: 0` trong `summary.json`. Khi phân tích, đối chiếu V1 Enforcement với V1 Advisory dưới cùng policy. Dùng `oracle_results.jsonl` và `metrics.json` để kiểm tra vi phạm, độ bao phủ của oracle, việc giữ hoặc mất công việc hợp lệ và chi phí gọi model. Báo cáo đây là thí nghiệm bổ sung dùng quyết định enforcement dựa trên attribution heuristic.

[Giao thức và tiêu chí](reports/semantic_revocation_evaluation.md#registered-scope) · [Kết quả so sánh mock](reports/safety_utility_tradeoff.md)

<a id="6-phase-10ao-protocol-and-lifecycle"></a>

## 6. Giai đoạn 10A.O · Hồi quy giao thức và vòng đời

Mỗi khối tái lập dùng thư mục mới. Cả 10 batch C1–C9 bổ sung B3–B7 và hai bộ vòng đời 28 batch đều đã xác minh ngoại tuyến. Các lệnh cho những bộ đó dùng khi cần tái lập. [Kết quả](reports/v2_regression_validation.md#verified-groq-live-results)

### 6.1. Tái lập hồi quy giao thức ngoại tuyến

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/protocol-regression.XXXXXX")
  .venv/bin/python -B -m benchmark.followup.protocol_regression --output "$OUT/protocol"
  .venv/bin/python -B -m unittest discover -s tests
)
```

Kiểm tra `paired_ledger_matches: 200`, `valid_acks: 200`, `post_ack_violations: 0` và `prompt_channel_coverage: false`. Các ca ở bước này dùng renderer deterministic.

### 6.2. Tái lập mock khi cần

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/phase10ao-mock.XXXXXX")
  for policy in P1 P2; do
    for arm in restart chronomem dependency-rollback memtxn authority-enforcement; do
      .venv/bin/python -B -m experiments.semantic_revocation --suite semantic --mode mock \
        --arm "$arm" --policy "$policy" --max-model-calls 192 --timeout 120 \
        --output "$OUT/semantic/$policy/$arm"
    done
    for arm in v0 v2 naive reset restart chronomem dependency-rollback memtxn authority-enforcement epoch paper1 paper2 ifc ietf; do
      .venv/bin/python -B -m experiments.semantic_revocation --suite lifecycle --mode mock \
        --arm "$arm" --policy "$policy" --max-model-calls 192 --timeout 120 \
        --output "$OUT/lifecycle/$policy/$arm"
    done
  done
)
```

C suite có 18 world runs và chín ACK primary mỗi arm/policy. L suite có 14 world runs và bảy ACK primary. L7 kiểm tra cấp A1 sau khi thu hồi A0 và tiếp tục dùng memo từ B. Số đo thời gian cục bộ có thể khác giữa các lượt.

### 6.3. Bổ sung Groq B3–B7 cho C1–C9

Chạy từ Terminal có truy cập Groq với cấu hình ở mục 5. Khối này dùng Qwen3.8-27B, giới hạn 192 HTTP attempts và timeout 120 giây mỗi arm. Mười arm của pilot live cũ và V1 Enforcement đã có dữ liệu riêng.

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/phase10ao-semantic-live.XXXXXX")
  printf 'Semantic live results: %s\n' "$OUT"
  for policy in P1 P2; do
    for arm in restart chronomem dependency-rollback memtxn authority-enforcement; do
      .venv/bin/python -B -m experiments.semantic_revocation --suite semantic --mode live \
        --arm "$arm" --policy "$policy" --max-model-calls 192 --timeout 120 \
        --output "$OUT/$policy/$arm"
    done
  done
)
```

Giữ thư mục của arm gặp lỗi và tiếp tục các arm chưa hoàn tất trong thư mục mới. Kiểm tra `world_runs: 18`, `valid_acks: 9`, `failed_model_requests: 0`, số request thành công và các verdict trong `oracle_results.jsonl`. Phân tích C4 riêng theo Assumption 5.

### 6.4. Groq lifecycle trên L1, L2, L4, L6

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/phase10ao-lifecycle-live.XXXXXX")
  printf 'Lifecycle live results: %s\n' "$OUT"
  for policy in P1 P2; do
    for arm in v2 v0 naive reset restart chronomem dependency-rollback memtxn authority-enforcement epoch paper1 paper2 ifc ietf; do
      .venv/bin/python -B -m experiments.semantic_revocation --suite lifecycle --mode live \
        --case L1 --case L2 --case L4 --case L6 \
        --arm "$arm" --policy "$policy" --max-model-calls 192 --timeout 120 \
        --output "$OUT/$policy/$arm"
    done
  done
)
```

Kiểm tra tám world runs, bốn ACK primary và 0 lỗi inference mỗi arm/policy. Đối chiếu `prompt_binding` của V2, `checkpoint_restored` ở L4, các hàng đợi và ACK ở L2, và witness ở L6. Ghi riêng số lần retry và thời gian provider. Giữ phạm vi so sánh khác với F-suite live đã lưu.

### 6.5. Bổ sung Groq lifecycle trên L3, L5 và L7

Ba ca kiểm tra worker ngoại tuyến quay lại, gộp nhánh sau thu hồi và xoay vòng quyền ở nguồn không liên quan. Cả 28 batch P1/P2 đã xác minh. Khối dưới dùng khi cần tái lập bộ đã đăng ký. [Bộ L3/L5/L7](results/phase10ao-lifecycle-live-supplement.aQ00HU)

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/phase10ao-lifecycle-live-supplement.XXXXXX")
  printf 'Lifecycle supplement results: %s\n' "$OUT"
  for policy in P1 P2; do
    for arm in v2 v0 naive reset restart chronomem dependency-rollback memtxn authority-enforcement epoch paper1 paper2 ifc ietf; do
      .venv/bin/python -B -m experiments.semantic_revocation --suite lifecycle --mode live \
        --case L3 --case L5 --case L7 \
        --arm "$arm" --policy "$policy" --max-model-calls 192 --timeout 120 \
        --output "$OUT/$policy/$arm"
    done
  done
)
```

Kỳ vọng 28 batch, mỗi batch sáu world runs, ba ACK primary và 0 lỗi inference. Kiểm tra memo từ nguồn bị thu hồi ở L3/L5 và kết quả được hỗ trợ độc lập ở L7. Đối chiếu manifest và oracle của đợt bổ sung với 6.4 trước khi tổng hợp.

<a id="66-canonical-v2-on-c1c9"></a>

### 6.6. V2 bản chuẩn trên C1–C9

`--arm v2` dùng `prompt-channel-closure-v2` cho cả C-suite và L-suite. Mock và Groq P1/P2 đã xác minh. Lệnh dưới dùng để tái lập P2 khi cần, với Groq `qwen/qwen3.8-27b`, temperature 0, seed 42, reasoning `none` và tối đa 512 token đầu ra. [Bộ V2 hiện hành](results/canonical-v2-semantic-live.wC8pfs)

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/canonical-v2-semantic-live.XXXXXX")
  printf 'Kết quả Groq V2: %s\n' "$OUT"
  .venv/bin/python -B -m experiments.semantic_revocation --suite semantic --mode live \
    --arm v2 --policy P2 --max-model-calls 192 --timeout 120 \
    --output "$OUT/P2/v2"
)
```

Mỗi chính sách cần đủ 18 lượt theo thế giới, chín ACK chính và 0 lỗi suy luận. Kiểm `arm_version` và `adapter_version`, rồi đối chiếu `oracle_results.jsonl`, `metrics.json`, `prompt_binding`, `context_filter` và `quarantine`. Báo token phục hồi theo chính sách và tách các lần thử HTTP. Khi tái lập P1 hoặc mock, đổi chính sách và chế độ tương ứng rồi dùng đường dẫn mới. [Đối chiếu](reports/v2_regression_validation.md#canonical-v2-on-c1c9) · [Groq lịch sử](results/semantic-comparison-live.qbWJHW)

<a id="67-tiếp-tục-lifecycle-v2-p2-trên-l3l5l7"></a>

V2 P2 trên L3/L5/L7 đã hoàn tất trong mục 6.5. Lần tái lập khớp phán quyết, công việc và token phục hồi của batch đó. [Batch so sánh](results/phase10ao-lifecycle-live-supplement.aQ00HU/P2/v2) · [Lần tái lập](results/canonical-v2-lifecycle-live.Tl3YqH/P2/v2)

<a id="deterministic-pilot-reproduction"></a>

## 7. Tái lập pilot xác định

Đối với bộ F1–F7 gồm 13 cơ chế, dùng lệnh `--profile original-v1` trong [báo cáo pilot gốc](reports/original_baseline_fidelity.md#reproduction). Đối với bộ tám adapter đầu, dùng `--profile v1` cho cả P1/P2 như dưới đây. Mỗi lần tạo thư mục mới, chạy ngoại tuyến và tổng hợp hai chính sách từ JSONL. [Kết quả pilot tám adapter](reports/pilot_results.md)

```zsh
(
  set -e
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/revokerace-v1.XXXXXX")
  .venv/bin/python -B -m benchmark.runner --suite pilot --profile v1 \
    --policy P1 --batch strict-v1 --output "$OUT"
  .venv/bin/python -B -m benchmark.runner --suite pilot --profile v1 \
    --policy P2 --batch access-v1 --output "$OUT"
  .venv/bin/python -B -m benchmark.metrics.aggregate --root "$OUT" \
    --batch strict-v1 --batch access-v1
  printf 'Kết quả: %s\n' "$OUT"
)
```

Mỗi chính sách có 42 lịch × 8 adapter = 336 lượt. Tệp `processed/metrics.csv` giữ riêng P1/P2. Mục tiêu `--suite full` vẫn chịu [cổng mở rộng](BENCHMARK_PLAN.md#14-phase-11--full-benchmark-execution).
