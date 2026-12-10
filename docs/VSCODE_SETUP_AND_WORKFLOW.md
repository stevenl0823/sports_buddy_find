# VS Code Local Setup, Testing & Improvement Guide

## 1. Where Do the Files Live? (GitHub Repository vs. Your Local Computer)

- **How Antigravity & Codex Work:** Antigravity runs in an isolated cloud Linux VM connected to your GitHub repository (`https://github.com/stevenl0823/sports_buddy_find`), NOT directly on your laptop's hard drive. Every file we created (`src/`, `tests/`, `.vscode/`, `.github/workflows/ci.yml`, `docs/`) is committed and pushed to your GitHub branch `feat/antigravity-sports-buddy-mvp` (keeping `main` clean while Codex works in parallel).
- **How to Get Local Files & Folders for VS Code:** Run these commands in your computer's terminal (macOS Terminal, Windows PowerShell, or VS Code's terminal) to download the entire project onto your local disk and open it in VS Code:

```bash
# If you have NOT cloned the repo on your computer yet:
git clone https://github.com/stevenl0823/sports_buddy_find.git
cd sports_buddy_find
git checkout feat/antigravity-sports-buddy-mvp
code .
```

*(If you ALREADY cloned `sports_buddy_find` earlier and only saw `README.md` on `main`, simply run `git fetch --all && git checkout feat/antigravity-sports-buddy-mvp` inside that folder!)*

---

## 2. One-Click Test Environment in VS Code (Pre-Configured in `.vscode/`)

This repository includes a complete `.vscode/` configuration out of the box:
- [`.vscode/settings.json`](../.vscode/settings.json) — Enables the **VS Code Testing Sidebar** (`unittest` auto-discovery across all `123` tests), Pylance type-checking, and format-on-save.
- [`.vscode/launch.json`](../.vscode/launch.json) — Adds 4 **`F5` Run & Debug** profiles (Live Reload Server, Full Test Suite Debugger, Single Test File Debugger, and Performance Benchmark Runner).
- [`.vscode/tasks.json`](../.vscode/tasks.json) — Adds 5 one-click tasks (`Setup Local Virtual Environment`, `Run All Automated Tests`, `Run Full Local CI Pipeline`, `Run Performance Benchmarks`, `Start Dev Server`).
- [`.vscode/extensions.json`](../.vscode/extensions.json) — Prompts VS Code to install recommended extensions with one click.
- [`vscode_api_playground.http`](../vscode_api_playground.http) — Interactive clickable API requests right inside VS Code.

### Step-by-Step Setup in VS Code (Takes ~60 Seconds)
1. **Open Folder:** Open the `sports_buddy_find` folder in VS Code (`File -> Open Folder...`).
2. **Install Recommended Extensions:** Click **Install** when VS Code prompts *"This workspace has extension recommendations"* in the bottom-right corner (installs Python, Pylance, Ruff, REST Client, Playwright, and GitLens).
3. **Create `.venv` via VS Code Task:**
   - Press `Cmd+Shift+P` (macOS) or `Ctrl+Shift+P` (Windows/Linux) -> type **`Tasks: Run Task`** -> select **`1. Setup Local Virtual Environment (.venv)`**.
   - Select `.venv` when VS Code asks to set the Python Interpreter (or `Python: Select Interpreter` -> `.venv`).
4. **Run & Inspect All 123 Tests Visually:**
   - Click the **Testing (Beaker) icon** on the left sidebar of VS Code.
   - Expand `tests` to see `test_step1_requirements.py` (`20` formal requirements), `test_step2_70_use_cases.py` (`70` categorized use cases), `test_step3_integration_and_perf.py`, `test_chatbot_i18n_and_stress.py`, and unit suites—click the Play button next to any test or debug with breakpoints!

---

## 3. Six Ways to Use VS Code to Further Improve This Project

1. **Interactive Step-Through Debugging (`F5`):**
   - Place a red breakpoint inside [`evaluate_candidate`](../src/services/matcher.py) or [`compute_venue_occupancy`](../src/services/occupancy.py), open `Run and Debug` (`Cmd/Ctrl+Shift+D`), and choose **`Tests: Debug Current Test File`** or **`Rally & Rep: Start FastAPI + Web App`** to inspect live variable weights frame-by-frame.
2. **Instant API Experimentation without Leaving the Editor:**
   - Open [`vscode_api_playground.http`](../vscode_api_playground.http) and click **`Send Request`** above any endpoint (`POST /matches/search`, `POST /checkins`, `GET /venues/court_01/occupancy`) to see live HTTP headers and JSON side-by-side.
3. **Visual 3-Way Branch Merging (Antigravity + Codex):**
   - When Codex pushes its branch, run `git fetch --all` in VS Code. Use VS Code's **Source Control Graph** and **3-Way Merge Editor** (`Accept Incoming / Accept Current / Accept Combination`) to combine features from both AI agents safely, then run the Testing Sidebar to confirm all `123` tests stay green.
4. **Live CSS / Responsive Device Preview:**
   - Start **`Rally & Rep: Start FastAPI + Web App (Live Reload)`** (`F5`) and open VS Code's built-in **Simple Browser** (`Simple Browser: Show` -> `http://127.0.0.1:8000`) side-by-side with `src/web/styles.css` and `src/web/app.js` for instant live reload.
5. **Automated Code Quality & Type Safety (Pylance + Ruff):**
   - Pylance highlights Pydantic type mismatches as you type, while the **Ruff** extension formats Python code and catches unused imports on every save.
6. **Database Upgrade Path (SQLite / PostgreSQL):**
   - Using VS Code's **SQLite Viewer** extension, you can evolve [`src/store.py`](../src/store.py) from `InMemoryStore` to SQLite/SQLAlchemy while keeping the exact same FastAPI dependency-injection interface (`Depends(get_store)`) so all existing tests pass unchanged.
