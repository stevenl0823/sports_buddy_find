/* ==========================================================================
   Rally & Rep — Interactive Frontend Client (Vanilla ES2022)
   Connects to FastAPI endpoints for Preferences, Matching, Occupancy & Squads
   ========================================================================== */

const CURRENT_USER_ID = "u_me";

const SKILL_DESCRIPTIONS = {
  1: "Tier 1 — Beginner / learning fundamentals",
  2: "Tier 2 — Casual recreational participant",
  3: "Tier 3 — Intermediate regular player",
  4: "Tier 4 — Advanced / club-level competitor",
  5: "Tier 5 — Competitive / tournament intensity",
};

const state = {
  activeSport: "basketball",
  filterVenuesBySport: true,
  activeTab: "matcher",
  selectedSkill: 3,
  catalog: {},
  currentUser: null,
  venues: [],
  matches: [],
  sessions: [],
  connections: [],
  activeCheckin: null, // { id, venue_id }
};

function formatSlug(slug) {
  if (!slug) return "";
  return slug
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function initialsFromName(name) {
  return (name || "U")
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");
}

function showToast(message, kind = "info") {
  const banner = document.getElementById("toast-banner");
  const textEl = document.getElementById("toast-message");
  banner.className = "toast-banner";
  if (kind === "error") banner.classList.add("is-error");
  if (kind === "success") banner.classList.add("is-success");
  textEl.textContent = message;
  banner.hidden = false;
}

function hideToast() {
  document.getElementById("toast-banner").hidden = true;
}

async function apiFetch(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  const resp = await fetch(path, { ...options, headers });
  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    const detail = data?.detail
      ? typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail)
      : `Request failed (${resp.status})`;
    throw new Error(detail);
  }
  return data;
}

/* --- Data Loading & Synchronization --- */

async function bootstrap() {
  bindEvents();
  try {
    const [catalogRes, userRes, venuesRes, connectionsRes, sessionsRes] = await Promise.all([
      apiFetch("/catalog/sports"),
      apiFetch(`/users/${CURRENT_USER_ID}`),
      apiFetch("/venues"),
      apiFetch(`/users/${CURRENT_USER_ID}/connections`),
      apiFetch("/sessions"),
    ]);

    state.catalog = catalogRes.sports || {};
    state.currentUser = userRes;
    state.venues = venuesRes;
    state.connections = connectionsRes;
    state.sessions = sessionsRes;

    renderUserHeader();
    renderConsentToggle();
    syncFormWithSport(state.activeSport);
    renderVenues();
    renderSessions();
    renderNetwork();
    await runMatchSearch(false);
  } catch (err) {
    showToast(`Failed to initialize app: ${err.message}`, "error");
  }
}

/* --- Rendering Functions --- */

function renderUserHeader() {
  if (!state.currentUser) return;
  document.getElementById("user-display-name").textContent = state.currentUser.display_name;
  document.getElementById("user-avatar-initials").textContent = initialsFromName(
    state.currentUser.display_name
  );
  const count = state.connections.length;
  document.getElementById("user-meta-summary").textContent = `${state.currentUser.home_area} · ${count} ${
    count === 1 ? "buddy" : "buddies"
  } in network`;
}

function renderConsentToggle() {
  if (!state.currentUser) return;
  const checkbox = document.getElementById("toggle-location-consent");
  const label = document.getElementById("consent-status-label");
  checkbox.checked = Boolean(state.currentUser.location_sharing_enabled);
  label.textContent = checkbox.checked ? "Opted In (90m TTL)" : "Sharing Disabled";
}

function setSkillSelection(tier) {
  state.selectedSkill = Number(tier);
  document.querySelectorAll(".skill-tier-btn").forEach((btn) => {
    btn.classList.toggle("is-selected", Number(btn.dataset.skill) === state.selectedSkill);
  });
  document.getElementById("skill-tier-caption").textContent =
    SKILL_DESCRIPTIONS[state.selectedSkill] || "";
}

function populateHostVenueOptions(sport) {
  const hostVenueSelect = document.getElementById("host-venue");
  const matching = state.venues.filter((v) => v.supported_sports.includes(sport));
  const pool = matching.length ? matching : state.venues;
  hostVenueSelect.innerHTML = pool
    .map((v) => `<option value="${v.id}">${v.name} (${v.area})</option>`)
    .join("");
}

function syncFormWithSport(sport) {
  state.activeSport = sport;

  document.querySelectorAll(".sport-pill").forEach((pill) => {
    pill.classList.toggle("is-active", pill.dataset.sport === sport);
  });
  document.getElementById("input-sport").value = sport;

  const meta = state.catalog[sport] || { formats: [], training_plans: [] };
  const savedPref = (state.currentUser?.preferences || []).find((p) => p.sport === sport);

  // Venue options supporting this sport (+ Flexible option)
  const venueSelect = document.getElementById("input-venue");
  const sportVenues = state.venues.filter((v) => v.supported_sports.includes(sport));
  venueSelect.innerHTML = [
    `<option value="">Any / Flexible Venue</option>`,
    ...sportVenues.map((v) => `<option value="${v.id}">${v.name} — ${v.area} (${v.status})</option>`),
  ].join("");

  // Format options
  const formatSelect = document.getElementById("input-format");
  formatSelect.innerHTML = [
    `<option value="">Any Format</option>`,
    ...meta.formats.map((f) => `<option value="${f}">${formatSlug(f)}</option>`),
  ].join("");

  // Training / Muscle Group Plan options
  const planSelect = document.getElementById("input-training-plan");
  planSelect.innerHTML = [
    `<option value="">Open / Flexible Plan</option>`,
    ...meta.training_plans.map((p) => `<option value="${p}">${formatSlug(p)}</option>`),
  ].join("");

  if (savedPref) {
    setSkillSelection(savedPref.skill_level);
    if (savedPref.window && savedPref.window.includes("-")) {
      const [s, e] = savedPref.window.split("-");
      document.getElementById("input-start-time").value = s;
      document.getElementById("input-end-time").value = e;
    }
    if (savedPref.preferred_venue_id) {
      venueSelect.value = savedPref.preferred_venue_id;
    } else if (sportVenues[0]) {
      venueSelect.value = sportVenues[0].id;
    }
    if (savedPref.format) formatSelect.value = savedPref.format;
    if (savedPref.training_plan) planSelect.value = savedPref.training_plan;
  } else {
    setSkillSelection(3);
    if (sportVenues[0]) venueSelect.value = sportVenues[0].id;
    if (meta.formats[0]) formatSelect.value = meta.formats[0];
    if (meta.training_plans[0]) planSelect.value = meta.training_plans[0];
  }

  document.getElementById("host-sport").value = sport;
  document.getElementById("host-format").value = meta.formats[0] || "open";
  document.getElementById("host-max-players").value = meta.default_team_size || 4;
  populateHostVenueOptions(sport);
}

function renderMatches() {
  const listEl = document.getElementById("match-results-list");
  const countEl = document.getElementById("match-results-count");
  const sportLabel = state.catalog[state.activeSport]?.label || formatSlug(state.activeSport);

  document.getElementById("match-results-heading").textContent = `Compatible ${sportLabel} Buddies`;
  countEl.textContent = `${state.matches.length} ${
    state.matches.length === 1 ? "partner" : "partners"
  } matched`;

  if (!state.matches.length) {
    listEl.innerHTML = `
      <div class="empty-state">
        <strong>No overlapping partners for this exact window yet.</strong>
        <p style="margin: 0.4rem 0 0; font-size: 0.88rem;">
          Try widening your availability window or check Open Team Runs to host a session!
        </p>
      </div>
    `;
    return;
  }

  listEl.innerHTML = state.matches
    .map((m) => {
      const venueInfo = m.venue_name ? `${m.venue_name}` : m.home_area;
      const planBadge = m.training_plan ? ` · Plan: ${formatSlug(m.training_plan)}` : "";
      const formatBadge = m.format ? ` · ${formatSlug(m.format)}` : "";
      const reasonsHtml = m.match_reasons
        .map((r) => `<span class="reason-tag">${r}</span>`)
        .join("");

      const actionBtn = m.in_network
        ? `<button type="button" class="btn-secondary is-connected" disabled>In Network</button>`
        : `<button type="button" class="btn-secondary js-connect-btn" data-buddy-id="${m.candidate_id}" data-buddy-name="${m.display_name}">+ Connect Buddy</button>`;

      return `
        <article class="match-card" id="match-card-${m.candidate_id}">
          <div class="score-dial" aria-label="Compatibility score ${m.score} out of 100">
            <strong>${m.score}</strong>
            <span>Match</span>
          </div>
          <div class="match-body">
            <h3>
              ${m.display_name}
              <span class="distance-badge">${m.distance_band}</span>
            </h3>
            <p class="match-subline">
              Tier ${m.skill_level} · Window ${m.window} (${m.overlap_minutes}m overlap) · ${venueInfo}${formatBadge}${planBadge}
            </p>
            <div class="reason-tags">${reasonsHtml}</div>
          </div>
          <div>${actionBtn}</div>
        </article>
      `;
    })
    .join("");
}

function renderVenues() {
  const grid = document.getElementById("venues-grid");
  const filterBtn = document.getElementById("btn-show-all-venues");
  const sportLabel = state.catalog[state.activeSport]?.label || formatSlug(state.activeSport);

  const visible = state.filterVenuesBySport
    ? state.venues.filter((v) => v.supported_sports.includes(state.activeSport))
    : state.venues;

  document.getElementById("venues-section-heading").textContent = state.filterVenuesBySport
    ? `Live ${sportLabel} Venues`
    : "All Local Courts, Courses & Gyms";
  filterBtn.textContent = state.filterVenuesBySport
    ? `Show All ${state.venues.length} Venues`
    : `Filter by ${sportLabel}`;

  grid.innerHTML = visible
    .map((v) => {
      const clampedPct = Math.min(100, Math.max(0, v.utilization_pct));
      const isCheckedInHere = state.activeCheckin && state.activeCheckin.venue_id === v.id;
      const amenitiesHtml = v.amenities
        .slice(0, 3)
        .map((a) => `<span class="amenity-chip">${a}</span>`)
        .join("");

      const actionHtml = isCheckedInHere
        ? `<button type="button" class="btn-clay js-checkout-btn" id="btn-checkout-${v.id}" data-checkin-id="${state.activeCheckin.id}">Check Out Now</button>`
        : `<button type="button" class="btn-secondary js-checkin-btn" id="btn-checkin-${v.id}" data-venue-id="${v.id}">Check In Here</button>`;

      return `
        <article class="venue-card" id="venue-card-${v.id}">
          <div>
            <div class="venue-top">
              <div>
                <h3>${v.name}</h3>
                <div class="venue-area">${v.area} · Supports ${v.supported_sports.map(formatSlug).join(", ")}</div>
              </div>
              <span class="status-badge status-${v.status}">${v.status}</span>
            </div>

            <div class="meter-block" style="margin-top: 0.85rem;">
              <div class="meter-labels">
                <span><strong>${v.active_count}</strong> / ${v.capacity} active athletes</span>
                <span><strong>${v.utilization_pct}%</strong> capacity</span>
              </div>
              <div class="meter-track">
                <div class="meter-fill status-${v.status}" style="width: ${clampedPct}%;"></div>
              </div>
            </div>

            <div class="amenity-row" style="margin-top: 0.8rem;">${amenitiesHtml}</div>
          </div>

          <div class="venue-footer">
            <span class="ttl-note">Auto-expires after 90 min</span>
            ${actionHtml}
          </div>
        </article>
      `;
    })
    .join("");
}

function renderSessions() {
  const listEl = document.getElementById("team-sessions-list");
  const filtered = state.sessions.filter((s) => s.sport === state.activeSport);
  const items = filtered.length ? filtered : state.sessions;

  listEl.innerHTML = items
    .map((s) => {
      const filled = s.participant_ids.length;
      const openSpots = Math.max(0, s.max_players - filled);
      const joined = s.participant_ids.includes(CURRENT_USER_ID);

      let ctaBtn = "";
      if (joined) {
        ctaBtn = `<button type="button" class="btn-secondary js-leave-session" data-session-id="${s.id}">Leave Roster</button>`;
      } else if (openSpots === 0) {
        ctaBtn = `<button type="button" class="btn-secondary" disabled>Roster Full</button>`;
      } else {
        ctaBtn = `<button type="button" class="btn-primary js-join-session" data-session-id="${s.id}">Join Squad</button>`;
      }

      return `
        <article class="session-card" id="session-card-${s.id}">
          <div class="session-card-head">
            <div>
              <h3>${s.title}</h3>
              <div class="session-meta">
                ${formatSlug(s.sport)} (${formatSlug(s.format)}) · ${s.venue_name} · ${s.window} · Skill Tier ${s.skill_min}–${s.skill_max}
              </div>
            </div>
            <span class="spots-pill ${openSpots === 0 ? "is-full" : ""}">
              ${filled}/${s.max_players} Players (${openSpots} open)
            </span>
          </div>
          ${s.notes ? `<p class="session-notes">${s.notes}</p>` : ""}
          <div class="session-roster">
            <span class="roster-names">Roster: ${s.participant_names.join(", ")}</span>
            ${ctaBtn}
          </div>
        </article>
      `;
    })
    .join("");
}

function renderNetwork() {
  const netEl = document.getElementById("buddy-network-list");
  if (!state.connections.length) {
    netEl.innerHTML = `<div class="empty-state">No buddies connected yet. Match with a partner to start your crew!</div>`;
    return;
  }

  netEl.innerHTML = state.connections
    .map((u) => {
      const sportsList = u.preferences.map((p) => formatSlug(p.sport)).join(", ");
      return `
        <div class="buddy-row">
          <div class="avatar-circle" style="width: 34px; height: 34px; font-size: 0.8rem;">
            ${initialsFromName(u.display_name)}
          </div>
          <div class="buddy-row-info">
            <strong>${u.display_name}</strong>
            <span>${u.home_area} · ${sportsList}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

/* --- Interactive Actions --- */

async function runMatchSearch(savePreference = true) {
  const sport = document.getElementById("input-sport").value;
  const startTime = document.getElementById("input-start-time").value;
  const endTime = document.getElementById("input-end-time").value;
  const venueId = document.getElementById("input-venue").value || null;
  const format = document.getElementById("input-format").value || null;
  const trainingPlan = document.getElementById("input-training-plan").value || null;

  if (startTime >= endTime) {
    showToast("Invalid time window: start time must be strictly before end time.", "error");
    return;
  }

  const windowStr = `${startTime}-${endTime}`;

  try {
    if (savePreference && state.currentUser) {
      const updatedPrefs = (state.currentUser.preferences || []).filter((p) => p.sport !== sport);
      updatedPrefs.unshift({
        sport,
        skill_level: state.selectedSkill,
        format,
        training_plan: trainingPlan,
        window: windowStr,
        preferred_venue_id: venueId,
      });

      state.currentUser = await apiFetch(`/users/${CURRENT_USER_ID}/preferences`, {
        method: "PATCH",
        body: JSON.stringify({ preferences: updatedPrefs }),
      });
    }

    state.matches = await apiFetch("/matches/discover", {
      method: "POST",
      body: JSON.stringify({
        requester_id: CURRENT_USER_ID,
        sport,
        skill_level: state.selectedSkill,
        window: windowStr,
        venue_id: venueId,
        format,
        training_plan: trainingPlan,
      }),
    });

    renderMatches();
    if (savePreference) {
      showToast(`Preferences saved — found ${state.matches.length} compatible partners.`, "success");
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleToggleConsent(enabled) {
  try {
    state.currentUser = await apiFetch(`/users/${CURRENT_USER_ID}/preferences`, {
      method: "PATCH",
      body: JSON.stringify({ location_sharing_enabled: enabled }),
    });
    renderConsentToggle();
    showToast(
      enabled
        ? "Opt-in venue sharing enabled. Your check-ins will auto-expire after 90 minutes."
        : "Venue check-in sharing disabled.",
      "success"
    );
  } catch (err) {
    showToast(err.message, "error");
    renderConsentToggle();
  }
}

async function handleCheckIn(venueId) {
  try {
    const venueObj = state.venues.find((v) => v.id === venueId);
    const checkinSport =
      venueObj && venueObj.supported_sports.length && !venueObj.supported_sports.includes(state.activeSport)
        ? venueObj.supported_sports[0]
        : state.activeSport;
    const res = await apiFetch("/checkins", {
      method: "POST",
      body: JSON.stringify({
        venue_id: venueId,
        user_id: CURRENT_USER_ID,
        sport: checkinSport,
      }),
    });
    state.activeCheckin = { id: res.id, venue_id: res.venue_id };
    state.venues = await apiFetch("/venues");
    renderVenues();
    showToast("Checked in! Live venue occupancy updated (auto-expires in 90 min).", "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleCheckOut(checkinId) {
  try {
    await apiFetch(`/checkins/${checkinId}`, { method: "DELETE" });
    state.activeCheckin = null;
    state.venues = await apiFetch("/venues");
    renderVenues();
    showToast("Checked out manually. Live occupancy updated.", "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleConnectBuddy(buddyId, buddyName) {
  try {
    await apiFetch("/connections", {
      method: "POST",
      body: JSON.stringify({ user_id: CURRENT_USER_ID, buddy_id: buddyId }),
    });
    state.connections = await apiFetch(`/users/${CURRENT_USER_ID}/connections`);
    state.matches = state.matches.map((m) =>
      m.candidate_id === buddyId ? { ...m, in_network: true } : m
    );
    renderUserHeader();
    renderMatches();
    renderNetwork();
    showToast(`Connected with ${buddyName}! Added to your Buddy Network.`, "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* --- Event Wiring --- */

function switchTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("is-active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".workspace-panel").forEach((panel) => {
    panel.classList.toggle("is-active", panel.id === `panel-${tabName}`);
  });
}

function bindEvents() {
  document.getElementById("toast-close-btn").addEventListener("click", hideToast);

  // Sport selector pills
  document.getElementById("sport-pills-group").addEventListener("click", async (e) => {
    const pill = e.target.closest(".sport-pill");
    if (!pill) return;
    syncFormWithSport(pill.dataset.sport);
    renderVenues();
    renderSessions();
    await runMatchSearch(false);
  });

  // Form sport dropdown syncs with top pills
  document.getElementById("input-sport").addEventListener("change", async (e) => {
    syncFormWithSport(e.target.value);
    renderVenues();
    renderSessions();
    await runMatchSearch(false);
  });

  // Workspace tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // Skill tier buttons
  document.getElementById("skill-tier-selector").addEventListener("click", (e) => {
    const btn = e.target.closest(".skill-tier-btn");
    if (btn) setSkillSelection(Number(btn.dataset.skill));
  });

  // Match search form submit
  document.getElementById("match-search-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    await runMatchSearch(true);
  });

  // Connect buddy clicks
  document.getElementById("match-results-list").addEventListener("click", async (e) => {
    const btn = e.target.closest(".js-connect-btn");
    if (btn) {
      await handleConnectBuddy(btn.dataset.buddyId, btn.dataset.buddyName);
    }
  });

  // Location consent switch
  document.getElementById("toggle-location-consent").addEventListener("change", async (e) => {
    await handleToggleConsent(e.target.checked);
  });

  // Filter / Show all venues
  document.getElementById("btn-show-all-venues").addEventListener("click", () => {
    state.filterVenuesBySport = !state.filterVenuesBySport;
    renderVenues();
  });

  // Venue check-in / checkout delegation
  document.getElementById("venues-grid").addEventListener("click", async (e) => {
    const inBtn = e.target.closest(".js-checkin-btn");
    if (inBtn) {
      await handleCheckIn(inBtn.dataset.venueId);
      return;
    }
    const outBtn = e.target.closest(".js-checkout-btn");
    if (outBtn) {
      await handleCheckOut(outBtn.dataset.checkinId);
    }
  });

  // Host new team session form toggle & submit
  const hostForm = document.getElementById("host-session-form");
  document.getElementById("btn-toggle-host-form").addEventListener("click", () => {
    hostForm.hidden = !hostForm.hidden;
  });
  document.getElementById("btn-cancel-host-session").addEventListener("click", () => {
    hostForm.hidden = true;
  });
  document.getElementById("host-sport").addEventListener("change", (e) => {
    populateHostVenueOptions(e.target.value);
  });

  hostForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const start = document.getElementById("host-start").value;
    const end = document.getElementById("host-end").value;
    if (start >= end) {
      showToast("Session start time must be before end time.", "error");
      return;
    }
    try {
      await apiFetch("/sessions", {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("host-title").value.trim(),
          sport: document.getElementById("host-sport").value,
          venue_id: document.getElementById("host-venue").value,
          format: document.getElementById("host-format").value.trim(),
          max_players: Number(document.getElementById("host-max-players").value),
          window: `${start}-${end}`,
          host_user_id: CURRENT_USER_ID,
          notes: document.getElementById("host-notes").value.trim(),
        }),
      });
      hostForm.reset();
      hostForm.hidden = true;
      state.sessions = await apiFetch("/sessions");
      renderSessions();
      showToast("Open session published! Teammates can now join your roster.", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Join / Leave team session delegation
  document.getElementById("team-sessions-list").addEventListener("click", async (e) => {
    const joinBtn = e.target.closest(".js-join-session");
    if (joinBtn) {
      try {
        await apiFetch(`/sessions/${joinBtn.dataset.sessionId}/join`, {
          method: "POST",
          body: JSON.stringify({ user_id: CURRENT_USER_ID }),
        });
        state.sessions = await apiFetch("/sessions");
        renderSessions();
        showToast("Joined the squad roster!", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
      return;
    }
    const leaveBtn = e.target.closest(".js-leave-session");
    if (leaveBtn) {
      try {
        await apiFetch(`/sessions/${leaveBtn.dataset.sessionId}/leave`, {
          method: "POST",
          body: JSON.stringify({ user_id: CURRENT_USER_ID }),
        });
        state.sessions = await apiFetch("/sessions");
        renderSessions();
        showToast("Removed from session roster.", "info");
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });
}

document.addEventListener("DOMContentLoaded", bootstrap);
