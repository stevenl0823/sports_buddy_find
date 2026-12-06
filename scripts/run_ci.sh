#!/usr/bin/env bash
set -euo pipefail

echo "==> [1/4] Syntax & Static Integrity Checks (Python + JavaScript)"
python3 -m compileall -q src tests scripts
if command -v node >/dev/null 2>&1; then
  node --check src/web/app.js
fi

echo "==> [2/4] Core Unit + Step 1 Formal Requirements + Step 2 (70 Use Cases)"
python3 -m unittest \
  tests/test_models_and_guardrails.py \
  tests/test_occupancy.py \
  tests/test_matcher.py \
  tests/test_api.py \
  tests/test_step1_requirements.py \
  tests/test_step2_70_use_cases.py \
  -v

echo "==> [3/4] Step 3 End-to-End Live HTTP Integration & Performance SLA Tests"
python3 -m unittest tests/test_step3_integration_and_perf.py -v

echo "==> [4/4] Performance Benchmark Report"
python3 scripts/run_benchmarks.py

echo "==> ALL CI CHECKS PASSED SUCCESSFULLY!"
