# Step 2: 70 Use Cases Across 7 Evaluation Categories

This catalog defines **70 concrete use cases** (**10 per category** across all 7 required quality dimensions), each verified by an automated test in [`tests/test_step2_70_use_cases.py`](../tests/test_step2_70_use_cases.py).

---

## 1. App Functionality (`UC-FUNC-01` – `UC-FUNC-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-FUNC-01` | Basketball player searches 5v5 evening pickup partners at `court_01` | Returns ranked Basketball buddies (`u_devon`, `u_marcus`, `u_kyle`) | PASS |
| `UC-FUNC-02` | Golfer searches 9-hole twilight walking partners at `golf_02` | Returns compatible Golf partners (`u_grace`, `u_liam`) | PASS |
| `UC-FUNC-03` | Pickleball player searches doubles kitchen-dinking partners at `pb_01` | Returns compatible Pickleball partners (`u_priya`, `u_samir`, `u_elena`, `u_noah`) | PASS |
| `UC-FUNC-04` | Gym lifter searches same-day Leg Day hypertrophy spotters at `gym_01` | Ranks Leg Day partner (`u_elena`) first above other workout splits | PASS |
| `UC-FUNC-05` | Opted-in athlete checks into a live venue (`POST /checkins`) | Creates active check-in with 90-min expiry and increments `active_count` | PASS |
| `UC-FUNC-06` | Athlete manually checks out early (`DELETE /checkins/{id}`) | Marks check-in inactive and decrements venue `active_count` immediately | PASS |
| `UC-FUNC-07` | Host publishes a new multi-player 3v3 Basketball squad run (`POST /sessions`) | Creates open session initialized with host on roster | PASS |
| `UC-FUNC-08` | Teammate joins and later leaves an open team roster | Updates `participant_ids` and `participant_names` accurately on join and leave | PASS |
| `UC-FUNC-09` | Athlete connects with a matched partner (`POST /connections`) | Adds both athletes to each other's recurring Buddy Network | PASS |
| `UC-FUNC-10` | Filter venues by sport (`GET /venues?sport=workout`) | Returns both dedicated workout gyms (`gym_01`) and multi-sport turf clubs (`gym_02`) | PASS |

---

## 2. Functional Accuracy (`UC-ACC-01` – `UC-ACC-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-ACC-01` | Reference Example 1 exact compatibility calculation | `score == 88`, `overlap_minutes == 90`, exact 4-item `match_reasons` | PASS |
| `UC-ACC-02` | Reference Example 2 sport mismatch hard filter (`basketball` vs `tennis`) | `excluded == True`, `score == 0`, `match_reasons == ["Sport mismatch"]` | PASS |
| `UC-ACC-03` | Reference Example 3 occupancy decay (`10` <90m, `6` >90m, `cap=20`) | `active_count == 10`, `utilization_pct == 50`, `status == "MODERATE"` | PASS |
| `UC-ACC-04` | Exact 90-minute TTL boundary (`89m59s` vs `90m00s`) | `89m59s` counted active; `90m00s` excluded as expired | PASS |
| `UC-ACC-05` | Occupancy classification cutoffs (`39%`, `40%`, `75%`, `76%`) | `39% -> QUIET`, `40% -> MODERATE`, `75% -> MODERATE`, `76% -> PEAK` | PASS |
| `UC-ACC-06` | Partial window overlap math (`17:45-19:15` vs `18:30-20:00`) | Exact `45` overlap minutes and `8` scaled time points | PASS |
| `UC-ACC-07` | Skill-tier delta scoring curve (`diff 0..4`) | Awards `35, 28, 16, 6, 0` skill points monotonically | PASS |
| `UC-ACC-08` | Coarse Haversine distance-band scoring (`Same`, `<2km`, `2-5km`, `5-15km`, `>15km`) | Awards `25, 18, 12, 6, 2` venue proximity points accurately | PASS |
| `UC-ACC-09` | Combined format + workout-plan scoring (`10 + 10 = 20`) | Awards `20` when both match, `10` when one matches, `0` when neither matches | PASS |
| `UC-ACC-10` | Deterministic tie-breaking sort order | Ties on `score` sort by `-overlap_minutes`, then `candidate_id` ascending | PASS |

---

## 3. User Experience (`UC-UX-01` – `UC-UX-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-UX-01` | Natural sport alias inputs (`"Pickle Ball"`, `"hoops"`, `"gym"`) | Accepted seamlessly without forcing exact internal slugs | PASS |
| `UC-UX-02` | Flexible payload field aliases (`skill`/`skill_level`, `window` vs `start_time`+`end_time`) | Both shorthand and verbose API payloads validate identically | PASS |
| `UC-UX-03` | Switching sport pills pre-fills user's saved preferences for that sport | Form inputs update automatically to saved skill, window, venue, format & plan | PASS |
| `UC-UX-04` | Clear consent guidance when checking in while `location_sharing_enabled=False` | Returns clear `403` message explaining how to opt in | PASS |
| `UC-UX-05` | Workspace tab navigation (`Find a Partner`, `Live Occupancy`, `Team Runs`) | Updates `aria-selected="true"` and switches visible `.workspace-panel` | PASS |
| `UC-UX-06` | Clicking 1–5 skill tier buttons updates human-readable tier caption | Caption updates from *Tier 1 — Beginner* through *Tier 5 — Competitive* | PASS |
| `UC-UX-07` | Friendly empty-state message when zero partners overlap (`23:00-23:45`) | Renders helpful empty-state guidance suggesting wider window or hosting a run | PASS |
| `UC-UX-08` | Dismissible status toast notifications on user actions | Toast displays action confirmation and hides cleanly when dismissed | PASS |
| `UC-UX-09` | Toggle between sport-filtered venues and all 8 local venues | `#btn-show-all-venues` toggles between filtered courts/gyms and full list | PASS |
| `UC-UX-10` | Immediate `"In Network"` button state after connecting with a buddy | Connect button transitions to disabled `"In Network"` state without page reload | PASS |

---

## 4. Output Quality (`UC-OUT-01` – `UC-OUT-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-OUT-01` | Strict `MatchItem` schema on `POST /matches/search` | Exact keys `{"candidate_id", "score", "overlap_minutes", "match_reasons"}` | PASS |
| `UC-OUT-02` | Humanized match reason labels (no raw underscores in training plans) | Emits `"Same training plan (leg day)"` instead of raw `"leg_day"` | PASS |
| `UC-OUT-03` | Zero GPS/PII leakage across all API responses | Recursive check confirms zero `lat`, `lng`, `email`, `phone`, or check-in history | PASS |
| `UC-OUT-04` | Coarse distance-band labels on enriched discovery cards | Uses `"Same venue"`, `"< 2 km"`, `"2-5 km"`, `"5-15 km"`, `"> 15 km"`, `"Flexible"` | PASS |
| `UC-OUT-05` | Multi-sport active breakdown dictionary on occupancy endpoint | `active_sports_breakdown` tallies active check-ins per sport accurately | PASS |
| `UC-OUT-06` | Canonical zero-padded HH:MM window normalization | `"9:05-10:30"` normalizes cleanly to `"09:05-10:30"` | PASS |
| `UC-OUT-07` | Structured HTTP 422 validation diagnostics | Invalid inputs return structured JSON `detail` describing the violated constraint | PASS |
| `UC-OUT-08` | Accurate roster names and open spot counts on `TeamSession` | `participant_names` aligns 1:1 with `participant_ids` and `max_players` | PASS |
| `UC-OUT-09` | Accurate UTC `checked_in_at` and `+90m` `expires_at` timestamps | `expires_at - checked_in_at == 5400` seconds in ISO-8601 format | PASS |
| `UC-OUT-10` | Semantic HTML5 & SEO document structure | Includes descriptive `<title>`, `<meta name="description">`, single `<h1>`, ARIA roles | PASS |

---

## 5. Reliability (`UC-REL-01` – `UC-REL-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-REL-01` | 30-thread concurrent venue check-ins & checkouts | Thread-safe lock preserves exact active check-in counts with zero exceptions | PASS |
| `UC-REL-02` | 20-thread concurrent joins on a 4-spot team session | Roster never exceeds `max_players == 4`; excess callers receive clean capacity error | PASS |
| `UC-REL-03` | Zero-capacity (`capacity == 0`) defense-in-depth | Never raises `ZeroDivisionError` even on unvalidated `Venue.model_construct` | PASS |
| `UC-REL-04` | Mixed naive and timezone-aware UTC `datetime` inputs | `ensure_utc` normalizes timestamps cleanly without `TypeError` | PASS |
| `UC-REL-05` | Idempotent duplicate session join & duplicate buddy connect | Repeated calls succeed without duplicating user IDs in roster or network | PASS |
| `UC-REL-06` | Idempotent duplicate manual checkout (`DELETE /checkins/{id}` twice) | Second `DELETE` returns `200 OK` (`active=False`) without server error | PASS |
| `UC-REL-07` | Graceful `404 Not Found` on missing venue, user, check-in, or session | All 4 missing-resource paths return clean `404` JSON responses | PASS |
| `UC-REL-08` | Future-dated clock-skew check-in protection | Check-in dated `+30m` in the future is not prematurely counted as active | PASS |
| `UC-REL-09` | Deterministic store reset (`reset_to_seed`) isolation | Resetting store restores exact seeded counts across repeated cycles | PASS |
| `UC-REL-10` | Strict rejection of unexpected extra payload fields (`extra="forbid"`) | Unknown JSON keys return `422` instead of silently mutating or crashing | PASS |

---

## 6. Responsiveness (`UC-RESP-01` – `UC-RESP-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-RESP-01` | Mobile viewport (`375×812`) zero horizontal overflow | `documentElement.scrollWidth <= window.innerWidth` on mobile screen | PASS |
| `UC-RESP-02` | Tablet viewport (`768×1024`) single-column workspace adaptation | `@media (max-width: 920px)` collapses `.matcher-grid` & `.network-layout` | PASS |
| `UC-RESP-03` | Desktop viewport (`1280×800`) two-column side-by-side workspace | Preference form and match list render side by side (`gridTemplateColumns` 2 cols) | PASS |
| `UC-RESP-04` | Small-screen (`375×812`) stacked match cards & full-width tabs | `@media (max-width: 620px)` stacks `.match-card` & `.field-row` cleanly | PASS |
| `UC-RESP-05` | Low-latency occupancy query (`GET /venues/{id}/occupancy`) | Responds in `< 25 ms` | PASS |
| `UC-RESP-06` | Low-latency community match search (`POST /matches/search`) | Responds in `< 25 ms` | PASS |
| `UC-RESP-07` | Algorithmic scalability across `500` candidate slots | `search_matches` ranks 500 candidates in `< 50 ms` | PASS |
| `UC-RESP-08` | Interactive sport-pill switch latency in browser | Updates form controls and partner results in `< 250 ms` | PASS |
| `UC-RESP-09` | Live check-in/checkout UI meter update latency | Updates occupancy badge & meter width in `< 300 ms` | PASS |
| `UC-RESP-10` | Zero external blocking CDN assets for fast initial load | Initial page load completes in `< 300 ms` with zero external requests | PASS |

---

## 7. Visualization Quality (`UC-VIS-01` – `UC-VIS-10`)

| ID | Use Case | Expected Outcome | Status |
| :--- | :--- | :--- | :---: |
| `UC-VIS-01` | Distinct semantic color tokens for `QUIET`, `MODERATE`, and `PEAK` | Green, amber, and terracotta tokens resolve to distinct foreground/background colors | PASS |
| `UC-VIS-02` | Accurate occupancy progress bar fill width (`0%–100%`) | `.meter-fill` inline width matches clamped `utilization_pct%` | PASS |
| `UC-VIS-03` | WCAG AA contrast compliance (`>= 4.5:1`) on primary text & CTA buttons | Luminance contrast exceeds `11:1` on body copy and `8:1` on primary buttons | PASS |
| `UC-VIS-04` | Tabular numeric alignment (`tabular-nums`) on scores & occupancy metrics | `font-variant-numeric: tabular-nums` prevents digit width shifting | PASS |
| `UC-VIS-05` | Prominent `64×64px` compatibility score dial on partner cards | `.score-dial` renders dedicated numeric badge separated from metadata | PASS |
| `UC-VIS-06` | Proper heading hierarchy (`<h1>` -> `<h2>` -> `<h3>`) | Single `<h1>` on page with logical `<h2>` workspace titles and `<h3>` card titles | PASS |
| `UC-VIS-07` | Zero cliché visual anti-patterns | Zero purple-on-dark colors, zero gradient text fills, zero 3-deep nested cards | PASS |
| `UC-VIS-08` | Visual distinction between coarse distance badge and match reason pills | `.distance-badge` uses warm clay tokens distinct from neutral `.reason-tag` pills | PASS |
| `UC-VIS-09` | Visual `.is-full` state on filled team session rosters | `.spots-pill.is-full` applies muted styling when `0` open spots remain | PASS |
| `UC-VIS-10` | Zero console errors, uncaught exceptions, or broken assets during UI tour | Full browser walkthrough records `0` console/page/network errors | PASS |
