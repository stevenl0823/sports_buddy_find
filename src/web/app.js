/* ==========================================================================
   Rally & Rep — Interactive Frontend Client (Vanilla ES2022)
   Supports 3 Languages (EN / 中文 / ES) + Grounded In-App Assistant Chatbot
   ========================================================================== */

const runtime = window.RALLY_RUNTIME || { mode: "static", apiOrigin: "" };
let currentUserId = null;
let account = null;
const DAY_KEYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];

const state = {
  lang: "en",
  activeSport: "basketball",
  filterVenuesBySport: true,
  activeTab: "matcher",
  selectedSkill: 3,
  catalog: {},
  currentUser: null,
  authGuestMode: false,
  venues: [],
  matches: [],
  sessions: [],
  connections: [],
  activeCheckin: null, // Only the current visit, never a history.
  chatOpen: false,
  chatHistory: [], // [{ role: 'bot' | 'user', text: string, actions?: [] }]
};

function t() {
  return window.RallyI18n.I18N_DICTIONARY[state.lang] || window.RallyI18n.I18N_DICTIONARY.en;
}

function formatSlug(slug) {
  if (!slug) return "";
  if (state.lang !== "en") {
    const localized = window.RallyI18n.SLUG_TRANSLATIONS[state.lang]?.[slug];
    if (localized) return localized;
    const sportLocalized = t().sports?.[slug];
    if (sportLocalized) return sportLocalized;
  }
  return slug
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function sportDisplayName(sport) {
  return t().sports?.[sport] || state.catalog[sport]?.label || formatSlug(sport);
}

function statusDisplayName(status) {
  return t().statusLabels?.[status] || status;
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
  if (state.authGuestMode && runtime.mode !== "demo") {
    return window.RallyStandaloneEngine.handleRequest(path, options);
  }
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (account) {
    headers.Authorization = `Bearer ${await account.getToken()}`;
  } else if (!state.authGuestMode) {
    throw new Error("Sign in or choose guest mode.");
  }
  const resp = await fetch(runtime.apiOrigin + path, { ...options, headers, cache: "no-store" });
  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    const detail = data?.detail
      ? typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail)
      : `Request failed (${resp.status})`;
    throw Object.assign(new Error(detail), { status: resp.status });
  }
  return data;
}

/* --- Language / i18n Application --- */

function applyStaticTranslations() {
  const dict = t();
  document.documentElement.lang = state.lang;

  document.querySelectorAll(".lang-btn").forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.lang === state.lang);
  });

  document.getElementById("brand-subtitle").textContent = dict.brandSubtitle;

  // Sport pills & sport select options
  ["basketball", "golf", "pickleball", "workout"].forEach((sp) => {
    const pill = document.getElementById(`sport-pill-${sp}`);
    if (pill) pill.textContent = dict.sports[sp];
  });

  ["input-sport", "host-sport"].forEach((selectId) => {
    const sel = document.getElementById(selectId);
    if (!sel) return;
    Array.from(sel.options).forEach((opt) => {
      if (dict.sports[opt.value]) opt.textContent = dict.sports[opt.value];
    });
  });

  // Workspace tabs
  document.getElementById("tab-btn-matcher").textContent = dict.tabs.matcher;
  document.getElementById("tab-btn-occupancy").textContent = dict.tabs.occupancy;
  document.getElementById("tab-btn-sessions").textContent = dict.tabs.sessions;

  // Matcher form labels
  document.getElementById("pref-form-heading").textContent = dict.prefHeading;
  document.getElementById("pref-form-desc").textContent = dict.prefDesc;
  document.getElementById("label-input-sport").textContent = dict.labelSport;
  document.getElementById("label-skill-tier").textContent = dict.labelSkill;
  document.getElementById("label-start-time").textContent = dict.labelFrom;
  document.getElementById("label-end-time").textContent = dict.labelUntil;
  document.getElementById("label-input-day").textContent = dict.labelDay;
  document.getElementById("label-input-venue").textContent = dict.labelVenue;
  document.getElementById("label-input-format").textContent = dict.labelFormat;
  document.getElementById("label-input-plan").textContent = dict.labelPlan;
  document.getElementById("btn-find-matches").textContent = dict.btnFindMatches;

  // Occupancy consent labels
  document.getElementById("consent-title").textContent = dict.consentTitle;
  document.getElementById("consent-desc").textContent = dict.consentDesc;

  // Team sessions & network labels
  document.getElementById("sessions-heading").textContent = dict.sessionsHeading;
  document.getElementById("sessions-desc").textContent = dict.sessionsDesc;
  document.getElementById("btn-toggle-host-form").textContent = dict.btnHostToggle;
  document.getElementById("host-form-heading").textContent = dict.hostFormHeading;
  document.getElementById("label-host-title").textContent = dict.hostTitleLabel;
  document.getElementById("host-title").placeholder = dict.hostTitlePlaceholder;
  document.getElementById("label-host-sport").textContent = dict.hostSportLabel;
  document.getElementById("label-host-venue").textContent = dict.hostVenueLabel;
  document.getElementById("label-host-format").textContent = dict.hostFormatLabel;
  document.getElementById("label-host-spots").textContent = dict.hostSpotsLabel;
  document.getElementById("label-host-start").textContent = dict.hostStartLabel;
  document.getElementById("label-host-end").textContent = dict.hostEndLabel;
  document.getElementById("label-host-day").textContent = dict.hostDayLabel;
  document.getElementById("label-host-notes").textContent = dict.hostNotesLabel;
  document.getElementById("host-notes").placeholder = dict.hostNotesPlaceholder;
  document.getElementById("btn-submit-host-session").textContent = dict.btnPublishSession;
  document.getElementById("btn-cancel-host-session").textContent = dict.btnCancel;
  document.getElementById("network-heading").textContent = dict.networkHeading;
  document.getElementById("network-desc").textContent = dict.networkDesc;

  // Chatbot labels
  document.getElementById("chatbot-launcher-label").textContent = dict.chatLauncher;
  document.getElementById("chatbot-title").textContent = dict.chatTitle;
  document.getElementById("chatbot-subtitle").textContent = dict.chatSubtitle;
  document.getElementById("chatbot-input").placeholder = dict.chatPlaceholder;
  document.getElementById("chatbot-send-btn").textContent = dict.chatSend;

  populateDayOptions("input-day-of-week");
  populateDayOptions("host-day-of-week");
  setSkillSelection(state.selectedSkill);
}

function setLanguage(lang) {
  if (!["en", "zh", "es"].includes(lang)) return;
  state.lang = lang;
  try {
    window.localStorage.setItem("rally_rep_lang", lang);
  } catch (_) {
    // ignore storage restrictions
  }
  applyStaticTranslations();
  renderUserHeader();
  renderConsentToggle();
  refreshDynamicDropdownLabels();
  renderMatches();
  renderVenues();
  renderSessions();
  renderNetwork();

  if (state.chatHistory.length <= 1) {
    state.chatHistory = [{ role: "bot", text: t().chatWelcome, actions: [] }];
  }
  renderChatMessages();
  renderChatSuggestions(t().chatQuickPrompts);
}

function refreshDynamicDropdownLabels() {
  const dict = t();
  const venueSelect = document.getElementById("input-venue");
  const prevVenue = venueSelect.value;
  const sportVenues = state.venues.filter((v) => v.supported_sports.includes(state.activeSport));
  venueSelect.innerHTML = [
    `<option value="">${dict.anyVenue}</option>`,
    ...sportVenues.map(
      (v) => `<option value="${v.id}">${v.name} — ${v.area} (${statusDisplayName(v.status)})</option>`
    ),
  ].join("");
  venueSelect.value = prevVenue;

  const meta = state.catalog[state.activeSport] || { formats: [], training_plans: [] };
  const formatSelect = document.getElementById("input-format");
  const prevFormat = formatSelect.value;
  formatSelect.innerHTML = [
    `<option value="">${dict.anyFormat}</option>`,
    ...meta.formats.map((f) => `<option value="${f}">${formatSlug(f)}</option>`),
  ].join("");
  formatSelect.value = prevFormat;

  const planSelect = document.getElementById("input-training-plan");
  const prevPlan = planSelect.value;
  planSelect.innerHTML = [
    `<option value="">${dict.anyPlan}</option>`,
    ...meta.training_plans.map((p) => `<option value="${p}">${formatSlug(p)}</option>`),
  ].join("");
  planSelect.value = prevPlan;
  const hostFormat = document.getElementById("host-format");
  for (const option of hostFormat.options) {
    option.textContent = option.value === "open" ? dict.anyFormat : formatSlug(option.value);
  }
  updateHoursHint("input");
  updateHoursHint("host");
}

/* --- Data Loading & Synchronization --- */

async function bootstrap() {
  bindEvents();
  state.chatHistory = [{ role: "bot", text: t().chatWelcome, actions: [] }];
  applyStaticTranslations();
  renderChatMessages();
  renderChatSuggestions(t().chatQuickPrompts);

  if (window.RALLY_AUTH_STATE) await openProfile(window.RALLY_AUTH_STATE);
}

// A sleeping Render service can take a minute to wake. Retry only this GET,
// never a preference update, join, check-in or other user action.
async function loadLiveProfile(identity) {
  const status = document.getElementById("auth-status");
  status.textContent = "Loading your profile… Starting the server can take about a minute.";
  const deadline = Date.now() + 75000;
  let delay = 1000;
  while (account === identity) {
    const remaining = deadline - Date.now();
    if (remaining <= 0) break;
    try {
      const profile = await apiFetch("/me", { signal: AbortSignal.timeout(remaining) });
      if (profile?.id) return profile; // A startup page can return HTML with HTTP 200.
    } catch (err) {
      if (err.name === "TimeoutError") break;
      const offline = err instanceof TypeError || err.code === "auth/network-request-failed";
      if (!offline && ![408, 502, 503, 504].includes(err.status)) throw err;
    }
    if (account !== identity) return;
    if (Date.now() + delay >= deadline) break;
    status.textContent = "Retrying your connection… The server can take about a minute to start.";
    await new Promise((resolve) => setTimeout(resolve, delay));
    delay = Math.min(delay * 2, 16000);
  }
  throw new Error("The server is still unavailable.");
}

async function openProfile(identity) {
  const guestButton = document.getElementById("continue-as-guest");
  const signInButton = document.getElementById("google-sign-in-btn");
  signInButton.disabled = true;
  guestButton.disabled = !identity;
  account = identity;
  state.authGuestMode = !identity;
  try {
    const profile = identity ? await loadLiveProfile(identity) : await apiFetch("/users/u_me");
    if (account !== identity) return; // The player chose the isolated demo while waiting.
    guestButton.disabled = true;
    state.currentUser = profile;
    currentUserId = state.currentUser.id;
    const [catalog, connections, sessions] = await Promise.all([
      apiFetch("/catalog/sports"),
      apiFetch(`/users/${currentUserId}/connections`),
      apiFetch("/sessions"),
      refreshOccupancy(),
    ]);
    state.catalog = catalog.sports || {};
    state.connections = connections;
    state.sessions = sessions;
    renderUserHeader();
    renderConsentToggle();
    syncFormWithSport(state.activeSport);
    renderSessions();
    renderNetwork();
    await runMatchSearch(false);
    document.getElementById("auth-identity").hidden = !identity;
    document.getElementById("auth-account-name").textContent = identity?.accountName || "";
    document.getElementById("auth-screen").hidden = true;
    document.getElementById("app-shell").hidden = false;
    document.getElementById("chatbot-widget").hidden = false;
  } catch (err) {
    if (account !== identity) return;
    if (identity) {
      signInButton.querySelector("span:last-child").textContent = "Retry loading profile";
      signInButton.disabled = false;
    }
    account = null;
    currentUserId = null;
    state.currentUser = null;
    state.authGuestMode = false;
    setActiveCheckin(null);
    document.getElementById("auth-status").textContent =
      `Unable to load your profile. ${err.message} Try again or continue as a guest.`;
  } finally {
    guestButton.disabled = false;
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
  document.getElementById("user-meta-summary").textContent = t().buddiesCount(
    state.currentUser.home_area,
    count
  );
}

function renderConsentToggle() {
  if (!state.currentUser) return;
  const checkbox = document.getElementById("toggle-location-consent");
  const label = document.getElementById("consent-status-label");
  checkbox.checked = Boolean(state.currentUser.location_sharing_enabled);
  label.textContent = checkbox.checked ? t().consentOn : t().consentOff;
}

function setSkillSelection(tier) {
  state.selectedSkill = Number(tier);
  document.querySelectorAll(".skill-tier-btn").forEach((btn) => {
    btn.classList.toggle("is-selected", Number(btn.dataset.skill) === state.selectedSkill);
  });
  document.getElementById("skill-tier-caption").textContent =
    t().skillDescriptions[state.selectedSkill] || "";
}

function syncHostSport(sport) {
  const meta = state.catalog[sport];
  document.getElementById("host-sport").value = sport;
  document.getElementById("host-max-players").value = meta?.default_team_size ?? 4;
  document.getElementById("host-format").replaceChildren(
    ...(meta?.formats ?? []).map((format) => new Option(formatSlug(format), format)),
    new Option(t().anyFormat, "open")
  );
  const hostVenueSelect = document.getElementById("host-venue");
  const matching = state.venues.filter((v) => v.supported_sports.includes(sport));
  hostVenueSelect.replaceChildren(
    ...matching.map((v) => new Option(`${v.name} (${v.area})`, v.id))
  );
  document.getElementById("btn-submit-host-session").disabled = !matching.length;
  updateHoursHint("host");
}

function populateDayOptions(selectId) {
  const select = document.getElementById(selectId);
  if (!select) return;
  const previous = select.value;
  select.innerHTML = DAY_KEYS.map(
    (day) => `<option value="${day}">${t().days[day]}</option>`
  ).join("");
  select.value = DAY_KEYS.includes(previous) ? previous : "monday";
}

function selectedVenueHours(venueId, day) {
  const venue = state.venues.find((item) => item.id === venueId);
  return venue ? { venue, hours: venue.operating_hours?.[day] ?? null } : null;
}

function updateHoursHint(formName) {
  const isHost = formName === "host";
  const venueId = document.getElementById(isHost ? "host-venue" : "input-venue").value;
  const day = document.getElementById(isHost ? "host-day-of-week" : "input-day-of-week").value;
  const hint = document.getElementById(isHost ? "host-hours-hint" : "input-hours-hint");
  const selection = selectedVenueHours(venueId, day);
  if (!selection) {
    hint.textContent = "";
    return;
  }
  const hoursLabel = selection.hours || t().hoursClosed;
  const estimateLabel = selection.venue.hours_is_estimate ? ` — ${t().hoursEstimated}` : "";
  hint.textContent = `${t().facilityHours} (${t().days[day]}): ${hoursLabel}${estimateLabel}`;
}

function isWithinVenueHours(venueId, day, startTime, endTime) {
  if (!venueId) return true;
  const selection = selectedVenueHours(venueId, day);
  if (!selection || !selection.hours) {
    showToast(t().toastVenueClosed(selection?.venue.name || venueId, t().days[day]), "error");
    return false;
  }
  const [opensAt, closesAt] = selection.hours.split("-");
  if (startTime < opensAt || endTime > closesAt) {
    showToast(
      t().toastOutsideHours(selection.venue.name, t().days[day], selection.hours),
      "error"
    );
    return false;
  }
  return true;
}

function readSchedule(formName) {
  const isHost = formName === "host";
  const venueId = document.getElementById(isHost ? "host-venue" : "input-venue").value || null;
  const dayOfWeek = document.getElementById(isHost ? "host-day-of-week" : "input-day-of-week").value;
  const start = document.getElementById(isHost ? "host-start" : "input-start-time").value;
  const until = document.getElementById(isHost ? "host-end" : "input-end-time").value;
  // HTML time fields use 00:00 for midnight. The API uses 24:00 at the end of a day.
  const end = until === "00:00" ? "24:00" : until;
  if (!start || !end || start >= end) {
    showToast(t().toastInvalidWindow, "error");
    return null;
  }
  if (!isWithinVenueHours(venueId, dayOfWeek, start, end)) return null;
  return { venueId, dayOfWeek, windowStr: `${start}-${end}` };
}

function syncFormWithSport(sport) {
  state.activeSport = sport;
  const dict = t();

  document.querySelectorAll(".sport-pill").forEach((pill) => {
    pill.classList.toggle("is-active", pill.dataset.sport === sport);
  });
  document.getElementById("input-sport").value = sport;

  const meta = state.catalog[sport] || { formats: [], training_plans: [] };
  const savedPref = (state.currentUser?.preferences || []).find((p) => p.sport === sport);

  const venueSelect = document.getElementById("input-venue");
  const sportVenues = state.venues.filter((v) => v.supported_sports.includes(sport));
  venueSelect.innerHTML = [
    `<option value="">${dict.anyVenue}</option>`,
    ...sportVenues.map(
      (v) => `<option value="${v.id}">${v.name} — ${v.area} (${statusDisplayName(v.status)})</option>`
    ),
  ].join("");

  const formatSelect = document.getElementById("input-format");
  formatSelect.innerHTML = [
    `<option value="">${dict.anyFormat}</option>`,
    ...meta.formats.map((f) => `<option value="${f}">${formatSlug(f)}</option>`),
  ].join("");

  const planSelect = document.getElementById("input-training-plan");
  planSelect.innerHTML = [
    `<option value="">${dict.anyPlan}</option>`,
    ...meta.training_plans.map((p) => `<option value="${p}">${formatSlug(p)}</option>`),
  ].join("");

  const startInput = document.getElementById("input-start-time");
  const endInput = document.getElementById("input-end-time");
  const [start, end] = savedPref?.window?.split("-") ?? [];
  startInput.value = start || startInput.defaultValue;
  endInput.value = end === "24:00" ? "00:00" : end || endInput.defaultValue;

  if (savedPref) {
    setSkillSelection(savedPref.skill_level);
    document.getElementById("input-day-of-week").value = savedPref.day_of_week || "monday";
    venueSelect.value = savedPref.preferred_venue_id ?? "";
    if (savedPref.format) formatSelect.value = savedPref.format;
    if (savedPref.training_plan) planSelect.value = savedPref.training_plan;
  } else {
    setSkillSelection(3);
    document.getElementById("input-day-of-week").value = "monday";
    if (sportVenues[0]) venueSelect.value = sportVenues[0].id;
    if (meta.formats[0]) formatSelect.value = meta.formats[0];
    if (meta.training_plans[0]) planSelect.value = meta.training_plans[0];
  }

  document.getElementById("host-day-of-week").value = "monday";
  syncHostSport(sport);
  updateHoursHint("input");
}

function renderMatches() {
  const dict = t();
  const listEl = document.getElementById("match-results-list");
  const countEl = document.getElementById("match-results-count");
  const sportLabel = sportDisplayName(state.activeSport);

  document.getElementById("match-results-heading").textContent =
    dict.compatibleBuddiesHeading(sportLabel);
  countEl.textContent = dict.partnersMatchedCount(state.matches.length);

  if (!state.matches.length) {
    listEl.innerHTML = `
      <div class="empty-state">
        <strong>${dict.emptyMatchesTitle}</strong>
        <p style="margin: 0.4rem 0 0; font-size: 0.88rem;">
          ${dict.emptyMatchesDesc}
        </p>
      </div>
    `;
    return;
  }

  listEl.innerHTML = state.matches
    .map((m) => {
      const venueInfo = m.venue_name ? `${m.venue_name}` : m.home_area;
      const planBadge = m.training_plan ? ` · ${dict.planWord}: ${escapeHtml(formatSlug(m.training_plan))}` : "";
      const formatBadge = m.format ? ` · ${escapeHtml(formatSlug(m.format))}` : "";
      const reasonsHtml = m.match_reasons
        .map((r) => `<span class="reason-tag">${escapeHtml(window.RallyI18n.translateReason(r, state.lang))}</span>`)
        .join("");
      const distLabel = window.RallyI18n.translateDistanceBand(m.distance_band, state.lang);

      const actionBtn = m.in_network
        ? `<button type="button" class="btn-secondary is-connected" disabled>${dict.inNetwork}</button>`
        : `<button type="button" class="btn-secondary js-connect-btn" data-buddy-id="${escapeHtml(m.candidate_id)}" data-buddy-name="${escapeHtml(m.display_name)}">${dict.connectBuddy}</button>`;

      return `
        <article class="match-card" id="match-card-${escapeHtml(m.candidate_id)}">
          <div class="score-dial" aria-label="Compatibility score ${m.score} out of 100">
            <strong>${m.score}</strong>
            <span>${dict.matchDialLabel}</span>
          </div>
          <div class="match-body">
            <h3>
              ${escapeHtml(m.display_name)}
              <span class="distance-badge">${distLabel}</span>
            </h3>
            <p class="match-subline">
              ${dict.tierWord} ${m.skill_level} · ${dict.days[m.day_of_week] || dict.days.monday} · ${dict.windowWord} ${escapeHtml(m.window)} (${dict.overlapShort(m.overlap_minutes)}) · ${escapeHtml(venueInfo)}${formatBadge}${planBadge}
            </p>
            <div class="reason-tags">${reasonsHtml}</div>
            <p class="match-safety-note" role="note">
              First meetup? Meet at the facility's public check-in desk.
            </p>
          </div>
          <div>${actionBtn}</div>
        </article>
      `;
    })
    .join("");
}

function renderVenues() {
  const dict = t();
  const grid = document.getElementById("venues-grid");
  const filterBtn = document.getElementById("btn-show-all-venues");
  const sportLabel = sportDisplayName(state.activeSport);

  const visible = state.filterVenuesBySport
    ? state.venues.filter((v) => v.supported_sports.includes(state.activeSport))
    : state.venues;

  document.getElementById("venues-section-heading").textContent = state.filterVenuesBySport
    ? dict.liveSportVenuesHeading(sportLabel)
    : dict.allVenuesHeading;
  filterBtn.textContent = state.filterVenuesBySport
    ? dict.showAllVenuesBtn(state.venues.length)
    : dict.filterBySportBtn(sportLabel);

  grid.innerHTML = visible
    .map((v) => {
      const clampedPct = Math.min(100, Math.max(0, v.utilization_pct));
      const isCheckedInHere = state.activeCheckin && state.activeCheckin.venue_id === v.id;
      const amenitiesHtml = v.amenities
        .slice(0, 3)
        .map((a) => `<span class="amenity-chip">${a}</span>`)
        .join("");
      const hoursHtml = Object.entries(v.operating_hours || {})
        .map(([day, hours]) => `<div>${dict.days[day] || day}: ${hours || dict.hoursClosed}</div>`)
        .join("");
      const estimateLabel = v.hours_is_estimate ? ` — ${dict.hoursEstimated}` : "";

      const actionHtml = isCheckedInHere
        ? `<button type="button" class="btn-clay js-checkout-btn" id="btn-checkout-${v.id}" data-checkin-id="${state.activeCheckin.id}">${dict.checkOutNow}</button>`
        : `<button type="button" class="btn-secondary js-checkin-btn" id="btn-checkin-${v.id}" data-venue-id="${v.id}">${dict.checkInHere}</button>`;

      return `
        <article class="venue-card" id="venue-card-${v.id}">
          <div>
            <div class="venue-top">
              <div>
                <h3>${v.name}</h3>
                <div class="venue-area">${v.area} · ${dict.supportsLabel} ${v.supported_sports.map(sportDisplayName).join(", ")}</div>
              </div>
              <span class="status-badge status-${v.status}">${statusDisplayName(v.status)}</span>
            </div>

            <div class="meter-block" style="margin-top: 0.85rem;">
              <div class="meter-labels">
                <span>${dict.activeAthletes(v.active_count, v.capacity)}</span>
                <span>${dict.capacityPct(v.utilization_pct)}</span>
              </div>
              <div class="meter-track">
                <div class="meter-fill status-${v.status}" style="width: ${clampedPct}%;"></div>
              </div>
            </div>

            <div class="amenity-row" style="margin-top: 0.8rem;">${amenitiesHtml}</div>
            <details class="venue-hours">
              <summary>${dict.facilityHours}${estimateLabel}</summary>
              <div>${hoursHtml}</div>
            </details>
          </div>

          <div class="venue-footer">
            <span class="ttl-note">${dict.ttlNote}</span>
            ${actionHtml}
          </div>
        </article>
      `;
    })
    .join("");
}

function renderSessions() {
  const dict = t();
  const listEl = document.getElementById("team-sessions-list");
  const filtered = state.sessions.filter((s) => s.sport === state.activeSport);
  const items = filtered.length ? filtered : state.sessions;

  listEl.innerHTML = items
    .map((s) => {
      const filled = s.participant_ids.length;
      const openSpots = Math.max(0, s.max_players - filled);
      const joined = s.participant_ids.includes(currentUserId);

      let ctaBtn = "";
      if (joined) {
        ctaBtn = `<button type="button" class="btn-secondary js-leave-session" data-session-id="${s.id}">${dict.leaveRoster}</button>`;
      } else if (openSpots === 0) {
        ctaBtn = `<button type="button" class="btn-secondary" disabled>${dict.rosterFull}</button>`;
      } else {
        ctaBtn = `<button type="button" class="btn-primary js-join-session" data-session-id="${s.id}">${dict.joinSquad}</button>`;
      }

      return `
        <article class="session-card" id="session-card-${s.id}">
          <div class="session-card-head">
            <div>
              <h3>${escapeHtml(s.title)}</h3>
              <div class="session-meta">
                ${sportDisplayName(s.sport)} (${escapeHtml(formatSlug(s.format))}) · ${s.venue_name} · ${dict.days[s.day_of_week] || dict.days.monday} · ${escapeHtml(s.window)} · ${dict.tierWord} ${s.skill_min}–${s.skill_max}
              </div>
            </div>
            <span class="spots-pill ${openSpots === 0 ? "is-full" : ""}">
              ${dict.playersOpenPill(filled, s.max_players, openSpots)}
            </span>
          </div>
          ${s.notes ? `<p class="session-notes">${escapeHtml(s.notes)}</p>` : ""}
          <div class="session-roster">
            <span class="roster-names">${dict.rosterPrefix}: ${escapeHtml(s.participant_names.join(", "))}</span>
            ${ctaBtn}
          </div>
        </article>
      `;
    })
    .join("");
}

function renderNetwork() {
  const dict = t();
  const netEl = document.getElementById("buddy-network-list");
  if (!state.connections.length) {
    netEl.innerHTML = `<div class="empty-state">${dict.emptyNetwork}</div>`;
    return;
  }

  netEl.innerHTML = state.connections
    .map((u) => {
      const sportsList = u.preferences.map((p) => sportDisplayName(p.sport)).join(", ");
      return `
        <div class="buddy-row">
          <div class="avatar-circle" style="width: 34px; height: 34px; font-size: 0.8rem;">
            ${escapeHtml(initialsFromName(u.display_name))}
          </div>
          <div class="buddy-row-info">
            <strong>${escapeHtml(u.display_name)}</strong>
            <span>${escapeHtml([u.home_area, sportsList].filter(Boolean).join(" · "))}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

/* --- In-App Assistant Chatbot Rendering & Actions --- */

function toggleChatPanel(forceState) {
  state.chatOpen = typeof forceState === "boolean" ? forceState : !state.chatOpen;
  const panel = document.getElementById("chatbot-panel");
  const toggleBtn = document.getElementById("chatbot-toggle-btn");
  panel.hidden = !state.chatOpen;
  toggleBtn.setAttribute("aria-expanded", String(state.chatOpen));
  if (state.chatOpen) {
    document.getElementById("chatbot-input").focus();
  }
}

function escapeHtml(raw) {
  const div = document.createElement("div");
  div.textContent = raw;
  return div.innerHTML.replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function renderChatMessages() {
  const box = document.getElementById("chatbot-messages");
  box.innerHTML = state.chatHistory
    .map((entry) => {
      const cls = entry.role === "user" ? "chat-msg chat-msg-user" : "chat-msg chat-msg-bot";
      const actionsHtml =
        entry.actions && entry.actions.length
          ? `<div class="chat-actions-row">${entry.actions
              .map(
                (act) =>
                  `<button type="button" class="chat-action-chip js-chat-nav" data-target-tab="${escapeHtml(
                    act.target_tab
                  )}" data-sport="${escapeHtml(act.sport || "")}">${escapeHtml(act.label)} &rarr;</button>`
              )
              .join("")}</div>`
          : "";
      return `<div class="${cls}">${escapeHtml(entry.text)}${actionsHtml}</div>`;
    })
    .join("");
  box.scrollTop = box.scrollHeight;
}

function renderChatSuggestions(prompts) {
  const bar = document.getElementById("chatbot-suggestions");
  const list = prompts && prompts.length ? prompts : t().chatQuickPrompts;
  bar.innerHTML = list
    .map(
      (p) =>
        `<button type="button" class="chat-prompt-pill js-chat-prompt" data-prompt="${escapeHtml(
          p
        )}">${escapeHtml(p)}</button>`
    )
    .join("");
}

async function sendChatMessage(messageText) {
  const trimmed = (messageText || "").trim();
  if (!trimmed) return;

  state.chatHistory.push({ role: "user", text: trimmed });
  renderChatMessages();

  try {
    const res = await apiFetch("/chat", {
      method: "POST",
      body: JSON.stringify({
        message: trimmed,
        language: state.lang,
        user_id: currentUserId,
        active_sport: state.activeSport,
      }),
    });

    state.chatHistory.push({
      role: "bot",
      text: res.reply,
      actions: res.suggested_actions || [],
    });
    renderChatMessages();
    if (res.follow_up_prompts && res.follow_up_prompts.length) {
      renderChatSuggestions(res.follow_up_prompts);
    }
  } catch (err) {
    state.chatHistory.push({
      role: "bot",
      text: `Error: ${err.message}`,
      actions: [],
    });
    renderChatMessages();
  }
}

/* --- Interactive Actions --- */

async function runMatchSearch(savePreference = true) {
  const sport = document.getElementById("input-sport").value;
  const schedule = readSchedule("input");
  if (!schedule) return;
  const { venueId, dayOfWeek, windowStr } = schedule;
  const format = document.getElementById("input-format").value || null;
  const trainingPlan = document.getElementById("input-training-plan").value || null;

  try {
    if (savePreference && state.currentUser) {
      const updatedPrefs = (state.currentUser.preferences || []).filter((p) => p.sport !== sport);
      updatedPrefs.unshift({
        sport,
        skill_level: state.selectedSkill,
        format,
        training_plan: trainingPlan,
        window: windowStr,
        day_of_week: dayOfWeek,
        preferred_venue_id: venueId,
      });

      state.currentUser = await apiFetch(`/users/${currentUserId}/preferences`, {
        method: "PATCH",
        body: JSON.stringify({ preferences: updatedPrefs }),
      });
    }

    state.matches = await apiFetch("/matches/discover", {
      method: "POST",
      body: JSON.stringify({
        requester_id: currentUserId,
        sport,
        skill_level: state.selectedSkill,
        window: windowStr,
        day_of_week: dayOfWeek,
        venue_id: venueId,
        format,
        training_plan: trainingPlan,
      }),
    });

    renderMatches();
    if (savePreference) {
      showToast(t().toastPrefSaved(state.matches.length), "success");
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

let occupancyGeneration = 0;
let expiryTimer;

function setActiveCheckin(visit) {
  clearTimeout(expiryTimer);
  state.activeCheckin = visit;
  if (!visit) return;
  const remaining = Date.parse(visit.expires_at) - Date.now();
  if (!Number.isFinite(remaining) || remaining <= 0) {
    state.activeCheckin = null;
    return;
  }
  expiryTimer = setTimeout(() => {
    state.activeCheckin = null;
    renderVenues();
    refreshVisibleOccupancy();
  }, remaining);
}

async function refreshOccupancy() {
  const generation = ++occupancyGeneration;
  const [venues, visit] = await Promise.all([
    apiFetch("/venues"),
    apiFetch(`/users/${currentUserId}/active-checkin`),
  ]);
  // Discard stale reads if a newer check-in or checkout finished first.
  if (generation !== occupancyGeneration) return;
  state.venues = venues;
  setActiveCheckin(visit);
  renderVenues();
}

function refreshVisibleOccupancy() {
  if (!state.currentUser || document.hidden) return;
  refreshOccupancy().catch((err) => showToast(err.message, "error"));
}

async function handleToggleConsent(enabled) {
  try {
    state.currentUser = await apiFetch(`/users/${currentUserId}/preferences`, {
      method: "PATCH",
      body: JSON.stringify({ location_sharing_enabled: enabled }),
    });
    renderConsentToggle();
    if (!enabled) {
      setActiveCheckin(null);
      await refreshOccupancy();
    }
    showToast(enabled ? t().toastConsentOn : t().toastConsentOff, "success");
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
        user_id: currentUserId,
        sport: checkinSport,
      }),
    });
    setActiveCheckin(res);
    await refreshOccupancy();
    showToast(t().toastCheckedIn, "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleCheckOut(checkinId) {
  try {
    await apiFetch(`/checkins/${checkinId}`, { method: "DELETE" });
    setActiveCheckin(null);
    await refreshOccupancy();
    showToast(t().toastCheckedOut, "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleConnectBuddy(buddyId, buddyName) {
  try {
    await apiFetch("/connections", {
      method: "POST",
      body: JSON.stringify({ user_id: currentUserId, buddy_id: buddyId }),
    });
    state.connections = await apiFetch(`/users/${currentUserId}/connections`);
    state.matches = state.matches.map((m) =>
      m.candidate_id === buddyId ? { ...m, in_network: true } : m
    );
    renderUserHeader();
    renderMatches();
    renderNetwork();
    showToast(t().toastConnected(buddyName), "success");
  } catch (err) {
    showToast(err.message, "error");
  }
}

/* --- Event Wiring --- */

function switchTab(tabName) {
  state.activeTab = tabName;
  if (tabName === "occupancy") refreshVisibleOccupancy();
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
  document.addEventListener("visibilitychange", refreshVisibleOccupancy);
  setInterval(() => {
    if (state.activeTab === "occupancy") refreshVisibleOccupancy();
  }, 30000);
  document.getElementById("toast-close-btn").addEventListener("click", hideToast);

  document.getElementById("continue-as-guest").addEventListener("click", () => openProfile(null));
  window.addEventListener("rally-auth-state", () => {
    if (state.authGuestMode) return;
    if (account && window.RALLY_AUTH_STATE !== account) {
      // Destroy the previous profile's DOM, pending requests and timers on sign-out or account switch.
      document.getElementById("app-shell").hidden = true;
      document.getElementById("chatbot-widget").hidden = true;
      window.location.reload();
    } else if (!account && window.RALLY_AUTH_STATE) {
      openProfile(window.RALLY_AUTH_STATE);
    }
  });

  // Language switcher buttons (EN / 中文 / ES)
  document.getElementById("lang-switcher").addEventListener("click", (e) => {
    const btn = e.target.closest(".lang-btn");
    if (btn && btn.dataset.lang) {
      setLanguage(btn.dataset.lang);
    }
  });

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
    syncHostSport(e.target.value);
  });

  ["input-venue", "input-day-of-week", "input-start-time", "input-end-time"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => updateHoursHint("input"));
  });
  ["host-venue", "host-day-of-week", "host-start", "host-end"].forEach((id) => {
    document.getElementById(id).addEventListener("change", () => updateHoursHint("host"));
  });

  hostForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const schedule = readSchedule("host");
    if (!schedule) return;
    const { venueId, dayOfWeek, windowStr } = schedule;
    try {
      const published = await apiFetch("/sessions", {
        method: "POST",
        body: JSON.stringify({
          title: document.getElementById("host-title").value.trim(),
          sport: document.getElementById("host-sport").value,
          venue_id: venueId,
          format: document.getElementById("host-format").value.trim(),
          max_players: Number(document.getElementById("host-max-players").value),
          window: windowStr,
          day_of_week: dayOfWeek,
          host_user_id: currentUserId,
          notes: document.getElementById("host-notes").value.trim(),
        }),
      });
      hostForm.reset();
      hostForm.hidden = true;
      state.sessions.unshift(published);
      if (state.activeSport === published.sport) {
        syncHostSport(published.sport);
      } else {
        syncFormWithSport(published.sport);
        renderVenues();
        await runMatchSearch(false);
      }
      renderSessions();
      showToast(t().toastSessionPublished, "success");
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
          body: JSON.stringify({ user_id: currentUserId }),
        });
        state.sessions = await apiFetch("/sessions");
        renderSessions();
        showToast(t().toastJoinedSquad, "success");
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
          body: JSON.stringify({ user_id: currentUserId }),
        });
        state.sessions = await apiFetch("/sessions");
        renderSessions();
        showToast(t().toastLeftSquad, "info");
      } catch (err) {
        showToast(err.message, "error");
      }
    }
  });

  // Chatbot widget events
  document.getElementById("chatbot-toggle-btn").addEventListener("click", () => toggleChatPanel());
  document.getElementById("chatbot-close-btn").addEventListener("click", () => toggleChatPanel(false));

  document.getElementById("chatbot-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("chatbot-input");
    const msg = input.value;
    input.value = "";
    await sendChatMessage(msg);
  });

  document.getElementById("chatbot-suggestions").addEventListener("click", async (e) => {
    const pill = e.target.closest(".js-chat-prompt");
    if (pill && pill.dataset.prompt) {
      await sendChatMessage(pill.dataset.prompt);
    }
  });

  document.getElementById("chatbot-messages").addEventListener("click", async (e) => {
    const navChip = e.target.closest(".js-chat-nav");
    if (!navChip) return;
    const targetTab = navChip.dataset.targetTab;
    const targetSport = navChip.dataset.sport;
    if (targetSport && ["basketball", "golf", "pickleball", "workout"].includes(targetSport)) {
      syncFormWithSport(targetSport);
      renderVenues();
      renderSessions();
      await runMatchSearch(false);
    }
    if (targetTab) {
      switchTab(targetTab);
    }
  });
}

document.addEventListener("DOMContentLoaded", bootstrap);
