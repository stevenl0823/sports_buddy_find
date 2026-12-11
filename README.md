# Rally & Rep (`sports_buddy_find`)

A privacy-first **Sports Buddy, Team Run & Live Venue Occupancy** full-stack web application built for **Basketball**, **Golf**, **Pickleball**, and **Gym Workouts**.

## Key Capabilities

1. **Live 90-Minute Venue Occupancy (`QUIET` / `MODERATE` / `PEAK`):**
   - Aggregates opt-in athlete check-ins across basketball courts, golf courses, pickleball courts, and strength gyms.
   - Automatically expires check-ins after **90 minutes** (`CHECKIN_TTL_MINUTES = 90`) and supports instant manual checkout.
   - Classifies crowding into `QUIET` (`< 40%`), `MODERATE` (`40–75%`), and `PEAK` (`> 75%`).
2. **Deterministic Multi-Factor Partner Matching (`0–100` Compatibility Score):**
   - **Hard Filters:** Excludes self-matches, mismatched sports or weekdays, and zero-overlap time windows.
   - **Weighted Soft Factors:** Scores skill-tier proximity (`1–5`), overlapping minutes, venue / coarse distance band (`Same venue`, `< 2 km`, `2–5 km`), game format (`5v5`, `18-hole`, `doubles`), and same-day workout muscle splits (`leg_day`, `chest_triceps`, `back_biceps`, etc.).
3. **Team Runs, Tee-Time Groups & Buddy Network:**
   - Host or join multi-player pickup basketball runs, golf foursomes, doubles pickleball rotations, and gym spotter pairs, and build a persistent Buddy Network.
4. **Privacy & Consent Guardrails:**
   - `location_sharing_enabled` defaults strictly to `False` (check-ins are blocked with `403 Forbidden` until opted in).
   - Raw GPS coordinates (`lat`/`lng`), `email`, `phone`, and historical check-in logs are **never** exposed in any API response.
5. **Local Persistence & Meetup Safety:**
   - The app stores user profile updates, buddy connections, and team-session changes in the local `sports_buddy.db` SQLite database.
   - Partner cards remind first-time buddies to meet at the facility's public check-in desk.
6. **Memphis Venues & Facility Hours:**
   - Includes University of Memphis recreation facilities, public golf courses and GolfNow search results, Planet Fitness clubs, Life Time Collierville, Crunch White Station, and nearby ATC Fitness gyms.
   - Partner availability, saved preferences, and hosted sessions must fit the selected venue's hours for that weekday. Seasonal or typical schedules are marked as estimates in the app.

## Repository Structure

```text
├── .github/workflows/ci.yml                     # Automated GitHub Actions CI pipeline
├── .vscode/                                     # Pre-configured VS Code Testing, Debug (F5) & Tasks setup
├── AGENTS.md                                    # Multi-agent workflow contract (Antigravity + Codex)
├── vscode_api_playground.http                   # Interactive VS Code REST Client request collection
├── docs/
│   ├── PROJECT_REQUIREMENTS_AND_PROMPTING.md    # Problem statement & 8 progressive prompting strategies
│   ├── REQUIREMENTS_TRACEABILITY.md             # Formal 20-requirement traceability matrix (REQ-01..20)
│   ├── USE_CASES_70_CATALOG.md                  # 70 verified use cases across 7 evaluation categories
│   ├── RESPONSIBLE_AI_AND_BUSINESS_VALUE.md     # Step 6 (Responsible AI & Synthetic Data) & Step 7 (Business Value)
│   └── VSCODE_SETUP_AND_WORKFLOW.md             # Local VS Code test environment & improvement guide
├── scripts/
│   ├── run_ci.sh                                # Full local & CI verification pipeline
│   ├── run_benchmarks.py                        # HTTP latency (p50/p95/p99) & throughput benchmark report
│   ├── setup_vscode_env.sh                      # macOS / Linux VS Code .venv setup
│   └── setup_vscode_env.ps1                     # Windows PowerShell VS Code .venv setup
├── src/
│   ├── main.py                                  # FastAPI entrypoint + static Web UI mount
│   ├── store.py                                 # Seeded thread-safe repository (36 Memphis-area venues, 11 athletes, 4 open team runs)
│   ├── models/schemas.py                        # Typed Pydantic v2 models & validation guardrails
│   ├── services/occupancy.py                    # 90-min TTL occupancy engine & status classifier
│   ├── services/matcher.py                      # Deterministic 0-100 compatibility matcher
│   ├── api/routes.py                            # REST API endpoints
│   └── web/                                     # Vanilla HTML5, CSS3 & ES2022 interactive SPA
└── tests/                                       # 129 automated tests (Unit, 20 Reqs, 70 Use Cases, Integration & Perf)
```

## Quickstart

### 1. Run All 129 Automated Tests & Local CI
```bash
# Run full test suite
python3 -m unittest discover -s tests -v

# Or run the full 4-stage CI & Performance Benchmark pipeline
bash scripts/run_ci.sh
```

### 2. Local VS Code Setup
See [`docs/VSCODE_SETUP_AND_WORKFLOW.md`](docs/VSCODE_SETUP_AND_WORKFLOW.md) for cloning this branch locally and using the pre-configured `.vscode/` Testing Explorer, `F5` Debugger, and API Playground.

### 3. Start Full-Stack Web App & API Server
```bash
python3 -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```
- **Interactive Web App:** `http://localhost:8000/`
- **OpenAPI / Swagger Docs:** `http://localhost:8000/docs`
- SQLite data is stored locally in `sports_buddy.db` (ignored by Git).

### Google Sign-In Setup

The web app uses Firebase Authentication to send users through Google's hosted OAuth sign-in; it does not collect Google passwords. To enable the button:

1. Create a Firebase project, add a Web app, and enable **Google** under Authentication sign-in providers.
2. Add the deployed site domain (for example, `stevenl0823.github.io`) and `localhost` to Firebase Authentication's authorized domains.
3. Copy the Firebase Web app's public configuration values into `src/web/auth-config.js`, then deploy the updated static site.

Firebase Web config is public client configuration; do not put service-account keys or OAuth client secrets in this file. The current GitHub Pages app is a shared demo: Google sign-in confirms identity only, and the sports API/data are not protected by that sign-in or personalized to the Google account.

## Core REST API Endpoints

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/venues/{id}/occupancy` | Live active check-ins, utilization %, and `QUIET`/`MODERATE`/`PEAK` status |
| `POST` | `/checkins` | Opt-in venue check-in (enforces `location_sharing_enabled` consent & 90-min TTL) |
| `DELETE` | `/checkins/{id}` | Manual checkout immediately decrementing active occupancy |
| `POST` | `/matches/search` | Deterministic partner search returning `[{candidate_id, score, overlap_minutes, match_reasons}]` |
| `POST` | `/matches/discover` | Enriched public partner cards with coarse distance bands for the Web UI |
| `GET/POST` | `/sessions` | Browse or host multi-player team runs, golf foursomes, doubles groups & gym pairs |
| `PATCH` | `/users/{id}/preferences` | Update sport preferences, workout plans, and location-sharing consent |

## Parallel Multi-Agent Workflow (Antigravity + Codex)
See [`AGENTS.md`](AGENTS.md) for branch conventions, directory ownership, and schema invariants when merging parallel branches from Antigravity and Codex.
