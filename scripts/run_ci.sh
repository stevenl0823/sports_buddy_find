#!/usr/bin/env bash
set -euo pipefail

echo "==> [1/4] Python and JavaScript syntax"
python3 -m compileall -q src tests scripts
python3 -m ruff check src tests scripts
for script in src/web/*.js; do
  node --check "$script"
done

echo "==> [2/4] JavaScript tests"
node --test tests/*.test.js

echo "==> [3/4] Python unit, HTTP integration, Chromium and performance tests"
# Keep load measurements out of the process retaining the full browser test suite.
python3 -m pytest -v --ignore=tests/test_step3_integration_and_perf.py
python3 -m pytest -v tests/test_step3_integration_and_perf.py

echo "==> [4/4] Performance and high-concurrency stress benchmarks"
python3 scripts/run_benchmarks.py

echo "==> All CI checks passed"
