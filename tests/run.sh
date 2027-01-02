#!/usr/bin/env bash
# Run the smoke tests against the latest published packages, each in a clean virtualenv.
# Requires uv (https://docs.astral.sh/uv/). Usage: tests/run.sh [--keep]
set -euo pipefail

TESTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/fi-skills-tests.XXXXXX")"
PY="${PYTHON_VERSION:-3.12}"
keep=false; [[ "${1:-}" == "--keep" ]] && keep=true
cleanup() { $keep || rm -rf "$WORK"; }
trap cleanup EXIT

status=0
run_suite() {  # name, test file, packages...
  local name="$1" test="$2"; shift 2
  echo "== $name: $*"
  uv venv -q --python "$PY" "$WORK/$name"
  uv pip install -q --python "$WORK/$name/bin/python" "$@"
  uv pip list --python "$WORK/$name/bin/python" 2>/dev/null | grep -iE '^(agent-learning-kit|futureagi|fi-instrumentation-otel|traceai-(openai|anthropic|langchain)|openai|anthropic|langchain-openai) ' || true
  # Run from the tests dir so _check is importable; PATH exposes the venv's console scripts.
  if ! (cd "$TESTS_DIR" && PATH="$WORK/$name/bin:$PATH" "$WORK/$name/bin/python" "$test"); then
    status=1
  fi
}

echo "== capabilities: standard library only"
(cd "$TESTS_DIR" && python3 test_capabilities.py) || status=1
echo "== mcp names: standard library only"
(cd "$TESTS_DIR" && python3 test_mcp_tool_names.py) || status=1
echo "== skill scripts: standard library only"
(cd "$TESTS_DIR" && python3 test_skill_scripts.py) || status=1

run_suite alk test_alk.py agent-learning-kit
run_suite sdk test_sdk_and_tracing.py futureagi fi-instrumentation-otel traceAI-openai openai httpx
run_suite platform test_platform_client.py futureagi
run_suite gaps test_tracing_gaps.py traceAI-anthropic anthropic traceAI-langchain langchain-openai traceAI-openai openai fi-instrumentation-otel
run_suite conflict test_namespace_conflict.py agent-learning-kit futureagi

exit $status
