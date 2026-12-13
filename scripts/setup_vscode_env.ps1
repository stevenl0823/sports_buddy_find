$ErrorActionPreference = "Stop"

Write-Host "==> Creating local Python virtual environment (.venv) for VS Code..."
python -m venv .venv

Write-Host "==> Installing project and dev/test tools..."
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m playwright install chromium

Write-Host "==> Verifying test suite inside .venv..."
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

Write-Host ""
Write-Host "SUCCESS! Open this folder in VS Code and select '.venv\Scripts\python.exe' as your interpreter."
