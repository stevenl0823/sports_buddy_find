# Project Requirements & Prompt Engineering Documentation

## Step 1: Identify the Problem

### 1.1 Problem & Opportunity
Recreational athletes and regular gym-goers face high friction whenever they try to play sports or train consistently:
1. **Skill Mismatches:** Showing up at an open basketball run, pickleball court, or golf tee sheet leaves matchmaking entirely to chance—beginners can feel overwhelmed in high-intensity games while competitive players struggle to find balanced rallies or scrimmages.
2. **Unfilled Team & Group Rosters:** Team and group formats—such as **5v5 / 3v3 basketball**, **4-player golf tee times**, **doubles pickleball**, or **2-person barbell spotter workouts**—require coordinated headcounts and a trusted network rather than hoping enough players show up at random.
3. **Workout Plan Misalignment:** Two gym-goers might arrive at the same gym at 5:30 PM, yet never realize they are both running the exact same split (e.g., *Leg Day* or *Chest & Triceps*) and could share a power rack and spot each other.
4. **Unpredictable Peak Crowding:** Without live visibility into court, course, or weight-room crowding, athletes waste commutes arriving at over-capacity facilities or empty courts with nobody to play with.

### 1.2 Intended Users
- **Basketball Players:** Looking for 5v5 full-court runs, 3v3 half-court games, or shooting-drill partners matched by skill tier.
- **Golfers:** Seeking compatible twosomes/foursomes for 18-hole rounds, twilight 9-hole walks, or short-game range practice at a similar pace of play.
- **Pickleball Players:** Organizing doubles/singles games or kitchen/dinking drill sessions within 1 skill tier.
- **Gym & Workout Participants:** Finding accountable training partners or spotters training the **same muscle group or conditioning plan on the same day** while targeting off-peak gym windows.

### 1.3 Why It Matters
Relying on serendipity discourages participation, fragments local fitness communities, and causes uneven facility utilization. Replacing random walk-up luck with opt-in live venue occupancy and multi-factor partner matching turns isolated workouts into a reliable local sports network.

### 1.4 How Generative AI Helps
Generative AI accelerates both **product engineering** and **domain calibration**:
- **Applied Algorithm Synthesis:** Translating qualitative player preferences (skill proximity, overlap minutes, coarse distance bands, format, and muscle-split alignment) into a calibrated, deterministic `0–100` scoring engine verified against few-shot ground-truth examples.
- **Privacy-by-Design Architecture:** Systematically enforcing strict PII/GPS redaction schemas and opt-in consent state machines across every data model and REST endpoint.
- **Adversarial Self-Critique & Testing:** Automatically identifying subtle boundary bugs (such as zero-capacity division hazards, exact 90-minute TTL cutoffs, inverted time windows, and cross-sport venue check-ins) and generating automated unit/API tests to lock in behavior.

### 1.5 Expected Outcomes
- A working full-stack **Sports Buddy & Live Occupancy MVP (`Rally & Rep`)** launching with **Basketball, Golf, Pickleball, and Workout**.
- Live 90-minute decaying venue occupancy (`QUIET`, `MODERATE`, `PEAK`) with strict opt-in consent and manual checkout.
- Ranked partner recommendations (`0–100` compatibility score with human-readable match reasons), open team-run rosters, and a persistent Buddy Network.

---

## Step 2: Define the Requirements

### 2.1 Key Features
1. **Sport Preference Onboarding (4 Launch Areas):**
   - Users configure preferences across **Basketball**, **Golf**, **Pickleball**, and **Workout**, specifying skill tier (`1–5`), availability window (`HH:MM-HH:MM`), preferred venue, game format (`5v5`, `18-hole`, `doubles`, `hypertrophy_split`, etc.), and same-day training focus (`leg_day`, `chest_triceps`, `kitchen_dinking_drills`, `twilight_nine`, etc.).
2. **Live Venue Occupancy & Opt-In Check-Ins:**
   - Aggregates active check-ins within a **90-minute sliding expiration window** (`CHECKIN_TTL_MINUTES = 90`) plus instant manual checkout.
   - Classifies venue crowding relative to capacity:
     - `QUIET`: `< 40%` utilization
     - `MODERATE`: `40% – 75%` utilization
     - `PEAK`: `> 75%` utilization
3. **Multi-Factor Partner Matching Engine:**
   - **Hard Filters:** Excludes self-matches, mismatched sports (`score: 0, "Sport mismatch"`), and non-overlapping time windows (`overlap_minutes <= 0`).
   - **Weighted Soft Factors (`0–100` total):**
     - Skill-tier proximity (`0–35` pts)
     - Venue match or coarse proximity band (`0–25` pts — never exposing raw GPS)
     - Time overlap duration (`0–20` pts, scaled up to a 120-minute full session)
     - Game format & same-day workout/training plan match (`0–20` pts)
4. **Team Runs, Tee-Time Groups & Buddy Network:**
   - Multi-player session rosters (`2–30` spots) so team sports players can recruit missing teammates and connect matched partners into their recurring Buddy Network.

### 2.2 User Interactions, Inputs & Outputs

| Workflow | User Inputs | System Outputs |
| :--- | :--- | :--- |
| **Set Preferences & Match** | Sport (`basketball`, `golf`, `pickleball`, `workout`), Skill Tier (`1–5`), Time Window (`start < end`), Venue ID, Format, Muscle/Training Plan | Ranked list of compatible partners with `candidate_id`, `score` (`0–100`), `overlap_minutes`, `match_reasons[]`, and coarse distance band |
| **Check Live Venue Occupancy** | Select sport filter or specific venue (`court_01`, `golf_01`, `pb_01`, `gym_01`, etc.) | Aggregate `active_count`, `capacity`, `utilization_pct`, `status` (`QUIET`/`MODERATE`/`PEAK`), and active sport breakdown |
| **Opt-In Venue Check-In / Out** | Toggle `location_sharing_enabled` (`false` by default -> `true`), click *Check In* or *Check Out* | Privacy-safe `CheckInResponse` with `expires_at` (+90 min) and live occupancy meter refresh; `403 Forbidden` if consent is disabled |
| **Join / Host Team Squad & Network** | Join open 5v5 run / golf foursome / doubles group / gym pair, or click *+ Connect Buddy* | Updated squad roster with open spot count (`409 Conflict` when full) and updated Buddy Network list |

---

## Step 3: Develop and Apply Prompting Strategies

Below we document the progression from an unguided **Zero-Shot Baseline** through **seven progressive prompt engineering iterations** incorporating **eight distinct techniques**:
1. Zero-Shot Baseline
2. Role-Based & Contextual Prompting
3. Task Decomposition & Prompt Chaining
4. Few-Shot Prompting
5. Structured Outputs
6. Guardrails & Privacy/Validation Constraints
7. Tool-Augmented & Agentic Prompting
8. Self-Critique & Meta-Prompting

---

### Iteration 0 — Zero-Shot Baseline Prompt
- **Technique:** Zero-Shot Prompting (minimal instructions, no examples, no constraints).
- **Prompt:**
  > *"Build a fitness-finding app where users can see how busy a gym or sports court is and find buddies to play basketball, golf, pickleball, or work out together."*
- **Why We Tested It & Limitations Observed:**
  - Establishes a baseline to expose ambiguity. Without structural guidance, a zero-shot prompt produces ad-hoc scoring rules, forgets check-in expiration (causing stale check-ins to leave gyms permanently at 100% capacity), leaks raw `lat`/`lng` user coordinates in JSON responses, and lacks deterministic test cases.

---

### Iteration 1 — Role-Based & Contextual Prompting
- **Techniques Added:** Role-Based Prompting + Rich Product Context.
- **Prompt Enhancement:**
  > *"Act as a Principal Full-Stack Software Engineer and Applied Algorithm Designer specializing in location-based social fitness applications.*
  > *Target Users: Recreational and competitive participants across Basketball, Golf, Pickleball, and Gym Workouts using local courts, courses, and gyms. Core Problem: Finding compatible teammates or workout spotters is random, leading to skill mismatches, unfilled team rosters, and peak-hour crowding. Product Goal: Build an MVP that (a) aggregates opt-in check-ins for live venue occupancy and (b) pairs compatible partners via a multi-factor matching algorithm."*
- **Contribution to Solution:**
  - Framing the persona as both a *Principal Full-Stack Engineer* and *Applied Algorithm Designer* shifts design choices from toy CRUD code toward clean service layering, domain-accurate sport formats (`5v5`, `18-hole`, `doubles`, muscle-group workout splits), and clear UX hierarchy.

---

### Iteration 2 — Task Decomposition & Prompt Chaining
- **Techniques Added:** Task Decomposition + Sequential Prompt Chaining.
- **Prompt Enhancement:**
  > *"Execute the following Engineering Sub-Tasks sequentially so each module consumes the verified interfaces of the preceding step:*
  > *1. Data Modeling (`UserProfile`, `SportPreference`, `Venue`, `VenueCheckIn`, `MatchRequest`)*
  > *2. Live Occupancy Service (90-minute sliding expiration; `QUIET` < 40%, `MODERATE` 40–75%, `PEAK` > 75%)*
  > *3. Partner Matching Algorithm (hard eligibility filters separated from weighted 0–100 soft scoring)*
  > *4. REST API Layer (`GET /venues/{id}/occupancy`, `POST /checkins`, `DELETE /checkins/{id}`, `POST /matches/search`)*
  > *5. Automated Test Suite (unit + API boundary tests)"*
- **Contribution to Solution:**
  - Eliminates circular dependencies and schema drift between services and routes. Chaining `Models -> Occupancy -> Matcher -> API -> Tests` ensured `occupancy.py` and `matcher.py` remained pure, deterministic domain functions decoupled from HTTP transport concerns.

---

### Iteration 3 — Few-Shot Specification Prompting
- **Technique Added:** Few-Shot Prompting (concrete input-to-output calibration examples).
- **Prompt Enhancement:**
  > *"Calibrate your implementation against these exact Reference Examples:*
  > *- Example 1 (Strong Match): Requester `{sport: "basketball", skill: 3, format: "5v5", window: "18:00-20:00", venue: "court_01"}` vs. Candidate `{sport: "basketball", skill: 4, format: "5v5", window: "18:30-20:30", venue: "court_01"}` -> `score: 88`, `overlap_minutes: 90`, `match_reasons: ["Same venue", "90-min time overlap", "Skill within 1 tier", "Matching 5v5 format"]`.*
  > *- Example 2 (Hard Filter): Requester `{sport: "basketball", skill: 2, window: "18:00-19:00"}` vs. Candidate `{sport: "tennis", skill: 2, window: "18:00-19:00"}` -> Excluded (`score: 0`, reason: `"Sport mismatch"`).*
  > *- Example 3 (Occupancy Decay): Venue `capacity: 20` with `10` check-ins < 90 min old and `6` > 90 min old -> `active_count: 10`, `utilization_pct: 50`, `status: "MODERATE"`."*
- **Contribution to Solution:**
  - Directly anchored the exact mathematical weights in `src/services/matcher.py` (`Venue=25`, `Time=20`, `Skill=35`, `Format/Plan=20` -> `25 + 15 + 28 + 20 = 88`) and prevented an overly restrictive enum bug where passing `"tennis"` in Example 2 might have thrown a `422` schema error instead of exercising the `"Sport mismatch"` hard filter!

---

### Iteration 4 — Structured Outputs
- **Technique Added:** Structured Output Contracts (file paths, JSON schemas, and verification tables).
- **Prompt Enhancement:**
  > *"Place code in `src/models/`, `src/services/occupancy.*`, `src/services/matcher.*`, `src/api/routes.*`, and `tests/`. Every item returned by `POST /matches/search` MUST conform to `{ "candidate_id": string, "score": int, "overlap_minutes": int, "match_reasons": string[] }`. Conclude with a Markdown summary table (`File Path | Responsibility | Tests Passed`)."*
- **Contribution to Solution:**
  - Guaranteed machine-verifiable JSON keys so frontend clients, automated test suites, and parallel collaborators (such as Codex) can integrate against predictable types without adapter boilerplate.

---

### Iteration 5 — Guardrails & Safety Constraints
- **Technique Added:** Privacy, Consent & Validation Guardrails.
- **Prompt Enhancement:**
  > *"Enforce strict guardrails:*
  > *- Privacy: NEVER expose raw user GPS coordinates (`lat`/`lng`), `email`, `phone`, or historical check-in logs in API responses. Use venue associations or coarse distance bands (`< 2 km`, `2-5 km`) only.*
  > *- Consent: Default `location_sharing_enabled` to `false`; block check-ins (`403 Forbidden`) until explicitly enabled; enforce 90-minute TTL and manual checkout.*
  > *- Validation: Reject `capacity <= 0`, skill tiers outside `1–5`, and inverted/empty time windows (`start >= end`)."*
- **Contribution to Solution:**
  - Produced dual-layer privacy protection (`Field(exclude=True)` on internal models plus dedicated `PublicUserProfile` / `PublicVenue` response models) and recursive PII-leakage assertions in `tests/test_api.py`.

---

### Iteration 6 — Tool-Augmented & Multi-Agent Agentic Prompting
- **Technique Added:** Tool-Augmented & Multi-Agent Execution Protocol.
- **Prompt Enhancement:**
  > *"1. Inspect existing repository state and branches via git/CLI tools first; isolate work on a dedicated feature branch and document contracts in `AGENTS.md` so parallel agents (Antigravity + Codex) can merge cleanly.*
  > *2. Run syntax compilers and the automated test suite via terminal tools; diagnose and fix any failures or deprecation warnings before completion."*
- **Contribution to Solution:**
  - Enabled live execution feedback: caught and fixed an ASGI `FileResponse` premature disconnect issue in the test client and eliminated a Starlette 1.10 `HTTP_422` deprecation warning so all 20 tests run with zero warnings. Also established `AGENTS.md` and branch isolation (`feat/antigravity-sports-buddy-mvp`) for conflict-free merging with Codex.

---

### Iteration 7 — Self-Critique & Meta-Prompting (Final Production Prompt)
- **Techniques Added:** Self-Critique Audit + Meta-Prompting Refinement.
- **Prompt Enhancement:**
  > *"Before finalizing, perform an explicit Pre-Completion Self-Critique Audit verifying: (1) zero GPS/PII leakage across all endpoints, (2) defensive handling of `capacity == 0` without `ZeroDivisionError`, (3) strict separation of hard filters vs. soft weights, (4) offline/sandbox resilience in web assets, and (5) explicit test coverage for all 3 reference examples. List every defect caught and resolved."*
- **Contribution to Solution:**
  - Uncovered three subtle defects prior to delivery:
    1. Added defense-in-depth `capacity <= 0` handling inside `compute_venue_occupancy` even if Pydantic validation is bypassed via `model_construct`.
    2. Normalized venue IDs case-insensitively (`"V_A"` vs `"v_a"`) during Haversine coarse distance-band lookup.
    3. Validated sport compatibility on `POST /checkins` (preventing checking into a basketball-only court with `sport="golf"`) and removed external font CDN blocking from `index.html`.

---

### Summary of Prompting Techniques & Measurable Impact

| # | Prompting Technique | Primary Target | Concrete Impact on Codebase |
| :-: | :--- | :--- | :--- |
| 1 | **Zero-Shot Baseline** | Problem exploration | Exposed missing TTL decay, arbitrary scoring, and GPS privacy risks |
| 2 | **Role-Based & Contextual** | Domain & UX fidelity | Shaped 4-sport catalog, workout muscle-split matching, and team-run rosters |
| 3 | **Task Decomposition & Chaining** | Modularity | Clean separation across `models`, `occupancy`, `matcher`, `routes`, and `web` |
| 4 | **Few-Shot Prompting** | Algorithm calibration | Exact `score=88` on Example 1, `"Sport mismatch"` on Example 2, `50% MODERATE` on Example 3 |
| 5 | **Structured Outputs** | Contract stability | Strict `MatchItem` JSON keys and consistent directory layout |
| 6 | **Guardrails** | Privacy & validation | `location_sharing_enabled=False` default, zero PII/GPS leakage, strict bounds (`1–5`, `start<end`) |
| 7 | **Tool-Augmented / Agentic** | Verification & Git flow | Branch isolation (`AGENTS.md` for Codex), terminal test loop catching ASGI/Starlette issues |
| 8 | **Self-Critique & Meta-Prompting** | Edge-case hardening | Caught zero-capacity division, case-insensitive venue lookup, and sport-venue mismatch |
