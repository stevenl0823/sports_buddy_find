# Rally & Rep — 9-Slide PowerPoint Presentation Deck

> **Note:** A ready-to-open Microsoft PowerPoint file (`Rally_and_Rep_Presentation.pptx`) with these exact 9 slides (16:9 widescreen, styled theme, and speaker notes) has also been generated and saved in your GitHub repository under `docs/deliverables/Rally_and_Rep_Presentation.pptx`! You can either download that `.pptx` directly or copy-paste the slide content below.

---

## Slide 1: Title Slide — Project Vision
- **Title:** Rally & Rep: Privacy-First Sports Buddy Matching & Live Venue Occupancy
- **Subtitle:** An AI-Engineered Social Fitness Platform for Basketball, Golf, Pickleball & Gym Workouts
- **On-Slide Metadata:**
  - **Live Public Web App:** `https://stevenl0823.github.io/sports_buddy_find/`
  - **GitHub Repository:** `https://github.com/stevenl0823/sports_buddy_find`
  - **Languages Supported:** English (`EN`) · 中文 (`ZH`) · Español (`ES`)
- **Speaker Notes:**
  Welcome everyone. Today I am presenting *Rally & Rep*, a privacy-first social fitness web application built through an iterative Generative AI engineering workflow. Our goal is to eliminate the randomness of finding compatible workout partners and help athletes avoid overcrowded gyms and sports courts.

---

## Slide 2: Project Overview — The Problem & Opportunity
- **Headline:** Why Finding a Workout Partner or Open Court Still Fails Today
- **4 Core Pain Points (2×2 Visual Grid):**
  1. **Skill Mismatches:** Random walk-up pickup games mix Tier 1 beginners with Tier 5 competitors.
  2. **Unfilled Team Rosters:** `5v5` basketball (`10` players), golf tee times (`4`), pickleball doubles (`4`), and barbell spotters (`2`) stall when even one player is missing.
  3. **Workout Split Misalignment:** Gym-goers at the same facility rarely know who else is training *Leg Day* or *Chest & Triceps* at the exact same hour.
  4. **Unpredictable Peak Crowding:** Athletes waste `30–60 min` commuting to packed weight rooms or empty courts.
- **Target Users & Opportunity:** Replace ad-hoc group chats and walk-up luck with opt-in live occupancy and deterministic multi-factor partner matching.
- **Speaker Notes:**
  Whether you play pickup basketball, golf, pickleball, or lift weights, two questions always come up: *Who can I play with at my level today?* and *Is the facility too crowded right now?* Right now people rely on luck or scattered group chats. Rally & Rep turns that friction into an organized local sports network.

---

## Slide 3: Solution Architecture & Core Capabilities
- **Headline:** Full-Stack Platform Built Across Four Launch Sports
- **Key Capabilities:**
  - **1. Live 90-Minute Venue Occupancy:** Opt-in check-ins auto-expire after `90 minutes` (or manual checkout) and classify courts/gyms into `QUIET` (`<40%`), `MODERATE` (`40–75%`), and `PEAK` (`>75%`).
  - **2. Deterministic `0–100` Partner Matcher:** Hard eligibility filters + weighted soft factors (skill, time overlap, coarse distance band, game format & muscle split).
  - **3. Open Team Runs & Buddy Network:** Multi-player rosters (`Join Squad` / `+ Host Run`) with capacity locks + persistent buddy connections.
  - **4. Trilingual UI & RAG In-App Chatbot:** Instant `EN / 中文 / ES` switching plus a live-data-grounded assistant with clickable navigation chips.
- **Tech Stack Footer:** Python 3.12 · FastAPI · Pydantic v2 · Vanilla HTML5/CSS3/ES2022 · Pytest & Playwright · GitHub Actions CI & Pages
- **Speaker Notes:**
  We launched with four major sports verticals: Basketball, Golf, Pickleball, and Gym Workouts. Under the hood, a Python FastAPI backend powers typed Pydantic validation, a 90-minute sliding occupancy engine, a 0-to-100 compatibility matcher, and a live-data-grounded trilingual chatbot—paired with a fast, zero-dependency responsive frontend.

---

## Slide 4: Prompting Strategies (Part 1 — Design & Quantitative Calibration)
- **Headline:** Progressive Prompt Engineering: From Zero-Shot to Calibrated Specs
- **Iterative Progression:**
  - **Zero-Shot Baseline:** *"Build a sports buddy & gym occupancy app"* → Exposed critical flaws: arbitrary match scores, non-expiring stale check-ins, and leaked raw GPS coordinates.
  - **Contextual & Role-Based Prompting:** Framed persona as *Principal Full-Stack Engineer & Applied Algorithm Designer* with 4-sport domain workflows and same-day muscle splits.
  - **Task Decomposition & Chaining:** Ordered 5-stage dependency pipeline (`Models → Occupancy → Matcher → REST API → Tests`) preventing schema drift.
  - **Few-Shot Calibration:** Ground-truth examples locked exact weights (`score = 88` for 90-min overlap + 1-tier skill delta; `score = 0` `"Sport mismatch"`; `50% MODERATE` decay).
- **Speaker Notes:**
  Our zero-shot baseline showed why prompt engineering matters: without constraints, AI forgets check-in expiration and leaks raw latitude/longitude. By layering role context, sequential task decomposition, and few-shot numerical examples, we calibrated our exact scoring weights and hard-filter boundaries mathematically.

---

## Slide 5: Prompting Strategies (Part 2 — Meta-Prompting, RAG & Agentic QA)
- **Headline:** Eliminating Hallucinations & Edge-Case Bugs via RAG and Agentic Loops
- **Advanced Techniques Applied:**
  - **Meta-Prompting & Self-Critique:** Embedded a Pre-Completion Audit loop that caught `capacity == 0` division hazards, enum-vs-hard-filter conflicts, and case-insensitive venue lookups before release.
  - **Retrieval-Augmented Generation (RAG):** Grounded `POST /chat` in real-time store retrieval (live 90-min check-ins, open squad spots, candidate pools) so venue traffic answers never hallucinate.
  - **Privacy & Validation Guardrails:** Enforced `location_sharing_enabled = False` default, `exclude=True` PII/GPS redaction, and `start < end` time bounds.
  - **Agentic & Multi-Agent Git Prompting:** Coordinated parallel branch isolation (`AGENTS.md`), automated `pytest` + headless Chromium execution, and live CI self-healing.
- **Speaker Notes:**
  To build the in-app chatbot safely, we used a RAG pattern—retrieving live venue headcounts and open team rosters at query time rather than letting a model guess crowding numbers. Combined with meta-prompted self-critique and agentic terminal testing, we caught subtle edge cases early and kept CI 100% green.

---

## Slide 6: Key Outputs — Scoring Engine & Privacy-by-Design
- **Headline:** Explainable `0–100` Matching Without Sacrificing Location Privacy
- **Two-Stage Compatibility Engine:**
  - **Stage 1 (Hard Filters):** Excludes self-matches, mismatched sports (`score = 0`), and non-overlapping windows (`overlap <= 0`).
  - **Stage 2 (Weighted Soft Factors = `100` pts):**
    - Skill-Tier Proximity (`1–5`): **35 pts**
    - Venue / Coarse Distance Band (`Same venue`, `< 2 km`, `2–5 km`): **25 pts**
    - Time Overlap Duration (vs. 120-min full session): **20 pts**
    - Game Format & Same-Day Workout Muscle Split: **20 pts**
- **Privacy Guardrails Verified:**
  - `location_sharing_enabled = False` by default (`HTTP 403` if unconsented)
  - `0` raw `lat`, `lng`, `email`, or `phone` fields exposed across any endpoint (tested via 100% synthetic canary PII tokens)
- **Speaker Notes:**
  Every partner recommendation is transparent and deterministic. Users see why someone scored 88 or 100—such as *Same venue*, *90-min time overlap*, and *Same training plan (leg day)*—while raw GPS coordinates and contact details are strictly stripped at two independent schema layers.

---

## Slide 7: Evaluation Findings — `122` Tests & High-Concurrency Stress Results
- **Headline:** 100% Pass Rate Across Requirements, 70 Use Cases, and 40-User Burst Stress
- **Verification Highlights:**
  - **`122 / 122` `pytest` Tests Passed:** `20` formal requirements (`REQ-01..20`) + `70` use cases across `7` categories (Functionality, Accuracy, UX, Output Quality, Reliability, Responsiveness, Visualization).
  - **Visual & Responsive Quality:** WCAG AA contrast `>11:1` (body) / `>7:1` (CTAs); `0` horizontal overflow on `375×812` mobile viewports.
- **Live HTTP Latency & Stress Benchmark Table:**
  - `GET /venues/{id}/occupancy`: Min **26.8 ms** | Median **49.4 ms** | Max **98.2 ms** | **0 Failed**
  - `POST /matches/search`: Min **24.8 ms** | Median **65.8 ms** | Max **122.3 ms** | **0 Failed**
  - `POST /chat` (Trilingual RAG): Min **22.0 ms** | Median **40.0 ms** | Max **58.7 ms** | **0 Failed**
  - **40-User Mixed Stress (`600` reqs):** Median **139.9 ms** | **276.7 req/s** | **0 Failed (`100%` thread-safe)**
- **Speaker Notes:**
  We didn't just test happy paths. We verified 70 distinct quality use cases in pytest and headless Chromium, plus a 40-worker concurrent stress wave firing 600 simultaneous check-ins, searches, roster joins, and trilingual chat queries—recording zero failed requests and zero race-condition roster overflows.

---

## Slide 8: Live Website Demonstration (`stevenl0823.github.io/sports_buddy_find`)
- **Headline:** Live Interactive Walkthrough — 4 User Flows in 90 Seconds
- **Live Demo Script (Click-by-Click):**
  1. **Multilingual Switch (`EN → 中文 → ES`):** Toggle language pills in the top-right header to show instant localization of sports, muscle plans, and match cards.
  2. **Same-Day Workout / 5v5 Matching:** Select **Workout → Tier 3 → Leg Day**, click *Save Preference & Find Compatible Buddies*, inspect **Elena Rostova (`95–100 Match`)**, and click **`+ Connect Buddy`**.
  3. **Privacy Consent & Live Occupancy:** Open **Live Occupancy**, show sharing is **Disabled by default**, toggle **Opt-In ON**, click **Check In Here** (watch meter update live), then **Check Out Now**.
  4. **RAG Chatbot & Deep-Link Navigation:** Open **Ask Assistant**, click *"Pickleball live traffic"* (or ask in Chinese/Spanish), view real-time court comparison, and click **`Open Live Occupancy →`**.
- **Speaker Notes:**
  *(Switch screen to https://stevenl0823.github.io/sports_buddy_find/ and walk through these four quick steps live—showing trilingual switching, deterministic muscle-split matching, the opt-in check-in privacy guardrail, and the live-traffic assistant.)*

---

## Slide 9: Responsible AI, Business Value & Next Steps
- **Headline:** Responsible Governance & Measurable Real-World Impact
- **Responsible AI & Limitations:**
  - **100% Synthetic Data:** Fictional venues + `@example.com` / `555-01XX` canary tokens (zero real PII).
  - **Mitigations:** RAG grounding prevents hallucinated crowding; symmetric skill proximity prevents beginner bias; 90-min TTL prevents stale tracking.
  - **Remaining Limitations:** Opt-in check-ins sample app users rather than physical turnstiles; self-reported skill tiers remain subjective.
- **Business Value & Roadmap:**
  - **Saves `30–60 min`** per avoided peak-crowding commute and cuts group-game coordination from hours to **`< 30 seconds`**.
  - **`$0` Runtime External API Fees** (internal Haversine distance bands + grounded store assistant; `~277 req/s` on 1 lightweight process).
  - **Next Steps:** Persistent PostgreSQL/SQLite storage, OAuth login + DUPR/handicap verification, and university recreation center pilot.
- **Speaker Notes:**
  By combining Responsible AI guardrails—100% synthetic test data, RAG grounding, and strict location opt-in—with zero third-party per-query API fees, Rally & Rep delivers immediate time savings for athletes and peak-load smoothing for facilities, ready to scale into a campus or municipal pilot. Thank you!
