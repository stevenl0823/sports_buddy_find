# Multi-Agent Collaboration Guide (`AGENTS.md`)

This repository is developed collaboratively by multiple AI coding agents (**Antigravity** and **Codex**) alongside human maintainers. Follow these conventions to keep branches merge-clean and contracts compatible.

## 1. Branch & Merge Strategy
- Do **not** push unreviewed breaking rewrites directly to `main`.
- Work on isolated feature branches (e.g. `feat/antigravity-sports-buddy-mvp`, `codex/...`) and merge via Pull Request.
- Keep commits modular by layer (`models`, `services`, `api`, `web`, `tests`, `docs`) so git merges cleanly if both agents touch adjacent layers.

## 2. Canonical Directory Structure
- `src/models/` — Typed Pydantic v2 schemas (`UserProfile`, `SportPreference`, `Venue`, `VenueCheckIn`, `MatchRequest`, `TeamSession`).
- `src/services/occupancy.py` — 90-minute TTL venue check-in decay and occupancy status classification (`QUIET` < 40%, `MODERATE` 40–75%, `PEAK` > 75%).
- `src/services/matcher.py` — Deterministic 0–100 partner compatibility algorithm with strict separation of hard filters vs. weighted soft factors.
- `src/api/routes.py` — FastAPI REST routes implementing core contract + team/network & web UI endpoints.
- `src/web/` — Static Vanilla HTML/CSS/JS frontend served at `/`.
- `tests/` — Automated unit and API integration tests (compatible with both `python3 -m unittest discover -s tests -v` and `pytest`).
- `docs/` — Project problem statement, functional specifications, and iterative prompt engineering documentation.

## 3. Core API & Privacy Invariants
1. **Required REST Endpoints**:
   - `GET /venues/{id}/occupancy`
   - `POST /checkins`
   - `DELETE /checkins/{id}`
   - `POST /matches/search` — Every item in the returned list (or `matches` payload) MUST include `{ "candidate_id": str, "score": int, "overlap_minutes": int, "match_reasons": list[str] }`.
2. **Privacy & Consent Guardrails**:
   - NEVER return raw `lat`, `lng`, `email`, `phone`, or historical check-in logs in API responses.
   - `UserProfile.location_sharing_enabled` MUST default to `False`.
   - Enforce `capacity > 0`, `1 <= skill_level <= 5`, and `start < end` time windows.

## 4. Running & Testing
```bash
# Run full automated test suite (zero external test-runner dependency required)
python3 -m unittest discover -s tests -v

# Start local FastAPI + Web App server
python3 -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```
