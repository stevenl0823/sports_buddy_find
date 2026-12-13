#!/usr/bin/env bash
set -euo pipefail

echo "==> Creating local Python virtual environment (.venv) for VS Code..."
python3 -m venv .venv
source .venv/bin/activate

echo "==> Installing project and dev/test tools..."
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m playwright install chromium

echo "==> Verifying test suite inside .venv..."
python -m unittest discover -s tests -v

echo ""
echo "SUCCESS! Open this folder in VS Code and select '.venv/bin/python' as your interpreter."
