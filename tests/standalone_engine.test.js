const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");

const source = readFileSync(join(__dirname, "../src/web/standalone_engine.js"), "utf8");
const activePath = "/users/u_me/active-checkin";
const preferencesPath = "/users/u_me/preferences";
const checkin = { user_id: "u_me", venue_id: "golf_03", sport: "golf" };

// Give every case a fresh guest tab and deterministic time without changing the host clock.
function guestTab() {
  let now = Date.parse("2026-12-07T17:00:00Z");
  const window = {};
  class Clock extends Date {
    static now() { return now; }
  }
  runInNewContext(source, { window, Date: Clock });
  const request = (path, method, body) =>
    window.RallyStandaloneEngine.handleRequest(path, { method, body: JSON.stringify(body) });
  return {
    request,
    advance: (ms) => { now += ms; },
    count: async (id) => (await request("/venues")).find((v) => v.id === id).active_count,
    share: (enabled) => request(preferencesPath, "PATCH", { location_sharing_enabled: enabled }),
  };
}

test("check-ins expire exactly 90 minutes after opt-in and return no identity or history", async () => {
  const { request, count, advance, share } = guestTab();
  assert.equal(await request(activePath), null);
  await assert.rejects(request("/checkins", "POST", checkin), /sharing is disabled/);
  await share(true);
  const result = await request("/checkins", "POST", checkin);
  assert.deepEqual(Object.keys(result).sort(), [
    "active", "activity_plan", "checked_in_at", "checked_out_at", "expires_at", "id", "sport", "venue_id",
  ]);
  assert.equal(result.checked_in_at, "2026-12-07T17:00:00.000Z");
  assert.equal(result.expires_at, "2026-12-07T18:30:00.000Z");
  assert.equal(result.checked_out_at, null);
  advance(90 * 60 * 1000 - 1);
  assert.equal((await request(activePath)).id, result.id);
  assert.equal(await count(checkin.venue_id), 1);
  advance(1);
  assert.equal(await count(checkin.venue_id), 0);
  assert.equal(await request(activePath), null);
});

test("turning sharing off ends the active check-in immediately, even after opting back in", async () => {
  const { request, count, share } = guestTab();
  await share(true);
  await request("/checkins", "POST", checkin);
  await share(false);
  assert.equal(await count(checkin.venue_id), 0);
  await share(true);
  assert.equal(await request(activePath), null);
});

test("changing venues replaces only this user's check-in, and manual checkout ends it", async () => {
  const { request, count, share } = guestTab();
  await share(true);
  const first = await request("/checkins", "POST", checkin);
  await request("/checkins", "POST", { ...checkin, user_id: "u_marcus" });
  const second = await request("/checkins", "POST", { ...checkin, venue_id: "golf_04" });
  assert.notEqual(first.id, second.id);
  assert.equal(await count(checkin.venue_id), 1);
  assert.equal(await count("golf_04"), 1);
  const ended = await request("/checkins/" + second.id, "DELETE");
  assert.equal(ended.active, false);
  assert.equal(ended.checked_out_at, second.checked_in_at);
  assert.equal(await count("golf_04"), 0);
  assert.equal(await request(activePath), null);
  assert.equal(await count(checkin.venue_id), 1);
});

test("failed updates cannot enable sharing or remove an existing check-in", async () => {
  const { request } = guestTab();
  await assert.rejects(request(preferencesPath, "PATCH", {
    location_sharing_enabled: true,
    preferences: [{ sport: "golf", preferred_venue_id: "golf_03", window: "04:00-07:00" }],
  }));
  assert.equal((await request("/users/u_me")).location_sharing_enabled, false);
  const first = await request("/checkins", "POST", { ...checkin, consent_location_sharing: true });
  await assert.rejects(request("/checkins", "POST", { ...checkin, sport: "workout" }));
  await assert.rejects(request("/checkins", "POST", { ...checkin, consent_location_sharing: false }));
  assert.equal((await request(activePath)).id, first.id);
});

test("discovery chooses the longer availability on equal scores, regardless of preference order", async () => {
  const { request } = guestTab();
  const player = { sport: "basketball", skill_level: 3, preferred_venue_id: "court_01" };
  const preferences = ["11:00-14:00", "11:00-16:00"].map((window) => ({ ...player, window }));
  for (const order of [preferences, [...preferences].reverse()]) {
    await request("/users/u_marcus/preferences", "PATCH", { preferences: order });
    const cards = await request("/matches/discover", "POST", {
      requester_id: "u_me", sport: "basketball", skill_level: 3, venue_id: "court_01", window: "11:00-16:00",
    });
    assert.equal(cards.find((card) => card.candidate_id === "u_marcus").overlap_minutes, 300);
  }
});

test("midnight closing is valid, malformed or inverted windows and incompatible sport are rejected", async () => {
  const { request } = guestTab();
  const req = { requester_id: "u_me", sport: "workout", skill_level: 3, venue_id: "gym_03", window: "23:00-24:00" };
  await request("/matches/discover", "POST", req);
  for (const window of ["23:00-00:00", "23:00-23:00", "24:00-24:01", "09:65-11:30", "bad-time"]) {
    await assert.rejects(request("/matches/discover", "POST", { ...req, window }));
  }
  await assert.rejects(request("/matches/discover", "POST", { ...req, sport: "golf" }));
  await assert.rejects(request(preferencesPath, "PATCH", {
    preferences: [{ sport: "workout", skill_level: 3, preferred_venue_id: null, window: "19:00-15:00" }],
  }));
});

test("team sessions accept normalized sport-specific formats or open", async () => {
  const { request } = guestTab();
  const session = {
    title: "Afternoon golf", sport: "golf", venue_id: "golf_01", window: "13:00-15:00", host_user_id: "u_me",
  };
  await assert.rejects(request("/sessions", "POST", { ...session, format: "5v5" }));
  const golf = await request("/sessions", "POST", { ...session, format: " 9-HOLE " });
  assert.equal(golf.format, "9-hole");
  await request("/sessions", "POST", { ...session, format: "open" });
});
