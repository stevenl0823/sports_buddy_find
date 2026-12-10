# Rally & Rep — Comprehensive Test Scenarios, Evaluation Results & Improvements Report

All tables and text blocks below are formatted without external file links so you can copy and paste them directly into Microsoft Word, Google Docs, Excel, or PowerPoint.

---

## 1. Overall Automated Testing Summary (`122 / 122` Passed)

- **Test Runners Verified:** `pytest 9.2.0` (`122 passed in 25.63s`), `python3 -m unittest discover -s tests -v`, Headless Chromium (`Playwright`), and GitHub Actions CI (`ubuntu-latest`, Python 3.12 + Node.js 22).
- **Synthetic Data Guarantee:** 100% synthetic profiles, fictional venues, RFC 2606 `@example.com` / `555-01XX` canary PII tokens, and `500–2,000` programmatic load-test records (zero real personal data).

| Test Suite File | Scope & Verification Target | Tests Run | Passed | Failed | Pass Rate |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `tests/test_models_and_guardrails.py` | Consent defaults (`False`), sport aliases, validation bounds (`1-5`, `start<end`, `capacity>0`), PII redaction | 6 | 6 | 0 | 100% |
| `tests/test_occupancy.py` | Reference Example 3, 90-min TTL second cutoff (`89m59s` vs `90m00s`), manual checkout, `capacity==0` safety | 4 | 4 | 0 | 100% |
| `tests/test_matcher.py` | Reference Examples 1 & 2 (`score=88`, `Sport mismatch`), workout muscle splits, Haversine distance bands | 5 | 5 | 0 | 100% |
| `tests/test_api.py` | Core REST endpoints, opt-in `403` enforcement, team roster `409` cap, recursive zero-PII/GPS audit | 5 | 5 | 0 | 100% |
| `tests/test_step1_requirements.py` | 1-to-1 formal verification of `REQ-01` through `REQ-20` | 20 | 20 | 0 | 100% |
| `tests/test_step2_70_use_cases.py` | `70` use cases (`10` each across Functionality, Accuracy, UX, Output, Reliability, Responsiveness, Visualization) | 70 | 70 | 0 | 100% |
| `tests/test_step3_integration_and_perf.py` | Live TCP HTTP multi-step user journeys, Playwright session hosting, 1,000-candidate & 2,000-checkin SLAs | 7 | 7 | 0 | 100% |
| `tests/test_chatbot_i18n_and_stress.py` | RAG live-traffic chatbot, English/Chinese/Spanish UI & auto-detection, 32-worker burst contention stress | 5 | 5 | 0 | 100% |
| **TOTAL** | **Full Repository End-to-End Verification** | **122** | **122** | **0** | **100%** |

---

## 2. Detailed Evaluation of 10 Core Test Scenarios (`TS-01` – `TS-10`)

| ID | Test Scenario | Category | Inputs / Test Setup | Expected Output | Actual Verified Output | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **TS-01** | Strong Basketball 5v5 Partner Match (Ref Ex. 1) | Functional Accuracy | Requester (`basketball`, Skill `3`, `5v5`, `18:00-20:00`, `court_01`) vs. Candidate (`basketball`, Skill `4`, `5v5`, `18:30-20:30`, `court_01`) | `score: 88`, `overlap_minutes: 90`, 4 exact match reasons | `score: 88` (`25+15+28+20`), `overlap_minutes: 90`, `["Same venue", "90-min time overlap", "Skill within 1 tier", "Matching 5v5 format"]` | **PASS** |
| **TS-02** | Hard Filter Exclusion (Sport Mismatch & Zero Overlap) | Functional Accuracy | Basketball (`18:00-19:00`) vs. Tennis (`18:00-19:00`); Pickleball (`09:00-10:30`) vs. (`10:30-12:00`) | `excluded: True`, `score: 0`, omitted from `POST /matches/search` | Evaluator returned `score: 0` (`"Sport mismatch"`, `"No time overlap"`); `/matches/search` returned `[]` | **PASS** |
| **TS-03** | Same-Day Workout Muscle-Group Split Matching | App Functionality | Workout requester (`hypertrophy_split`, `training_plan: "leg_day"`, `17:30-19:00`, `gym_01`) vs. Leg Day & Chest candidates | Leg Day partner ranked #1 with humanized plan reason | `u_elena` ranked #1 (`score: 100` vs `90`) with reason `"Same training plan (leg day)"` | **PASS** |
| **TS-04** | 90-Minute Occupancy Decay & Boundary Cutoff (Ref Ex. 3) | Reliability & Accuracy | Venue `capacity: 20` with `10` check-ins `<90m` and `6` check-ins `>90m`; plus `89m59s` vs `90m00s` boundary | `active_count: 10`, `utilization_pct: 50`, `status: "MODERATE"`; `90m00s` expired | `active_count: 10`, `utilization_pct: 50`, `status: "MODERATE"`; `89m59s` active, `90m00s` expired | **PASS** |
| **TS-05** | Opt-In Location Consent & Manual Checkout Lifecycle | Privacy & UX | Default profile (`location_sharing_enabled: False`) calls `POST /checkins` -> enables consent -> checks in -> `DELETE /checkins/{id}` | `403 Forbidden` before consent; `201 Created` (`+1` count) after opt-in; `200 OK` (`-1` count) on checkout | `403` blocked with opt-in prompt -> `201` incremented live count -> `200` decremented count immediately | **PASS** |
| **TS-06** | Recursive Zero-PII & Zero-GPS Leakage Audit | Security & Privacy | Seeded profiles/venues containing internal `*.private@example.com`, `+1-555-*`, `lat`, `lng` queried across all API routes | `0` forbidden keys (`lat`, `lng`, `email`, `phone`) or canary values in any JSON payload | Recursive tree scan across `/venues`, `/users`, `/checkins`, `/matches/*`, `/sessions`, `/chat` found `0` leaks | **PASS** |
| **TS-07** | Concurrent Team Roster Capacity Contention | Concurrency & Reliability | `20` parallel threads simultaneously call `POST /sessions/ses_golf_01/join` on a `4`-spot foursome with `2` open spots | Exactly `2` joins succeed (`4/4` filled); `18` receive `409 Conflict`; zero overflow | Final roster = `4/4` players; `2` succeeded, `18` cleanly rejected (`SessionCapacityError`), `0` 5xx errors | **PASS** |
| **TS-08** | RAG-Grounded Live Venue Traffic Chatbot Query | RAG & Output Quality | Ask `POST /chat` `"How busy is IronWorks gym right now?"` before and after a live workout check-in | Assistant retrieves real-time count (`20/24` -> `21/24`) and returns `"Open Live Occupancy"` deep-link chip | Reply dynamically updated from `20/24` to `21/24` active (`PEAK`), `0` GPS fields, clickable navigation action returned | **PASS** |
| **TS-09** | Trilingual UI & Auto-Detected Chatbot (`EN / 中文 / ES`) | Accessibility & UX | Toggle `EN` -> `中文` -> `ES` in Chromium and send Chinese & Spanish traffic/partner questions to `POST /chat` | DOM labels, tabs, reasons, and chatbot replies localize accurately in all 3 languages | Verified `<html lang="zh">` (`寻找搭档`, `篮球`) and `<html lang="es">` (`Buscar Compañero`, `Ocupación en Vivo`) + native replies | **PASS** |
| **TS-10** | 40-User Mixed Read/Write/Chat Burst Stress Wave | Performance & Scalability | `40` concurrent workers executing `600` mixed requests (`/occupancy`, `/matches/search`, `/checkins`, EN/ZH/ES `/chat`) | `0` failed requests, median latency `< 150 ms`, throughput `> 200 req/s` | `0` failed requests (`100%` success), Min `23.54 ms`, Median `139.86 ms`, Max `192.12 ms`, `276.7 req/s` | **PASS** |

---

## 3. Summary Across the 7 Quality Use-Case Categories (`70 / 70` Passed)

| Category | Use Cases Tested | Key Verified Metrics & Findings | Score |
| :--- | :---: | :--- | :---: |
| **1. App Functionality** | `UC-FUNC-01..10` | All 4 sports (`basketball`, `golf`, `pickleball`, `workout`), check-in/out, squad creation/join/leave, bidirectional buddy network | **10 / 10** |
| **2. Functional Accuracy** | `UC-ACC-01..10` | Exact Reference Examples 1–3, `45`-min partial overlap math, monotonic skill curve (`35, 28, 16, 6, 0`), Haversine bands, lexical tie-breaking | **10 / 10** |
| **3. User Experience** | `UC-UX-01..10` | Alias tolerance (`"Pickle Ball"`, `"hoops"`, `"gym"`), auto-prefilled sport preferences, ARIA tab switching, empty-state guidance, toast feedback | **10 / 10** |
| **4. Output Quality** | `UC-OUT-01..10` | Exact `MatchItem` JSON contract, humanized plan strings, zero PII/GPS, active-sport breakdown dict, canonical `HH:MM` padding, `+90m` ISO timestamps | **10 / 10** |
| **5. Reliability** | `UC-REL-01..10` | 30-thread concurrent check-ins, 20-thread roster cap lock, `capacity==0` guard, mixed naive/aware UTC handling, idempotent duplicate calls, `extra="forbid"` | **10 / 10** |
| **6. Responsiveness** | `UC-RESP-01..10` | Mobile `375x812` zero horizontal overflow, Tablet `768x1024` 1-col collapse, Desktop `1280x800` 2-col layout, `<25 ms` warm API, 500-candidate `<50 ms` | **10 / 10** |
| **7. Visualization Quality** | `UC-VIS-01..10` | Distinct `QUIET`/`MODERATE`/`PEAK` tokens, accurate meter bar widths, WCAG AA contrast (`>11:1` body, `>7:1` buttons), `tabular-nums`, `0` console errors | **10 / 10** |

---

## 4. Performance & Concurrency Stress Benchmark Results

### 4.1 Live HTTP Server Latency & Concurrency Stress Metrics
| Workload | Total Requests | Concurrent Workers | Minimum Latency (ms) | Average Latency (ms) | Median Latency (ms) | Maximum Latency (ms) | Failed Requests | Throughput |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `GET /venues/court_01/occupancy` | 300 | 10 | 26.78 | 49.85 | 49.42 | 98.19 | **0** | 196.9 req/s |
| `POST /matches/search` | 250 | 10 | 24.80 | 66.68 | 65.80 | 122.31 | **0** | 148.2 req/s |
| `POST /chat` (RAG Trilingual Chatbot) | 250 | 10 | 22.03 | 40.34 | 39.99 | 58.66 | **0** | 244.2 req/s |
| **Mixed Burst Stress Wave** *(All 4 operations)* | **600** | **40** | **23.54** | **139.75** | **139.86** | **192.12** | **0** | **276.7 req/s** |

### 4.2 Pure Domain Algorithm Scalability Benchmarks
| Core Domain Engine | Dataset Scale | Median Execution Time | p95 Execution Time | Effective Throughput |
| :--- | :--- | ---: | ---: | ---: |
| `matcher.search_matches` | `1,000` candidate profiles | 32.31 ms | 33.29 ms | **30,953 candidates / sec** |
| `occupancy.compute_venue_occupancy` | `2,000` check-in records | 6.47 ms | 6.57 ms | **309,086 records / sec** |

---

## 5. Iterative Defects Caught & Engineering Improvements Log

| ID | Discovery Stage | Defect / Issue Caught | Engineering Improvement Applied | Verified Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **IMP-01** | Few-Shot & Self-Critique Audit | Restricting `sport` to a rigid 4-value schema enum would reject `"tennis"` in Reference Example 2 with HTTP `422` instead of exercising the `"Sport mismatch"` hard filter. | Normalized primary sport aliases (`"Pickle Ball"` -> `"pickleball"`) while allowing valid lowercase sport slugs into `evaluate_candidate` hard filtering. | Reference Example 2 cleanly returns `score: 0, match_reasons: ["Sport mismatch"]`. |
| **IMP-02** | Pre-Completion Safety Audit | Unvalidated `Venue.model_construct(capacity=0)` objects bypassing Pydantic could trigger `ZeroDivisionError` in utilization calculation. | Added defense-in-depth `if venue.capacity <= 0` guard in `compute_venue_occupancy` alongside Pydantic `gt=0` schema validation. | Zero-capacity objects safely return `0% QUIET` (empty) or `100% PEAK` (occupied) with zero crashes. |
| **IMP-03** | Self-Critique Audit | Same-venue comparison was case-insensitive (`"COURT_01" == "court_01"`), but Haversine coordinate lookup indexed `venues_by_id` case-sensitively. | Normalized dictionary lookup keys to lowercase inside `_score_venue_and_distance`. | Case-variant venue IDs (`"V_A"` vs `"v_near"`) accurately resolve `< 2 km` distance bands. |
| **IMP-04** | Cross-Layer UI/API Audit | Viewing *"All 8 Venues"* while a different sport pill was active could submit a `"golf"` check-in to a basketball-only court. | Added `venue.supported_sports` validation (`HTTP 422`) in `store.create_checkin` and smart venue-compatible sport selection in `app.js`. | Cross-sport check-ins are prevented in UI and rejected cleanly at the API boundary. |
| **IMP-05** | Terminal Test Run (`FileResponse`) | In-process ASGI test client emitted `http.disconnect` before Starlette `FileResponse` finished streaming `index.html`, returning an empty body. | Added `asyncio.Event` completion synchronization + persistent worker thread pool in `ASGITestClient` (also enabling coexistence with `sync_playwright`). | Static HTML/CSS/JS routes and Playwright browser tests execute together in `< 20s` with zero event-loop conflicts. |
| **IMP-06** | Sandbox Offline Audit | External Google Fonts `<link>` tag in `index.html` risked render-blocking DNS timeouts in offline or firewalled environments. | Removed external CDN font blocking in favor of local stylesheet + modern geometric system font stack. | Initial page load completes in `< 150 ms` with zero external network failures. |
| **IMP-07** | `pytest` Chatbot Evaluation | Including `"public pickle"` inside `pb_02` proper-name keywords caused general *"public pickleball courts"* traffic questions to return only 1 court instead of comparing all pickleball venues. | Restricted `_VENUE_KEYWORDS` strictly to facility proper names (`"civic commons"`, `"harborview"`). | General sport traffic queries compare all matching courts and recommend the quietest off-peak venue. |
| **IMP-08** | GitHub Actions CI & Pages Deploy | Headless-free CI fallback checked `app.js` after English copy moved to `i18n.js`; initial Pages run fired 3s before Pages API activation. | Updated static fallback assertions to inspect `i18n.js` and enabled GitHub Pages workflow mode (`build_type=workflow`). | Both `Rally & Rep CI` and `Deploy Live Web App to GitHub Pages` pass `100%` green on `main`. |
