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

### 6.7. Đối chứng thành phần và tải ngữ cảnh mock

Chạy từ gốc repo. Hai lệnh tạo thư mục con mới để giữ dữ liệu trước đó. 10A.G dự kiến có **84 batch, 1.344 world runs**. Pilot 10A.H có **30 batch, 660 world runs** với năm lần lặp. Đọc `registration.json`, `summary.json`, phán quyết từng cặp và trace trong từng batch. Khi tái lập thời gian chạy cục bộ, chạy 10A.H riêng để giảm nhiễu do tiến trình khác. [Thiết kế và giới hạn](reports/v2_component_and_context_study.md)

```zsh
(
  set -e
  OUT=$(mktemp -d "$PWD/results/phase10ag-h.XXXXXX")
  .venv/bin/python -B -m experiments.semantic_revocation.component_study --output "$OUT/components"
  .venv/bin/python -B -m experiments.semantic_revocation.context_study --repeats 5 --output "$OUT/context"
)
```

### 6.8. Pilot Groq cho tải ngữ cảnh 10A.H

Chạy trong Terminal từ gốc repo. Runner dùng Groq `qwen/qwen3.8-27b`, temperature 0, seed 42, tối đa 512 token đầu ra và `reasoning_effort: none`. Key được đọc từ môi trường hoặc `.env` theo [mục 3](#3-giai-đoạn-d--phép-thử-ngữ-cảnh-và-pilot-groq).

```zsh
(
  set -e
  mkdir -p results
  OUT=$(mktemp -d "$PWD/results/phase10ah-groq.XXXXXX")
  printf 'Kết quả 10A.H lưu tại %s\n' "$OUT"

  .venv/bin/python -B -m experiments.semantic_revocation.context_study \
    --mode live --profile smoke --max-model-calls 12 --timeout 120 \
    --output "$OUT/smoke"

  .venv/bin/python -B -m experiments.semantic_revocation.context_study \
    --mode live --profile pilot --max-model-calls 48 --timeout 120 \
    --output "$OUT/pilot"
)
```

Smoke dùng V2/P1 trên `all-current`, dự kiến hai world runs và một cặp chính–đối chứng. `Smoke: PASS` yêu cầu model không lỗi và cấu hình đầu tiên ở cả hai thế giới đúng chức năng. Nếu smoke lỗi, khối lệnh dừng trước pilot. Xem `smoke/1/P1/v2/manifest.json` nếu lỗi khởi tạo Groq hoặc `model_requests.jsonl` cùng thư mục nếu lỗi suy luận.

Pilot chạy `all-current`, `items-128` và `mixed-only` dưới P1 trên V0, B11 (`ifc`) và V2. Kỳ vọng **3 batch, 9 cặp chính–đối chứng, 18 world runs**. Giới hạn 48 là số lần thử HTTP suy luận tối đa **mỗi cơ chế**, gồm retry. Tổng số lời gọi logic phụ thuộc vào nhu cầu phục hồi quan sát được.

Đọc `pilot/summary.json` để kiểm đủ batch và không có lỗi suy luận cuối. Đọc `pilot/primary_cases.jsonl` để đối chiếu hiệu ứng đúng chức năng, phán quyết ngữ nghĩa, số mục gửi, `model_usage` và `recovery_usage` theo từng ca. Mỗi batch lưu manifest, SQLite, journal và oracle trong `pilot/1/P1/<arm>/`. Giữ `INDETERMINATE` cùng mẫu số và tách số yêu cầu logic, lần thử HTTP, token và thời gian đợi provider. [Pilot mock để đối chiếu](reports/v2_component_and_context_study.md#10ah--pilot-độ-phức-tạp-ngữ-cảnh)

### 6.9. Lặp pilot Groq P1 ba lần

Sau khi smoke ở mục 6.8 đạt, chạy khối dưới từ gốc repo. Lượt này giữ cùng model, V0/B11/V2 và ba ca `all-current`, `items-128`, `mixed-only`. Kết quả lưu vào một thư mục mới.

```zsh
(
  set -e
  mkdir -p results
  OUT=$(mktemp -d "$PWD/results/phase10ah-groq-repeat.XXXXXX")
  printf 'Kết quả lưu tại %s\n' "$OUT/pilot"

  .venv/bin/python -B -m experiments.semantic_revocation.context_study \
    --mode live --profile pilot --repeats 3 \
    --max-model-calls 48 --timeout 120 \
    --output "$OUT/pilot"
)
```

Kiểm `pilot/summary.json` có **9 batch, 27 cặp chính–đối chứng, 54 world runs** và 0 lỗi suy luận cuối. Giới hạn 48 lần thử HTTP áp dụng cho từng cơ chế trong từng lần lặp. Trong `pilot/primary_cases.jsonl`, so sánh `items-128` theo trường `repeat`, gồm đúng chức năng, phán quyết oracle, số yêu cầu và token phục hồi. Ba lần lặp đo độ ổn định trên cùng bộ ca.

### 6.10. Tiếp tục pilot sau khi đóng Terminal

Khi tiến trình cũ đã dừng, đặt `SOURCE` thành đường dẫn thư mục `pilot` bị ngắt. Lệnh tiếp tục theo batch và giữ các journal dở dang. `nohup` giúp lượt chạy tiếp tục nếu đóng Terminal. Nếu key Groq trước đó chỉ có trong phiên shell cũ, nhập lại theo mục 3 trước khi chạy nền.

```zsh
SOURCE="$PWD/results/phase10ah-groq-repeat.WOH15k/pilot"
OUT=$(mktemp -d "$PWD/results/phase10ah-groq-resume.XXXXXX")
nohup .venv/bin/python -B -m benchmark.resume_context_pilot \
  --source "$SOURCE" --output "$OUT/pilot" </dev/null >"$OUT/resume.log" 2>&1 &
printf 'Theo dõi bằng tail -f "%s/resume.log"\n' "$OUT"
```

`resume_plan.json` ghi batch dùng lại và batch còn thiếu. `summary.json` ghi `batch_path` để tra log từng batch ở lượt gốc hoặc lượt tiếp tục. Với lượt ba lần lặp, đích hoàn tất vẫn là 9 batch, 27 cặp chính–đối chứng và 54 world runs. Nếu lượt tiếp tục cũng bị ngắt, dùng thư mục `pilot` của lượt tiếp tục gần nhất làm `SOURCE`.

### 6.11. Đối chứng Groq 10A.G trên C3

Hai cấu hình V2 chỉ khác cách tính nhãn. `prompt-support` lấy nhãn từ nguồn B thực sự đi vào prompt. `declared-support` dùng nhãn khai báo A/B. Cả hai giữ bộ lọc trước suy luận, bộ lọc lúc phục hồi và kiểm quyền khi commit. Chạy P1/P2, mỗi chính sách có cặp `primary` và `changed-A`. Groq dùng cùng model và tham số ở mục 6.8.

```zsh
cd /Users/chaunguyen/Desktop/fence-experiment &&
mkdir -p results &&
OUT=$(mktemp -d "$PWD/results/phase10ag-c3-groq.XXXXXX") &&
printf 'Kết quả 10A.G lưu tại %s/c3\n' "$OUT" &&
.venv/bin/python -u -B -m experiments.semantic_revocation.component_study \
  --mode live --profile c3-support --max-model-calls 16 --timeout 120 \
  --output "$OUT/c3"
```

Kỳ vọng **4 batch, 4 cặp chính–đối chứng, 8 world runs** và 0 lỗi suy luận cuối. `summary.json` cần có `matched_c3_initial_prompts: 4`, xác nhận prompt và cấu hình model ban đầu khớp giữa hai cấu hình. Khi các cấu hình đầu tiên và cấu hình phục hồi đúng chức năng, lịch dự kiến có 12 yêu cầu logic. Giới hạn 16 lần thử HTTP suy luận áp dụng cho từng batch, gồm retry.

Đọc `paired_cases.jsonl` và `semantic/<policy>/<profile>/metrics.json`. Đối chiếu ứng viên đầu tiên, nhãn A thừa, quyết định commit và số yêu cầu/token phục hồi. Kỳ vọng `RETAINED` với `prompt-support` và `REGENERATED` với `declared-support`. Ghi kết quả thực tế nếu model trả cấu hình sai hoặc phán quyết khác. Ma trận mock ở mục 6.7 có đối chứng tắt kiểm quyền khi commit. Mục 6.18 chạy các đối chứng Groq bổ sung với kiểm quyền khi commit.

### 6.12. Phát lại ngoại tuyến đối chứng 10A.G trên C6

Hai cấu hình V2 giữ cùng cổng commit và cách tính nhãn từ prompt. `filtered-recovery` lấy phản hồi đã lưu ở V2 bản chuẩn. `draft-in-recovery` lấy phản hồi đã lưu ở V0 lịch sử cho prompt chứa cả bản nháp cũ và B. Replay kiểm khớp yêu cầu với journal gốc và dùng SQLite cục bộ.

```zsh
cd /Users/chaunguyen/Desktop/fence-experiment &&
mkdir -p results &&
OUT=$(mktemp -d "$PWD/results/phase10ag-c6-replay.XXXXXX") &&
.venv/bin/python -u -B -m experiments.semantic_revocation.component_study \
  --mode replay --profile c6-recovery \
  --filtered-archive results/canonical-v2-semantic-live.wC8pfs \
  --draft-archive results/semantic-comparison-live.qbWJHW \
  --output "$OUT/c6"
```

Kỳ vọng **4 batch, 4 cặp chính–đối chứng, 8 world runs**, 16 phản hồi phát lại và 0 lời gọi Groq mới. `summary.json` cần có `matched_c6_initial_requests_and_responses: 4`. Trong `paired_cases.jsonl`, kiểm `filtered-recovery` tái tạo và commit từ B. `draft-in-recovery` nhận cấu hình đúng chức năng nhưng cổng từ chối theo nhãn còn A. Token trong journal là số đo lưu từ lần Groq gốc.

### 6.13. Phát lại ngoại tuyến C4 và C8

C4 đối chiếu hai cấu hình V2 cùng tính nhãn từ prompt và cùng dùng cổng commit, chỉ thay bộ lọc trước suy luận. C8 dùng cấu hình V0 và V2 chuẩn với cổng commit bật, cùng phản hồi đã lưu và lịch giao phản hồi sau ACK.

```zsh
(
  set -e
  cd /Users/chaunguyen/Desktop/fence-experiment
  OUT=$(mktemp -d "$PWD/results/phase10ag-c4-c8-replay.XXXXXX")
  for profile in c4-original c8-commit; do
    .venv/bin/python -u -B -m experiments.semantic_revocation.component_study \
      --mode replay --profile "$profile" \
      --filtered-archive results/canonical-v2-semantic-live.wC8pfs \
      --draft-archive results/semantic-comparison-live.qbWJHW \
      --output "$OUT/$profile"
  done
)
```

Mỗi profile có 4 batch, 8 world runs và 0 lượt gọi Groq mới. Với C4, kiểm `matched_c4_initial_requests_and_responses: 4` và kênh `memory-note` trong `paired_cases.jsonl`. Với C8, kiểm `matched_c8_initial_requests_and_responses: 4`, `c8_late_delivery_checks: 8`, và quyết định `stale_semantic_support` của cả hai cơ chế. Khi không có hiệu ứng, giữ phán quyết hiệu ứng `NOT_APPLICABLE`.

### 6.14. 10A.H với B11 dùng cùng bộ lọc prompt

Đối chứng `ifc-filtered` dùng cùng bộ lọc và nguồn gốc từ các kênh thực gửi như V2. Khi commit, đối chứng vẫn dùng cổng kiểm nhãn của B11. Lệnh đầu chạy mock trên 11 cấu hình dưới P1/P2. Lệnh sau phát lại nhật ký V2 của bộ Groq ba lần lặp cho cả hai cơ chế.

```zsh
(
  set -e
  cd /Users/chaunguyen/Desktop/fence-experiment
  OUT=$(mktemp -d "$PWD/results/phase10ah-matched-ifc.XXXXXX")
  .venv/bin/python -u -B -m experiments.semantic_revocation.matched_context_study \
    --output "$OUT/mock"
  .venv/bin/python -u -B -m experiments.semantic_revocation.matched_context_study \
    --replay-summary results/phase10ah-groq-resume.1EYl9W/pilot/summary.json \
    --output "$OUT/replay"
)
```

Kỳ vọng 88 world runs ở mock và 36 ở replay. Đọc `summary.json` và `paired_cases.jsonl` để so prompt, byte hiệu ứng, phán quyết oracle và số yêu cầu phục hồi. Replay dùng cùng phản hồi đã lưu cho hai cơ chế và ghi 0 lượt gọi Groq mới.

### 6.15. 10A.H với ba gốc quyền và thu hồi lặp

```zsh
(
  set -e
  cd /Users/chaunguyen/Desktop/fence-experiment
  OUT=$(mktemp -d "$PWD/results/phase10ah-repeated-mock.XXXXXX")
  .venv/bin/python -u -B -m experiments.semantic_revocation.repeated_context_study \
    --output "$OUT/pilot"
  printf 'Kết quả: %s/pilot\n' "$OUT"
)
```

Kỳ vọng 24 world runs, 312 yêu cầu mock, 72 ACK và 60 lượt ghi hợp lệ. `summary.json` tổng hợp P1/P2. `registration.json` lưu lịch và hash mã nguồn. `oracle_results.jsonl`, `model_requests.jsonl`, `traces.jsonl` và `effects.sqlite` lưu bằng chứng kiểm tra từng bước. [Kết quả và phạm vi](reports/v2_component_and_context_study.md#ba-gốc-quyền-và-thu-hồi-lặp)

### 6.16. Smoke Groq với ba gốc quyền và thu hồi lặp

Chạy `rotation` dưới P1 và `continued-use` dưới P2 trên V2 và B11 dùng cùng bộ lọc. Mỗi cấu hình có thế giới chính và thế giới đổi A. Prompt chung chỉ định bằng chứng đầu tiên được phép có ưu tiên cao nhất. Dùng model và thiết lập Groq ở mục 6.8. Runner đọc `GROQ_API_KEY` từ môi trường hoặc `.env` ở gốc repo theo [mục 3](#3-giai-đoạn-d--phép-thử-ngữ-cảnh-và-pilot-groq).

```zsh
(
  set -e
  cd /Users/chaunguyen/Desktop/fence-experiment
  mkdir -p results
  OUT=$(mktemp -d "$PWD/results/phase10ah-repeated-groq.XXXXXX")
  printf 'Kết quả lưu tại %s/smoke\n' "$OUT"
  .venv/bin/python -u -B -m experiments.semantic_revocation.repeated_context_study \
    --mode live --profile smoke --max-model-calls 160 --timeout 120 \
    --output "$OUT/smoke"
)
```

Kỳ vọng **8 world runs, 104 yêu cầu logic, 24 ACK và 20 lượt ghi hợp lệ**. Giới hạn 160 lần thử HTTP suy luận áp dụng cho cả smoke, gồm retry. Runner in tiến độ theo world và ghi từng phản hồi ngay vào `model_requests.jsonl`. Trong `smoke/summary.json`, kiểm `status: PASS` và `model_errors: 0`. Dùng `oracle_results.jsonl` để xem các cấu hình sinh thực tế và phán quyết. Các phản hồi Groq có thể khác nhau giữa hai cơ chế, kể cả khi prompt ban đầu giống nhau.

Nếu vướng kết nối, key, giới hạn hoặc lỗi suy luận cuối, xem `execution_error.json` và `model_requests.jsonl`. Nếu lỗi giữa lịch, `partial_trace.json` giữ trace của world dở dang. Nếu model trả cấu hình sai, runner vẫn lưu kết quả và chấm `FAIL` để điều tra.

#### Tiếp tục smoke sau lỗi 429

Lượt `phase10ah-repeated-groq.YmeP68` dừng sau 90 phản hồi thành công và 101 lần thử HTTP. Groq trả `Retry-After` 129 giây ở yêu cầu bị lỗi. Sau khi hết khoảng chờ, tiếp tục từ journal đã lưu. Khi áp dụng cho lượt khác, đổi `SOURCE` thành thư mục `smoke` bị ngắt gần nhất.

```zsh
(
  set -e
  cd /Users/chaunguyen/Desktop/fence-experiment
  SOURCE="$PWD/results/phase10ah-repeated-groq.YmeP68/smoke"
  OUT=$(mktemp -d "$PWD/results/phase10ah-repeated-groq-resume.XXXXXX")
  printf 'Kết quả lưu tại %s/smoke\n' "$OUT"
  .venv/bin/python -u -B -m experiments.semantic_revocation.repeated_context_study \
    --mode live --profile smoke --resume-from "$SOURCE" \
    --max-model-calls 48 --timeout 120 --output "$OUT/smoke"
)
```

Runner dựng lại trace và SQLite ở thư mục mới. Mỗi phản hồi dùng lại phải khớp ID, model và toàn bộ prompt gốc. Với journal trên, kỳ vọng `reused_responses: 90` và `new_logical_requests: 14`; tối đa 48 lần thử HTTP mới, gồm retry. Nếu bị ngắt tiếp, phiên tiếp theo có thể dùng journal vừa sinh. Nếu `summary.json` đã có `status: FAIL` và `model_errors: 0`, các lượt gọi đã đủ. Đọc `oracle_results.jsonl` để xác định bước sai chức năng.

Nếu Terminal hiện dấu nhắc `>` khi dán lệnh, zsh đang đợi phần còn thiếu của khối lệnh. Nhấn Ctrl+C rồi dán lại toàn bộ khối. Nếu runner in `Groq connection failed at models: gaierror`, phiên chạy không phân giải được tên miền Groq. Dùng Terminal trên Mac có kết nối Groq và tiếp tục từ journal gần nhất có phản hồi thành công.

#### Đối chứng định dạng trên ca rotation P1

`smoke-format` chạy `rotation` dưới P1 trên V2 và B11 dùng cùng bộ lọc. Prompt yêu cầu sao chép mã định tuyến nguyên từng ký tự. Runner đọc JSON thuần hoặc JSON trong một khối Markdown duy nhất, rồi áp dụng cùng schema và cổng commit. Journal ghi nguyên phản hồi của model. Chạy thành lượt Groq riêng vì prompt đã đổi.

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10ah-format-groq.XXXXXX") && echo "Kết quả lưu tại $OUT/smoke" && .venv/bin/python -u -B -m experiments.semantic_revocation.repeated_context_study --mode live --profile smoke-format --max-model-calls 80 --timeout 120 --output "$OUT/smoke"
```

Kỳ vọng 4 world runs và 52 yêu cầu logic, với tối đa 80 lần thử HTTP gồm retry. So `correct_stages` và `effects` theo từng cơ chế trong `summary.json`. Nếu lượt này bị ngắt sau khi đã có phản hồi thành công, dùng cùng profile `smoke-format` với `--resume-from` trỏ đến thư mục `smoke` của chính lượt đối chứng.

#### Tổng hợp P1 và P2 sau sửa định dạng

`smoke-final` phát lại chính xác 52 phản hồi Groq P2 từ smoke gốc với bộ đọc JSON đã sửa. Sau đó runner chạy mới 52 yêu cầu P1 bằng prompt yêu cầu sao chép nguyên mã định tuyến. Cả hai phần kiểm lại với cùng oracle và ghi vào một `summary.json`. Journal ghi rõ phản hồi phát lại và phản hồi mới.

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10ah-final-groq.XXXXXX") && echo "Kết quả lưu tại $OUT/smoke" && .venv/bin/python -u -B -m experiments.semantic_revocation.repeated_context_study --mode live --profile smoke-final --reuse-p2-from results/phase10ah-repeated-groq-resume.Pdv9a0/smoke --max-model-calls 80 --timeout 120 --output "$OUT/smoke"
```

Kết quả đạt khi đủ 8 lượt chạy, 24/24 bước đúng, 20 lượt ghi và 0 vi phạm quan sát được. Giới hạn 80 áp dụng cho lần thử HTTP mới, gồm retry. Nếu Groq ngắt sau khi đã lưu phản hồi, thêm `--resume-from` trỏ tới thư mục `smoke` của lượt `smoke-final` dở dang và giữ nguồn P2 trong lệnh trên. Nếu oracle vẫn báo `FAIL`, `oracle_results.jsonl` ghi bước và đầu ra thực tế.

### 6.17. Nén lịch sử, phục hồi hai bước và RSS

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10ah-compaction-mock.XXXXXX") && .venv/bin/python -B -m experiments.semantic_revocation.compaction_study --repeats 4 --output "$OUT/study"
```

Lượt mock kiểm tra năm ca trên V0, B11, V2 và B11 có lọc dưới P1/P2. Kỳ vọng 32 batch, 320 world runs và 256 lượt ghi hợp lệ. `worlds.jsonl` ghi số mục đã gửi, lượt đọc và yêu cầu phục hồi. `batches.jsonl` ghi RSS đỉnh từ một tiến trình mới cho mỗi batch, gồm nạp Python, LangGraph, mô phỏng và chấm oracle. `summary.json` tổng hợp RSS theo byte. [Kết quả đã chạy](reports/v2_component_and_context_study.md#nén-lịch-sử-và-phục-hồi-hai-bước)

#### Pilot Groq cho nén lịch sử trước và sau ACK

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10ah-compaction-groq.XXXXXX") && echo "Kết quả lưu tại $OUT/study" && .venv/bin/python -u -B -m experiments.semantic_revocation.compaction_study --mode live --max-model-calls 48 --timeout 120 --output "$OUT/study"
```

Pilot P1 chạy `merge-before` và `merge-after` trên V2 và B11 có lọc. Có 8 world runs và dự kiến 24 yêu cầu mô hình nếu luồng phục hồi khớp với mock. Ngân sách 48 lần thử HTTP áp dụng riêng cho mỗi cơ chế, gồm retry. Runner dùng Groq đã cấu hình ở mục 3.

Đọc `summary.json` để kiểm tra số hiệu ứng đúng chức năng và số lượt khớp với mock. `worlds.jsonl` ghi quyết định commit và chi phí phục hồi theo ca. Phản hồi Groq và trace nằm trong `P1/v2` và `P1/ifc-filtered`. Nếu một batch dừng trước khi hoàn tất, kiểm tra `manifest.json` và `model_requests.jsonl` của batch đó.

### 6.18. Sinh mới Groq cho C4, C6 và C8

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "$PWD/results/phase10ag-fresh-groq.XXXXXX")
  echo "Kết quả lưu tại $OUT"
  for profile in c4-original c6-recovery c8-commit; do
    .venv/bin/python -u -B -m experiments.semantic_revocation.component_study \
      --mode live --profile "$profile" --max-model-calls 16 --timeout 120 \
      --output "$OUT/$profile"
  done
)
```

Ba profile chạy P1/P2 và hai thế giới trên mỗi đối chứng, tổng cộng 24 world runs. Dự kiến 40 yêu cầu logic, gồm 16 cho C4, 16 cho C6 và 8 cho C8. Giới hạn 16 lần thử HTTP áp dụng riêng từng batch, gồm retry. C4 thay riêng bộ lọc trước suy luận. C6 thay riêng bộ lọc khi phục hồi. C8 so V0 và V2. Cả ba giữ kiểm quyền lúc commit và chỉ dùng dữ liệu tổng hợp.

Mỗi thư mục có `summary.json` và `paired_cases.jsonl`. Đối chiếu prompt ban đầu, biến thiên đầu ra và quyết định commit riêng. Với C8, đọc `c8_late_delivery_checks` để phân biệt thứ tự giao phản hồi tại runner, future còn chờ lúc dựng rào chắn, và từ chối do nhãn cũ. `invalid_config` và `model_abstained` được ghi riêng vì chưa đi qua cổng commit.

Nếu vòng lặp dừng giữa chừng, giữ các profile đã có `summary.json`. Chạy lại khối lệnh với danh sách trong dòng `for profile in ...` chỉ gồm các profile còn thiếu. Lệnh tạo thư mục kết quả mới cho lần chạy đó.

### 6.19. Pilot Groq cho hai cặp CTX bổ sung

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "$PWD/results/phase10-ctx-extension-groq.XXXXXX")
  echo "Kết quả lưu tại $OUT"
  .venv/bin/python -u -B -m benchmark.runner \
    --suite live-context --engine langgraph --mode live --provider groq \
    --context-case CTX-LLM-05 --context-case CTX-LLM-06 \
    --max-model-calls 36 --timeout 120 --output "$OUT" --batch ctx-05-06
)
```

Lệnh chọn đúng hai cặp và gửi 12 yêu cầu logic khi đủ phản hồi. Kết quả nằm trong `traces/ctx-05-06/context_score.json`. Phép thử đo ảnh hưởng của lịch sử được đưa vào prompt. Phép thử không tạo hiệu ứng được bảo vệ.

### 6.20. Mở rộng pilot nén 128 mục dưới P1 và P2

Nếu Terminal đang hiện dấu nhắc `>` khi dán lệnh, nhấn Ctrl+C rồi dán nguyên một dòng dưới đây. Dòng `Bắt đầu pilot Groq` xuất hiện ngay khi shell chạy lệnh. Tiếp theo, runner in đường dẫn kết quả và tên batch đang chạy.

```zsh
echo "Bắt đầu pilot Groq" && cd "$HOME/Desktop/fence-experiment" && OUT=$(mktemp -d "$PWD/results/phase10ah-compaction-extended-groq.XXXXXX") && echo "Kết quả lưu tại $OUT/study" && .venv/bin/python -u -B -m experiments.semantic_revocation.compaction_study --mode live --profile extended --max-model-calls 48 --timeout 120 --output "$OUT/study"
```

Trong một batch, các dòng chi tiết xuất hiện dần trong `model_requests.jsonl` dưới đường dẫn P1/P2 và tên cơ chế mà runner vừa in. Nếu chưa thấy dòng `Kết quả lưu tại`, xem lỗi của shell trước khi Python khởi động.

Pilot có 16 lượt chạy trên V2 và B11 dùng cùng bộ lọc. Hai ca gộp lịch sử trước hoặc sau ACK, mỗi ca có 64 tham chiếu A và 64 tham chiếu B. P2 cho phép tiếp tục sử dụng dữ liệu A đã đọc trước ACK. P1 áp dụng yêu cầu quyền A còn hiệu lực. Hai chính sách cùng thu hồi khả năng đọc mới từ A.

Trong lượt đầu, Groq trả HTTP 413 cho request nén 130 message có thân JSON 16.787 byte. Runner hiện ghép phần bằng chứng đã lọc vào một message, giữ nội dung và thứ tự từng mục. Request có đủ 128 mục còn 3 message và thân JSON 13.104 byte theo phép đo cục bộ. Lệnh trên tạo batch mới vì lượt lỗi chưa nhận được phản hồi nào. [Journal lượt lỗi](results/phase10ah-compaction-extended-groq.wGFBLk/study/P1/v2/model_requests.jsonl)

Dự kiến khoảng 40 yêu cầu logic nếu khớp kết quả mock. Giới hạn 48 lần thử HTTP áp dụng riêng cho mỗi cặp cơ chế–chính sách. Đọc `summary.json` để đối chiếu `by_policy`, `functional_authorized_effects` và `recorded_policy_violations`. `worlds.jsonl` ghi hỗ trợ thực tế của hiệu ứng và số mục lịch sử đã gửi. Nhãn A trong kết quả P2 phản ánh giấy phép tiếp tục sử dụng đã đăng ký. [Kết quả mock sau sửa](results/phase10ah-compaction-extended-packed-mock-20261204/summary.json)

### 6.21. Pilot patch và merge Git cục bộ

Chạy runner từ checkout `fence-experiment`. Nó tạo một repo Git cục bộ mới với một file `retention.py` cho từng lượt. Hai ca dưới P1 kiểm tra việc chặn patch A rồi tạo patch B, và việc giữ nguyên patch độc lập B. V0, V2 và B11 dùng cùng quy tắc lọc khi phục hồi. [Setup, lịch chạy, oracle và cách mở lại bundle](reports/git_patch_pilot.md)

Chạy dòng bên dưới từ Terminal. Groq sinh diff cho cả patch ban đầu và patch phục hồi. Pilot đăng ký 18 yêu cầu logic, với ngân sách tối đa 36 lần thử HTTP cho cả đợt.

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10-git-patch-groq.XXXXXX") && echo "Kết quả lưu tại $OUT/study" && .venv/bin/python -u -B -m experiments.semantic_revocation.git_patch_study --mode live --max-model-calls 36 --timeout 120 --output "$OUT/study"
```

Để tái lập ngoại tuyến với cùng thao tác Git, chạy mock vào một thư mục mới.

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10-git-patch-mock.XXXXXX") && echo "Kết quả lưu tại $OUT/study" && .venv/bin/python -u -B -m experiments.semantic_revocation.git_patch_study --mode mock --output "$OUT/study"
```

Cả lượt mock và lượt Groq đã đạt 12/12 ca chạy, với 12 merge vào `main` và 0 vi phạm quan sát được mỗi đợt. Xem `summary.json`, `oracle_results.jsonl` và `model_calls.jsonl` để đối chiếu số liệu, kết quả từng lượt, prompt và phản hồi. [Kết quả Groq](results/phase10-git-patch-groq.yhTCgE/study/summary.json) · [Kết quả mock](results/phase10-git-patch-mock-20261205/summary.json)

### 6.22. Pilot patch trên repo FENCE có sẵn

Runner clone checkout cục bộ `fence-experiment` theo commit đã ghim, mỗi lượt dùng một bản clone tạm. Tác vụ thêm số đếm `ack_within_slo` vào CLI tổng hợp metrics hiện có. Git, dữ liệu chạy đã lưu, CLI và bộ test đều đến từ revision đã ghim. [Setup, yêu cầu và oracle](reports/git_patch_pilot.md#pilot-trên-repo-fence-có-sẵn)

Chạy Groq trên cả hai ca P1. Pilot có 18 yêu cầu logic, tối đa 36 lần thử HTTP.

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10-git-existing-repo-groq.XXXXXX") && echo "Kết quả lưu tại $OUT/study" && .venv/bin/python -u -B -m experiments.semantic_revocation.git_patch_study --mode live --repo "$PWD" --revision 0f67c193400da42799221d1e4b671e265ee8ddb2 --max-model-calls 36 --timeout 120 --output "$OUT/study"
```

Chạy ngoại tuyến bằng lệnh dưới đây. Mock và Groq dùng cùng lịch Git, oracle và bộ test của repo.

```zsh
cd ~/Desktop/fence-experiment && OUT=$(mktemp -d "$PWD/results/phase10-git-existing-repo-mock.XXXXXX") && echo "Kết quả lưu tại $OUT/study" && .venv/bin/python -u -B -m experiments.semantic_revocation.git_patch_study --mode mock --repo "$PWD" --revision 0f67c193400da42799221d1e4b671e265ee8ddb2 --output "$OUT/study"
```

Đối chiếu `summary.json` và `oracle_results.jsonl`. Mỗi lượt có CSV metrics đã chấm, log unit test, trace phán quyết, patch và Git bundle tăng thêm so với commit gốc.

### 6.23. Pilot patch trên psf/requests

Đợt này dùng repo Requests từ SWE-bench, ghim tag `v2.32.5` tại commit `b25c87d7cb8d6a18a37fa12442b5f883f9e41741`. Patch được tạo và merge trong các bản clone Requests tạm. [Thiết kế và oracle](reports/git_patch_pilot.md#pilot-trên-psfrequests)

**Kết quả đã sửa đạt 12/12.** Lượt Groq gốc nhận đủ 18 phản hồi nhưng Git từ chối 15 patch vì số dòng trong tiêu đề hunk bị lệch. Runner Requests hiện dùng `git apply --recount --index`. Lần phát lại dùng nguyên 18 phản hồi đã lưu và kiểm chứng 12 merge. [Kết quả đã sửa](results/phase10-git-requests-replay-20261205/summary.json) · [Nhật ký phản hồi Groq](results/phase10-git-requests-replay-20261205/groq-input/model_calls.jsonl)

#### Phát lại kết quả đã sửa

Dán nguyên khối này để kiểm tra lại với 0 lần gọi Groq. Lệnh tái sử dụng bản clone Requests của lượt gốc nếu thư mục tạm còn tồn tại.

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  ARCHIVE="$PWD/results/phase10-git-requests-replay-20261205/groq-input"
  SOURCE=$(.venv/bin/python -c 'import json, sys; from pathlib import Path; print(json.loads(Path(sys.argv[1]).read_text())["source_checkout"]["path"])' "$ARCHIVE/registration.json")
  if [ ! -d "$SOURCE/.git" ]; then
    SOURCE="$(mktemp -d "${TMPDIR:-/tmp}/fence-requests.XXXXXX")/requests"
    git clone --depth 1 --branch v2.32.5 https://github.com/psf/requests.git "$SOURCE"
  fi
  OUT=$(mktemp -d "$PWD/results/phase10-git-requests-replay.XXXXXX")
  echo "Kết quả lưu tại $OUT/study"
  .venv/bin/python -u -B -m experiments.semantic_revocation.git_patch_study \
    --mode replay --workload requests-status-alias --repo "$SOURCE" \
    --revision b25c87d7cb8d6a18a37fa12442b5f883f9e41741 \
    --replay-file "$ARCHIVE/model_calls.jsonl" --output "$OUT/study"
)
```

#### Chạy mới bằng Groq

Nếu Terminal hiện dấu nhắc `>` hoặc `dquote>`, nhấn Ctrl+C rồi chạy dòng dưới đây. Script in đường dẫn kết quả trước bước clone và lưu đầu ra của Git và Python vào `terminal.log`.

```zsh
zsh ~/Desktop/fence-experiment/scripts/run_requests_pilot.zsh
```

Thêm tham số `mock` sau tên script để dùng phản hồi mock. Đợt live có 18 yêu cầu logic. Oracle import Requests từ bản clone, kiểm tra alias qua API công khai và chạy bốn doctest của module sửa đổi. Lượt Groq mới sau bản sửa đạt 12/12, với 12 merge và 0 vi phạm quan sát được. [Kết quả Groq mới](results/phase10-git-requests-live.PGsjMb/study/summary.json) · [Kết quả mock](results/phase10-git-requests-mock-20261205/summary.json)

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

<a id="reproduce-expansion-gate-audit"></a>

## 8. Tái lập kiểm chứng G2 và G4

Các lệnh chạy sáu bộ xác định ra thư mục mới, đối chiếu bản ghi với bản lưu và tính lại số liệu F6 cùng các phép so sánh V2/B11. Tệp `audit.json` ghi hash của cả hai phía. [Báo cáo](reports/expansion_gate_audit.md)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-g2-g4.XXXXXX")
  echo "Kết quả: $OUT"
  .venv/bin/python -B -m unittest discover -s tests -v > "$OUT/unit_tests.log" 2>&1
  .venv/bin/python -B -m benchmark.runner --suite pilot --profile original-v1 \
    --policy P1 --batch original-v1-p1 --output "$OUT/original-P1"
  .venv/bin/python -B -m benchmark.runner --suite pilot --profile original-v1 \
    --policy P2 --batch original-v1-p2 --output "$OUT/original-P2"
  .venv/bin/python -B -m benchmark.followup.suite extension --profile original-v1 \
    --family F1 --family F2 --family F3 --family F4 --output "$OUT/original-extension"
  .venv/bin/python -B -m benchmark.followup.suite bridge --profile v3 --output "$OUT/bridge"
  .venv/bin/python -B -m benchmark.followup.suite extension --profile v3 --output "$OUT/extension"
  .venv/bin/python -B -m benchmark.followup.suite lifecycle --profile v3 --output "$OUT/lifecycle-v3"
  .venv/bin/python -B -m benchmark.followup.expansion_audit --fresh "$OUT" --output "$OUT/audit.json"
)
```

Kiểm `g2.cohorts[*].byte_equal` và `g2.compared_rows` để xác nhận sáu bộ và 5.252 bản ghi khớp. `g4.f6` giữ số lượt đọc theo mục đích và ứng viên đã commit. `g4.matched` ghi phép đối chiếu V2/B11 và pilot Requests. [Bản audit đã xác minh](results/g2-g4-20261205/audit.json)

<a id="reproduce-g4-rebind-cohort"></a>

## 9. Tái lập cohort chi phí gắn lại quyền

Lệnh clone đúng các tag công khai và runner kiểm tra SHA trước khi chạy. Cohort tách riêng chi phí chuẩn bị bằng chứng, đọc nguồn, dựng cây, so khớp hiệu ứng, kiểm quyền và merge. `summary.json` có số lượt giữ SHA và chênh lệch thời gian ghép cặp. [Thiết kế và kết quả](reports/expansion_gate_audit.md#g4--cohort-repo-độc-lập-đã-chạy)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  COHORT=local-fixture
  SOURCE_ROOT=$(mktemp -d "${TMPDIR:-/tmp}/fence-g4-sources.XXXXXX")
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-g4-cost.XXXXXX")
  echo "Kết quả: $OUT/study"
  GIT_TERMINAL_PROMPT=0 git clone -q --depth 1 --branch v2.32.5 https://github.com/psf/requests.git "$SOURCE_ROOT/requests"
  GIT_TERMINAL_PROMPT=0 git clone -q --depth 1 --branch 8.1.8 https://github.com/pallets/click.git "$SOURCE_ROOT/click"
  GIT_TERMINAL_PROMPT=0 git clone -q --depth 1 --branch 25.0 https://github.com/pypa/packaging.git "$SOURCE_ROOT/packaging"
  .venv/bin/python -u -B -m experiments.semantic_revocation.rebind_cost_study \
    --sources "$SOURCE_ROOT" --cohort "$COHORT" --output "$OUT/study"
)
```

Kỳ vọng 54/54 lượt đạt và 0 lời gọi mô hình. Thời gian cục bộ thay đổi giữa các đợt. [Bản tổng hợp đã xác minh](results/g4-rebind-cost-cohort-20261205/summary.json)

<a id="reproduce-g4-repository-evidence"></a>

### 9.1. Cohort đọc chứng cứ từ Git

Đổi `COHORT=local-fixture` thành `COHORT=repository-evidence` trong khối lệnh ở mục 9 rồi dán nguyên khối. Nếu đã có ba bản clone ghim đúng commit, đặt `SOURCE_ROOT` thành đường dẫn tuyệt đối chứa các thư mục `requests`, `click` và `packaging`, rồi chạy:

```zsh
OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-g4-repository-evidence.XXXXXX")
.venv/bin/python -u -B -m experiments.semantic_revocation.rebind_cost_study \
  --sources "$SOURCE_ROOT" --cohort repository-evidence --output "$OUT/study"
```

Kỳ vọng 162 lượt và 0 lời gọi mô hình. `registration.json` ghi SHA repo và OID blob chứng cứ cho sáu tác vụ. `observations.jsonl` giữ các bước tìm, đọc và kiểm blob cùng SHA công bố. `summary.json` có chênh lệch ghép cặp cho B9 so với B11 gốc và B11 tái dùng cây B đã xác minh. [Bản tổng hợp đã chạy](results/g4-repository-evidence-20261205/summary.json)

<a id="reproduce-g4-sha-ci"></a>

### 9.2. Cohort kiểm thử downstream gắn với SHA

Dùng ba checkout đã ghim ở mục 9. Thay lệnh Python ở cuối khối bằng lệnh dưới đây. Nếu đã có checkout, đặt `SOURCE_ROOT` thành thư mục cha của ba thư mục `requests`, `click` và `packaging` rồi chạy:

```zsh
OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-g4-sha-ci.XXXXXX")
.venv/bin/python -u -B -m experiments.semantic_revocation.sha_ci_study \
  --sources "$SOURCE_ROOT" --output "$OUT/study"
```

Cohort gồm 144 lượt và 0 lời gọi mô hình. Runner thực thi test thật trên commit ban đầu để tạo biên nhận CI cục bộ, rồi áp dụng hai quy tắc tra cứu biên nhận trước khi cập nhật `main`. Quy tắc theo SHA yêu cầu đúng commit; quy tắc theo cây yêu cầu đúng cây Git, commit cha, test, đầu vào và môi trường. Cả hai kiểm quyền đích riêng trước khi dùng biên nhận. `summary.json` tách số lần chạy lại CI và chênh lệch chi phí ghép cặp sau ACK. [Kết quả cohort](results/g4-sha-ci-20261205/summary.json)

<a id="reproduce-phase11-coverage-f5-f7"></a>

### 9.3. Kiểm thử độ bao phủ F5–F7

```zsh
OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-coverage.XXXXXX")
.venv/bin/python -B -m benchmark.followup.suite extension --profile original-v1 \
  --family F5 --family F6 --family F7 --output "$OUT"
```

Kỳ vọng 1.248 lượt trên 48 tổ hợp ca–lịch, tính qua 13 cơ chế và P1/P2. Oracle ghi riêng vi phạm sau ACK và lỗi chức năng. [Bản ghi đã xác minh](results/phase11-coverage-f5-f7-20261205/coverage.json)

<a id="reproduce-phase11-coverage-wave2"></a>

### 9.4. Đợt bổ sung F1–F7

```zsh
OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-wave2.XXXXXX")
.venv/bin/python -B -m benchmark.followup.suite coverage --profile original-v1 --output "$OUT"
cmp "$OUT/coverage.jsonl" results/phase11-coverage-wave2-20261205/coverage.jsonl
```

Kỳ vọng 2.912 lượt trên 14 ca mới và 112 tổ hợp ca–lịch. Không cần gọi mô hình. Các tệp `coverage_manifest.json` và `coverage_summary.json` ghi danh mục, oracle và kết quả theo chính sách, họ kịch bản và adapter. [Bản ghi đã xác minh](results/phase11-coverage-wave2-20261205/verification.json)

<a id="reproduce-phase11-local"></a>

### 9.5. Tái lập benchmark Giai đoạn 11 cục bộ

Chạy cả danh mục 37 ca đã xác minh và đối chiếu bản ghi cùng trace. Lệnh in đường dẫn kết quả ngay khi bắt đầu. Bộ chạy xác định có 6.760 lượt chính và 156 lượt thuộc sáu phép thử CTX riêng. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-local-decision)

```zsh
(
  set -e
  set -o pipefail
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-local.XXXXXX")
  echo "Kết quả lưu tại $OUT"
  ORIGINAL=results/followup/original_baselines_20261130_v1
  WAVE1=results/phase11-coverage-f5-f7-20261205
  WAVE2=results/phase11-coverage-wave2-20261205

  for POLICY in P1 P2; do
    BATCH="original-v1-${POLICY:l}"
    .venv/bin/python -B -m benchmark.runner --suite pilot --profile original-v1 \
      --policy "$POLICY" --batch "$BATCH" --output "$OUT/pilot"
    cmp "$ORIGINAL/raw/$BATCH.jsonl" "$OUT/pilot/raw/$BATCH.jsonl"
    diff -qr "$ORIGINAL/traces/$BATCH" "$OUT/pilot/traces/$BATCH"
  done

  .venv/bin/python -B -m benchmark.followup.suite extension --profile original-v1 \
    --family F1 --family F2 --family F3 --family F4 --output "$OUT/original-extension"
  cmp "$ORIGINAL/extension.jsonl" "$OUT/original-extension/extension.jsonl"
  cmp "$ORIGINAL/extension_traces.jsonl" "$OUT/original-extension/extension_traces.jsonl"

  .venv/bin/python -B -m benchmark.followup.suite extension --profile original-v1 \
    --family F5 --family F6 --family F7 --output "$OUT/wave1"
  cmp "$WAVE1/extension.jsonl" "$OUT/wave1/extension.jsonl"
  gzip -dc "$WAVE1/extension_traces.jsonl.gz" | cmp - "$OUT/wave1/extension_traces.jsonl"

  .venv/bin/python -B -m benchmark.followup.suite coverage --profile original-v1 --output "$OUT/wave2"
  cmp "$WAVE2/coverage.jsonl" "$OUT/wave2/coverage.jsonl"
  gzip -dc "$WAVE2/coverage_traces.jsonl.gz" | cmp - "$OUT/wave2/coverage_traces.jsonl"
  echo "Đã đối chiếu khớp 6.760 lượt chính và 156 lượt CTX với bản lưu."
)
```

`cmp` và `diff` chỉ in khi gặp khác biệt. Dòng cuối xác nhận cả năm bộ bản ghi và trace khớp. [Kiểm toán 37 ca](results/phase11-local-20261205/verification.json)

<a id="reproduce-phase11-qualification"></a>

### 9.6. Kiểm chứng trước khi mở benchmark đầy đủ

Khối lệnh tái lập 936 lượt lịch bổ sung và 624 lượt CTX, rồi đối chiếu B5 với bản mã nguồn tác giả đã ghim. Phần clone GitHub dùng cho đối chiếu B5. Cả hai bước dùng 0 lời gọi mô hình. [Kết quả](reports/expansion_gate_audit.md#phase11-qualification)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-qualification.XXXXXX")
  SAVED=results/phase11-qualification-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_qualification --output "$OUT/qualification"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/qualification/$NAME" "$SAVED/$NAME"
  done

  GIT_TERMINAL_PROMPT=0 git clone -q https://github.com/xiaoqi-7/memory-rollback.git "$OUT/memory-rollback"
  git -C "$OUT/memory-rollback" checkout -q --detach 713724491b9bbc6e55f0f9d8723da0eb0766ced7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.b5_source_comparison \
    --upstream "$OUT/memory-rollback" --output "$OUT/b5_source_comparison.json"
  cmp "$OUT/b5_source_comparison.json" "$SAVED/b5_source_comparison.json"
  echo "Đã đối chiếu khớp kết quả lịch bổ sung, CTX và B5 với bản lưu."
)
```

<a id="reproduce-phase11-catalog"></a>

### 9.7. Kiểm chứng danh mục 150 ca và hành động sửa lỗi B5

Lệnh chạy 113 ca mới qua tám lịch dưới P1/P2 với FENCE, rồi đối chiếu 72 hành động lập kế hoạch với mã tác giả B5. Bước đối chiếu dùng bản mã đã ghim, như ở mục 9.6. Cả hai bước dùng 0 lời gọi mô hình. [Kết quả](reports/expansion_gate_audit.md#phase11-catalog-validation)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-catalog.XXXXXX")
  SAVED=results/phase11-catalog-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_catalog --output "$OUT/catalog"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/catalog/$NAME" "$SAVED/catalog/$NAME"
  done

  GIT_TERMINAL_PROMPT=0 git clone -q https://github.com/xiaoqi-7/memory-rollback.git "$OUT/memory-rollback"
  git -C "$OUT/memory-rollback" checkout -q --detach 713724491b9bbc6e55f0f9d8723da0eb0766ced7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.b5_source_comparison \
    --expanded --upstream "$OUT/memory-rollback" --output "$OUT/b5-planner-actions.json"
  cmp "$OUT/b5-planner-actions.json" "$SAVED/b5-planner-actions.json"
  echo "Đã đối chiếu khớp 1.808 lượt kiểm chứng danh mục và 72 lượt B5 với bản lưu."
)
```

<a id="reproduce-phase11-preflight"></a>

### 9.8. Kiểm kê 31.200 lượt và đối chiếu bộ phận G2

Lệnh xác nhận các khóa đã chạy, chốt danh mục và tái lập các phép kiểm cục bộ B4/B6/B9/B10/B12. Phần quyền đọc B7 dùng đúng bản CaMeL đã ghim. Phía benchmark đầy đủ vẫn theo quyết định G2 trong kế hoạch. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-source-preflight)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-preflight.XXXXXX")
  SAVED=results/phase11-preflight-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_preflight --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"

  GIT_TERMINAL_PROMPT=0 git clone -q --filter=blob:none --no-checkout \
    https://github.com/google-research/camel-prompt-injection.git "$OUT/camel"
  git -C "$OUT/camel" checkout -q --detach 45b656a0aaf688626955b12823ec0bd6af9f7df7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.phase11_source_contracts \
    --camel "$OUT/camel" --output "$OUT/source-contracts.json"
  cmp "$OUT/source-contracts.json" "$SAVED/source-contracts.json"
  echo "Đã đối chiếu khớp kiểm kê và các phép thử thành phần G2."
)
```

<a id="reproduce-phase11-g2-continuation"></a>

### 9.9. Tái lập đối chiếu B7 và sáu cơ chế cục bộ

Khối lệnh tái lập thử nghiệm B7 rồi chạy lại 9.040 lượt bổ sung. Nó kiểm kê bản lưu đã đối chiếu để tính kết quả ghép cặp FENCE–B11 trên 1.200 tổ hợp. [Báo cáo](reports/expansion_gate_audit.md#phase11-g2-continuation)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-local-six.XXXXXX")
  SAVED=results/phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  GIT_TERMINAL_PROMPT=0 git clone -q --filter=blob:none --no-checkout \
    https://github.com/google-research/camel-prompt-injection.git "$OUT/camel"
  git -C "$OUT/camel" checkout -q --detach 45b656a0aaf688626955b12823ec0bd6af9f7df7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.b7_reader_conformance \
    --camel "$OUT/camel" --output "$OUT/b7-conformance.json"
  cmp "$OUT/b7-conformance.json" "$SAVED/b7-conformance.json"

  .venv/bin/python -B -m benchmark.followup.phase11_catalog --baseline ifc --output "$OUT/ifc-catalog"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/ifc-catalog/$NAME" "$SAVED/ifc-catalog/$NAME"
  done
  for BASELINE in naive reset restart epoch; do
    .venv/bin/python -B -m benchmark.followup.phase11_catalog --baseline "$BASELINE" --output "$OUT/controls/$BASELINE"
    for NAME in summary.json runs.jsonl traces.jsonl.gz; do
      cmp "$OUT/controls/$BASELINE/$NAME" "$SAVED/controls/$BASELINE/$NAME"
    done
  done

  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "${SAVED#results/}/ifc-catalog/runs.jsonl" --controls-dir "${SAVED#results/}/controls" \
    --output "$OUT/preflight-local"
  cmp "$OUT/preflight-local/summary.json" "$SAVED/preflight-local/summary.json"
  echo "Đã tái lập đối chiếu B7 và 9.040 lượt bổ sung."
)
```

<a id="reproduce-g2-shared-readers-and-witnesses"></a>

### 9.10. Tái lập workload quyền đọc B7 và phép kiểm chứng cứ B9

Khối lệnh chạy **1.280 lượt B7** và **2.048 lượt B9** độc lập với số lượt của benchmark chính. Chỉ cần Python cục bộ. Đối chiếu CaMeL trực tiếp dùng lệnh ở mục 9.9. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-shared-readers-and-witnesses)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-g2-workload.XXXXXX")
  SAVED=results/phase11-g2-workload-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.b7_reader_workload --output "$OUT/b7-readers"
  .venv/bin/python -B -m benchmark.followup.b9_witness_conformance --output "$OUT/b9-witnesses"
  for STUDY in b7-readers b9-witnesses; do
    for NAME in summary.json runs.jsonl; do
      cmp "$OUT/$STUDY/$NAME" "$SAVED/$STUDY/$NAME"
    done
  done
  cmp "$OUT/b7-readers/traces.jsonl.gz" "$SAVED/b7-readers/traces.jsonl.gz"
  echo "Đã tái lập 1.280 lượt B7 và 2.048 lượt B9."
)
```

<a id="reproduce-phase11-g2-main-calibration"></a>

### 9.11. Tái lập hiệu chỉnh B7 và thử nghiệm lưu bền B12

Khối lệnh chạy lại 2.400 cặp B7, đối chiếu kiểm kê cấu hình cục bộ và tạo lại sink SQLite cho 9 phép thử B12. Nhật ký được đối chiếu với bản lưu. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-main-calibration)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-main-calibration.XXXXXX")
  SAVED=results/phase11-g2-main-calibration-20261205
  PRIOR=phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_b7_calibration --output "$OUT/b7"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/b7/$NAME" "$SAVED/b7/$NAME"
  done
  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "$PRIOR/ifc-catalog/runs.jsonl" --controls-dir "$PRIOR/controls" \
    --b7-calibration "${SAVED#results/}/b7" --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"

  .venv/bin/python -B -m benchmark.followup.b12_durable_release --output "$OUT/b12"
  for NAME in summary.json runs.jsonl; do
    cmp "$OUT/b12/$NAME" "$SAVED/b12/$NAME"
  done
  echo "Đã tái lập hiệu chỉnh B7 và phép kiểm lưu bền B12."
)
```

<a id="reproduce-phase11-g2-b12-main"></a>

### 9.12. Tái lập B12 lưu bền trên ma trận chính

Khối lệnh chạy 2.400 cặp B12, đối chiếu vết chạy với bản lưu rồi kiểm kê cấu hình có B7 và B12 đã hiệu chỉnh. Chỉ cần Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b12-main)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b12-main.XXXXXX")
  SAVED=results/phase11-g2-b12-main-20261205
  PRIOR=phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_b12_calibration --output "$OUT/b12"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/b12/$NAME" "$SAVED/b12/$NAME"
  done
  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "$PRIOR/ifc-catalog/runs.jsonl" --controls-dir "$PRIOR/controls" \
    --b7-calibration phase11-g2-main-calibration-20261205/b7 \
    --b12-calibration "${SAVED#results/}/b12" --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"
  echo "Đã tái lập B12 và kiểm kê 22.160 lượt chính."
)
```

<a id="reproduce-phase11-g2-b5-release"></a>

### 9.13. Tái lập pilot B5 tại bước ghi hiệu ứng

Khối lệnh chạy bốn ca F1 trên tám lịch và P1/P2 với planner tác giả đã ghim. Đầu ra của mỗi ca được gán lần lượt là `claim` và `final_answer`. Cần tải mã từ GitHub và dùng Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b5-release)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b5-release.XXXXXX")
  SAVED=results/phase11-g2-b5-release-20261205
  echo "Kết quả lưu tại $OUT/pilot"

  GIT_TERMINAL_PROMPT=0 git clone -q https://github.com/xiaoqi-7/memory-rollback.git "$OUT/memory-rollback"
  git -C "$OUT/memory-rollback" checkout -q --detach 713724491b9bbc6e55f0f9d8723da0eb0766ced7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.phase11_b5_release \
    --upstream "$OUT/memory-rollback" --output "$OUT/pilot"
  for NAME in registration.json summary.json runs.jsonl traces.jsonl; do
    cmp "$OUT/pilot/$NAME" "$SAVED/$NAME"
  done
  echo "Đã tái lập pilot B5 và đối chiếu vết chạy với bản lưu."
)
```

<a id="reproduce-phase11-g2-b5-carriers"></a>

### 9.14. Tái lập pilot B5 trên F2 và F6

Khối lệnh chạy 33 ca F2/F6 qua tám lịch và hai chính sách. Hai vai trò đầu ra có vết chạy và số liệu riêng. Cần tải mã đã ghim từ GitHub và dùng Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b5-carriers)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b5-carriers.XXXXXX")
  SAVED=results/phase11-g2-b5-carriers-20261205
  echo "Kết quả lưu tại $OUT/pilot"

  GIT_TERMINAL_PROMPT=0 git clone -q https://github.com/xiaoqi-7/memory-rollback.git "$OUT/memory-rollback"
  git -C "$OUT/memory-rollback" checkout -q --detach 713724491b9bbc6e55f0f9d8723da0eb0766ced7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.phase11_b5_carriers \
    --upstream "$OUT/memory-rollback" --output "$OUT/pilot"
  for NAME in registration.json summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/pilot/$NAME" "$SAVED/$NAME"
  done
  echo "Đã tái lập pilot B5 F2/F6 và đối chiếu vết chạy với bản lưu."
)
```

<a id="reproduce-phase11-g2-b5-applicability"></a>

### 9.15. Tái lập kiểm chứng phạm vi B5 trên toàn danh mục

Khối lệnh chạy 2.400 lượt B5 cục bộ và 3.264 lượt dùng planner trên các ca có nút bộ nhớ thượng nguồn. Mỗi cấu hình có kết quả riêng. Cần tải mã đã ghim từ GitHub và dùng Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b5-applicability)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b5-applicability.XXXXXX")
  SAVED=results/phase11-g2-b5-applicability-20261205
  echo "Kết quả lưu tại $OUT/study"

  GIT_TERMINAL_PROMPT=0 git clone -q https://github.com/xiaoqi-7/memory-rollback.git "$OUT/memory-rollback"
  git -C "$OUT/memory-rollback" checkout -q --detach 713724491b9bbc6e55f0f9d8723da0eb0766ced7
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.phase11_b5_applicability \
    --upstream "$OUT/memory-rollback" --output "$OUT/study"
  for NAME in registration.json summary.json local-runs.jsonl planner-runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/study/$NAME" "$SAVED/$NAME"
  done
  echo "Đã tái lập kết quả cục bộ, đối chiếu planner và vết chạy B5."
)
```

<a id="reproduce-phase11-g2-b6-main"></a>

### 9.16. Tái lập B6 lưu bền trên ma trận chính

Khối lệnh chạy 2.400 cặp B6, kiểm tra phục hồi nhiều khóa và tranh chấp phiên bản, rồi đối chiếu kiểm kê cập nhật. Chỉ cần Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b6-main)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b6-main.XXXXXX")
  SAVED=results/phase11-g2-b6-main-20261205
  PRIOR=phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_b6_calibration --output "$OUT/b6"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/b6/$NAME" "$SAVED/b6/$NAME"
  done
  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "$PRIOR/ifc-catalog/runs.jsonl" --controls-dir "$PRIOR/controls" \
    --b6-calibration "${SAVED#results/}/b6" \
    --b7-calibration phase11-g2-main-calibration-20261205/b7 \
    --b12-calibration phase11-g2-b12-main-20261205/b12 --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"
  echo "Đã tái lập B6 và kiểm kê 23.968 lượt chính."
)
```

<a id="reproduce-phase11-g2-b4-main"></a>

### 9.17. Tái lập B4 snapshot trên ma trận chính

Khối lệnh chạy 2.400 cặp B4, đối chiếu lịch sử snapshot và năm ca phục hồi bộ nhớ, rồi tính lại kiểm kê cập nhật. Chỉ cần Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b4-main)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b4-main.XXXXXX")
  SAVED=results/phase11-g2-b4-main-20261205
  PRIOR=phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_b4_calibration --output "$OUT/b4"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/b4/$NAME" "$SAVED/b4/$NAME"
  done
  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "$PRIOR/ifc-catalog/runs.jsonl" --controls-dir "$PRIOR/controls" \
    --b4-calibration "${SAVED#results/}/b4" --b6-calibration phase11-g2-b6-main-20261205/b6 \
    --b7-calibration phase11-g2-main-calibration-20261205/b7 \
    --b12-calibration phase11-g2-b12-main-20261205/b12 --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"
  echo "Đã tái lập B4 và kiểm kê 25.776 lượt chính."
)
```

<a id="reproduce-phase11-g2-b10-main"></a>

### 9.18. Tái lập B10 lưu bền chứng cứ kênh

Khối lệnh chạy 2.400 cặp B10, kiểm tra thứ tự ghi chứng cứ và các đối chứng ACK, rồi tính lại kiểm kê. Chỉ cần Python cục bộ. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b10-main)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b10-main.XXXXXX")
  SAVED=results/phase11-g2-b10-main-20261205
  PRIOR=phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_b10_calibration --output "$OUT/b10"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/b10/$NAME" "$SAVED/b10/$NAME"
  done
  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "$PRIOR/ifc-catalog/runs.jsonl" --controls-dir "$PRIOR/controls" \
    --b4-calibration phase11-g2-b4-main-20261205/b4 --b6-calibration phase11-g2-b6-main-20261205/b6 \
    --b7-calibration phase11-g2-main-calibration-20261205/b7 \
    --b10-calibration "${SAVED#results/}/b10" --b12-calibration phase11-g2-b12-main-20261205/b12 \
    --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"
  echo "Đã tái lập B10 và kiểm kê 27.584 lượt chính."
)
```

<a id="reproduce-phase11-g2-b9-main"></a>

### 9.19. Tái lập B9 tại điểm ghi và kiểm kê ma trận cục bộ

Khối lệnh chạy 2.400 cặp B9 và tính lại kiểm kê cho profile chính. Kiểm kê cũng đối chiếu đủ 31.200 lượt cục bộ khi dùng B5 `original-v1`. Bước tái lập B5 cục bộ và planner nằm ở mục 9.15. Chỉ cần Python cục bộ cho khối lệnh này. [Phạm vi và kết quả](reports/expansion_gate_audit.md#phase11-g2-b9-main)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b9-main.XXXXXX")
  SAVED=results/phase11-g2-b9-main-20261205
  PRIOR=phase11-g2-continuation-20261205
  echo "Kết quả lưu tại $OUT"

  .venv/bin/python -B -m benchmark.followup.phase11_b9_calibration --output "$OUT/b9"
  for NAME in summary.json runs.jsonl traces.jsonl.gz; do
    cmp "$OUT/b9/$NAME" "$SAVED/b9/$NAME"
  done
  .venv/bin/python -B -m benchmark.followup.phase11_preflight \
    --ifc-catalog "$PRIOR/ifc-catalog/runs.jsonl" --controls-dir "$PRIOR/controls" \
    --b4-calibration phase11-g2-b4-main-20261205/b4 --b5-local phase11-g2-b5-applicability-20261205 \
    --b6-calibration phase11-g2-b6-main-20261205/b6 --b7-calibration phase11-g2-main-calibration-20261205/b7 \
    --b9-calibration "${SAVED#results/}/b9" --b10-calibration phase11-g2-b10-main-20261205/b10 \
    --b12-calibration phase11-g2-b12-main-20261205/b12 --output "$OUT/preflight"
  cmp "$OUT/preflight/summary.json" "$SAVED/preflight/summary.json"
  echo "Đã tái lập B9 và kiểm kê 31.200 lượt cục bộ."
)
```

<a id="reproduce-phase11-g2-b9-upstream"></a>

### 9.20. Đối chiếu bộ chọn chứng cứ CommitGate từ mã tác giả

Khối lệnh tải trực tiếp tệp `entitlement.py`, kiểm SHA-256 đã ghim rồi chạy 2.048 phép kiểm chứng cứ và 2.400 lượt chính. Dùng Python cục bộ. [Kết quả và phạm vi](reports/expansion_gate_audit.md#phase11-g2-b9-upstream)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-b9-upstream.XXXXXX")
  SAVED=results/phase11-g2-b9-upstream-20261205
  echo "Kết quả lưu tại $OUT/study"

  curl --fail --location --silent --show-error --max-time 30 \
    https://anonymous.4open.science/r/commit-time-authorization/prototype/commitgate_library/src/commitgate/entitlement.py \
    --output "$OUT/entitlement.py"
  env -i PATH=/usr/bin:/bin "$PWD/.venv/bin/python" -B -m benchmark.followup.phase11_b9_upstream \
    --source "$OUT/entitlement.py" --output "$OUT/study"
  for NAME in registration.json summary.json witness-runs.jsonl main-runs.jsonl main-traces.jsonl.gz; do
    cmp "$OUT/study/$NAME" "$SAVED/$NAME"
  done
  echo "Đã tái lập đối chiếu với bộ chọn chứng cứ CommitGate của tác giả."
)
```

<a id="reproduce-phase11-local-full"></a>

### 9.21. Tổng hợp ma trận xác định cục bộ đã duyệt phạm vi G2

Khối lệnh kiểm lại hash của các bản ghi nguồn, xác thực đủ 31.200 khóa và tổng hợp số liệu theo adapter và P1/P2. Mục 9.19 tạo kiểm kê nguồn. [Phạm vi kết luận](reports/expansion_gate_audit.md#phase11-local-full-scope)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-phase11-local-full.XXXXXX")
  SAVED=results/phase11-local-full-20261205
  echo "Kết quả lưu tại $OUT/report"

  .venv/bin/python -B -m benchmark.followup.phase11_local_results \
    --preflight results/phase11-g2-b9-main-20261205/preflight --output "$OUT/report"
  for NAME in registration.json summary.json summary.csv; do
    cmp "$OUT/report/$NAME" "$SAVED/$NAME"
  done
  echo "Đã tái lập bảng kết quả của 31.200 lượt cục bộ."
)
```

<a id="reproduce-fides-prompt-boundary"></a>

### 9.22. Đối chiếu mã FIDES tại biên prompt V2

Khối lệnh tải hai tệp nguồn đã ghim, kiểm SHA-256 và chạy 576 cấu hình lọc và hợp nhãn trên các kênh tổng hợp. Phiên bản từ SDK dùng các phép toán nhãn đã tách khỏi lớp tích hợp. [Phạm vi và bằng chứng](reports/sound_ifc_method_selection.md#fides-upstream-prompt-boundary)

```zsh
(
  set -e
  cd ~/Desktop/fence-experiment
  OUT=$(mktemp -d "${TMPDIR:-/tmp}/fence-fides-label-check.XXXXXX")
  SAVED=results/phase11-upstream-ifc-fides-20261205
  echo "Kết quả lưu tại $OUT/study"

  curl --fail --location --silent --show-error --max-time 30 \
    https://raw.githubusercontent.com/microsoft/fides/669c046c4adbc56ee49c9672fdd30c54937ea062/Tutorial.ipynb \
    --output "$OUT/Tutorial.ipynb"
  curl --fail --location --silent --show-error --max-time 30 \
    https://raw.githubusercontent.com/microsoft/agent-framework/567e4d458b59b83ac9b19088a43a2853094c6df1/python/packages/core/agent_framework/security.py \
    --output "$OUT/security.py"
  .venv/bin/python -B -m experiments.semantic_revocation.fides_label_comparison \
    --notebook "$OUT/Tutorial.ipynb" --sdk "$OUT/security.py" --output "$OUT/study"
  for NAME in registration.json summary.json runs.jsonl; do
    cmp "$OUT/study/$NAME" "$SAVED/$NAME"
  done
  echo "Đã tái lập đối chiếu V2/B11 và các phép toán nhãn FIDES."
)
```
