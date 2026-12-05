#!/bin/zsh

set -e
set -o pipefail

echo "Bắt đầu pilot Requests"
cd -- "${0:A:h:h}"
mode=${1:-live}
if [[ "$mode" != live && "$mode" != mock ]]; then
  echo "Cách dùng: zsh scripts/run_requests_pilot.zsh [live|mock]" >&2
  exit 2
fi

revision=b25c87d7cb8d6a18a37fa12442b5f883f9e41741
out=$(mktemp -d "$PWD/results/phase10-git-requests-$mode.XXXXXX")
echo "Log Terminal: $out/terminal.log"
echo "Kết quả: $out/study/summary.json"

(
  set -e
  source_dir=$(mktemp -d "${TMPDIR:-/tmp}/fence-requests.XXXXXX")
  echo "Đang clone psf/requests v2.32.5..."
  GIT_TERMINAL_PROMPT=0 git clone --progress --depth 1 --branch v2.32.5 \
    https://github.com/psf/requests.git "$source_dir/requests"
  echo "Đang chạy pilot ở chế độ $mode..."
  .venv/bin/python -u -B -m experiments.semantic_revocation.git_patch_study \
    --mode "$mode" --workload requests-status-alias --repo "$source_dir/requests" \
    --revision "$revision" --max-model-calls 36 --timeout 120 --output "$out/study"
) 2>&1 | tee "$out/terminal.log"
