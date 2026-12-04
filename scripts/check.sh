#!/usr/bin/env bash
# Execute all checks in order, record their real results, then fail if any failed.
set -euo pipefail

cd "$(dirname "$0")/.."
report=static-analysis.md
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
failed=0
step=0
python_path="$(command -v python)"

printf '# Static analysis and tests\n\n' > "$report"

run_check() {
  local name="$1" code=0
  shift
  step=$((step + 1))
  local log="$tmp/step-$step.log"
  if "$@" > "$log" 2>&1; then
    code=0
  else
    code=$?
    failed=1
  fi
  printf '\n[%s] %s: exit %s\n' "$step" "$name" "$code"
  cat "$log"
  {
    printf '## %s. %s\n\nExit code: **%s**\n\n' "$step" "$name" "$code"
    printf 'Command: `'
    printf '%s ' "$@"
    printf '`\n\n'
    printf '~~~~text\n'
    cat "$log"
    printf '\n~~~~\n\n'
  } >> "$report"
}

run_check Black python -m black --check --diff src tests vulture_whitelist.py
run_check Flake8 python -m flake8 src --extend-ignore=CCR001
run_check "Cognitive complexity" python -m flake8 src --max-cognitive-complexity=7 --select=CCR001
run_check Pyrefly pyrefly check --config pyrefly.toml --python-interpreter-path "$python_path"
run_check Vulture python -m vulture src vulture_whitelist.py
run_check Bandit python -m bandit -r src
run_check Pytest python -m pytest -q

if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  cat "$report" >> "$GITHUB_STEP_SUMMARY"
fi
exit "$failed"
