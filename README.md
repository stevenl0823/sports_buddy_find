# Rally & Rep (`sports_buddy_find`)

A privacy-first **Sports Buddy, Team Run & Live Venue Occupancy** full-stack web application built for **Basketball**, **Golf**, **Pickleball**, and **Gym Workouts**.

## Key Capabilities

1. **Live 90-Minute Venue Occupancy (`QUIET` / `MODERATE` / `PEAK`):**
   - Aggregates opt-in athlete check-ins across basketball courts, golf courses, pickleball courts, and strength gyms.
   - Automatically expires check-ins after **90 minutes** (`CHECKIN_TTL_MINUTES = 90`) and supports instant manual checkout.
   - Classifies crowding into `QUIET` (`< 40%`), `MODERATE` (`40–75%`), and `PEAK` (`> 75%`).
2. **Deterministic Multi-Factor Partner Matching (`0–100` Compatibility Score):**
   - **Hard Filters:** Excludes self-matches, mismatched sports, and zero-overlap time windows.
   - **Weighted Soft Factors:** Scores skill-tier proximity (`1–5`), overlapping minutes, venue / coarse distance band (`Same venue`, `< 2 km`, `2–5 km`), game format (`5v5`, `18-hole`, `doubles`), and same-day workout muscle splits (`leg_day`, `chest_triceps`, `back_biceps`, etc.).
3. **Team Runs, Tee-Time Groups & Buddy Network:**
   - Host or join multi-player pickup basketball runs, golf foursomes, doubles pickleball rotations, and gym spotter pairs, and build a persistent Buddy Network.
4. **Privacy & Consent Guardrails:**
   - `location_sharing_enabled` defaults strictly to `False` (check-ins are blocked with `403 Forbidden` until opted in).
   - Raw GPS coordinates (`lat`/`lng`), `email`, `phone`, and historical check-in logs are **never** exposed in any API response.

## Repository Structure

```text
├── AGENTS.md                                    # Multi-agent workflow contract (Antigravity + Codex)
├── docs/
│   └── PROJECT_REQUIREMENTS_AND_PROMPTING.md    # Step 1 (Problem), Step 2 (Requirements), Step 3 (8 Prompting Strategies)
├── src/
│   ├── main.py                                  # FastAPI entrypoint + static Web UI mount
│   ├── store.py                                 # Seeded thread-safe repository (8 venues, 11 athletes, 4 open team runs)
│   ├── models/schemas.py                        # Typed Pydantic v2 models & validation guardrails
│   ├── services/occupancy.py                    # 90-min TTL occupancy engine & status classifier
│   ├── services/matcher.py                      # Deterministic 0-100 compatibility matcher
│   ├── api/routes.py                            # REST API endpoints
│   └── web/                                     # Vanilla HTML5, CSS3 & ES2022 interactive SPA
└── tests/                                       # 20 unit, boundary, API & recursive PII-audit tests
```

## Quickstart

### 1. Run Automated Test Suite
```bash
python3 -m unittest discover -s tests -v
```

### 2. Start Full-Stack Web App & API Server
```bash
python3 -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```
- **Interactive Web App:** `http://localhost:8000/`
- **OpenAPI / Swagger Docs:** `http://localhost:8000/docs`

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
