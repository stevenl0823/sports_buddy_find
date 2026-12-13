/* ==========================================================================
   Rally & Rep — Client-Side Parity Engine for Static Hosting (GitHub Pages)
   Mirrors FastAPI schemas, 90-min occupancy decay, 0-100 deterministic
   partner matcher, team runs, buddy network, and trilingual chatbot when
   hosted statically on *.github.io without a Python backend process.
   ========================================================================== */

(function () {
  const SPORT_CATALOG = {
    basketball: {
      label: "Basketball",
      formats: ["5v5", "3v3", "2v2", "1v1", "shootaround"],
      training_plans: [
        "full_court_run",
        "half_court_pickup",
        "shooting_drills",
        "ball_handling",
        "competitive_scrimmage",
      ],
      default_team_size: 10,
    },
    golf: {
      label: "Golf",
      formats: ["18-hole", "9-hole", "driving_range", "scramble_foursome"],
      training_plans: [
        "casual_round",
        "low_handicap_pace",
        "short_game_chipping",
        "long_iron_range",
        "twilight_nine",
      ],
      default_team_size: 4,
    },
    pickleball: {
      label: "Pickleball",
      formats: ["doubles", "mixed_doubles", "singles", "open_play"],
      training_plans: [
        "kitchen_dinking_drills",
        "third_shot_drop",
        "king_of_the_court",
        "social_rally",
        "tournament_prep",
      ],
      default_team_size: 4,
    },
    workout: {
      label: "Workout",
      formats: [
        "strength_pair",
        "hypertrophy_split",
        "hiit_circuit",
        "powerlifting_spotter",
        "cardio_pace",
      ],
      training_plans: [
        "chest_triceps",
        "back_biceps",
        "leg_day",
        "shoulders_arms",
        "full_body",
        "hiit_core",
      ],
      default_team_size: 2,
    },
  };

  const weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];
  const allWeekHours = Object.fromEntries(weekdays.map((day) => [day, "06:00-20:00"]));
  const gymHours = Object.fromEntries(
    weekdays.map((day) => [day, ["saturday", "sunday"].includes(day) ? "06:00-20:00" : "05:00-22:00"])
  );
  const uomHours = {
    monday: "05:30-22:00",
    tuesday: "05:30-22:00",
    wednesday: "05:30-22:00",
    thursday: "05:30-22:00",
    friday: "05:30-20:00",
    saturday: "09:00-18:00",
    sunday: "13:00-18:00",
  };
  const lifeTimeHours = {
    monday: "04:00-24:00",
    tuesday: "04:00-24:00",
    wednesday: "04:00-24:00",
    thursday: "04:00-24:00",
    friday: "04:00-22:00",
    saturday: "05:00-22:00",
    sunday: "05:00-22:00",
  };
  const crunchHours = {
    monday: "05:00-24:00",
    tuesday: "00:00-24:00",
    wednesday: "00:00-24:00",
    thursday: "00:00-24:00",
    friday: "00:00-23:00",
    saturday: "07:00-21:00",
    sunday: "07:00-21:00",
  };
  const allDayHours = Object.fromEntries(weekdays.map((day) => [day, "00:00-24:00"]));
  function makeVenue(id, name, venue_type, supported_sports, area, capacity, lat, lng, operating_hours, hours_is_estimate = true, base_active = 0) {
    return {
      id, name, venue_type, supported_sports, area, capacity, lat, lng, operating_hours,
      hours_is_estimate, base_active,
      amenities: ["Public facility", "Check current schedule before visiting"],
    };
  }

  const CHECKIN_TTL_MS = 90 * 60 * 1000;
  let checkinSequence = 0;
  const db = {
    venues: [
      makeVenue("court_01", "R. Brad Martin Student Wellness Center", "basketball_court", ["basketball"], "University District", 20, 35.1186, -89.938, uomHours, true, 11),
      makeVenue("court_02", "Overton Park Basketball Courts", "basketball_court", ["basketball"], "Midtown", 16, 35.1353, -89.9946, allWeekHours, true, 4),
      makeVenue("golf_01", "Overton Park 9", "golf_course", ["golf"], "Midtown", 36, 35.1353, -89.9946, allWeekHours, true, 16),
      makeVenue("golf_02", "Galloway Golf Course", "golf_course", ["golf"], "East Memphis", 20, 35.1375, -89.8705, allWeekHours, true, 5),
      makeVenue("golf_03", "The Links at Audubon", "golf_course", ["golf"], "East Memphis", 24, 35.103, -89.871, allWeekHours),
      makeVenue("golf_04", "Wedgewood Golf Club", "golf_course", ["golf"], "Olive Branch", 36, 34.95544, -89.89699, allWeekHours),
      makeVenue("golf_05", "Brownstone Country Club and Resort", "golf_course", ["golf"], "Marion", 36, 35.19672, -90.20498, allWeekHours),
      makeVenue("golf_06", "Southaven Golf Center", "golf_course", ["golf"], "Southaven", 20, 34.99042, -89.97395, allWeekHours),
      makeVenue("golf_07", "Orgill Golf Course", "golf_course", ["golf"], "Millington", 24, 35.33166, -89.89458, allWeekHours),
      makeVenue("golf_08", "Timber Truss Golf Course", "golf_course", ["golf"], "Olive Branch", 36, 34.98118, -89.82318, allWeekHours),
      makeVenue("golf_09", "Lakeland Golf Club", "golf_course", ["golf"], "Lakeland", 24, 35.21497, -89.74649, allWeekHours),
      makeVenue("golf_10", "Forest Hill Golf Course", "golf_course", ["golf"], "Drummonds", 24, 35.4674, -89.95634, allWeekHours),
      makeVenue("pb_01", "University of Memphis Sports Complex Pickleball Courts", "pickleball_court", ["pickleball"], "University District", 16, 35.1145, -89.936, uomHours),
      makeVenue("pb_02", "Memphis Neighborhood Pickleball Courts", "pickleball_court", ["pickleball"], "Memphis", 12, 35.1495, -90.049, allWeekHours),
      makeVenue("gym_01", "R. Brad Martin Student Wellness Center", "workout_gym", ["workout"], "University District", 24, 35.1186, -89.938, uomHours, true, 20),
      makeVenue("gym_02", "University of Memphis Sports Complex", "multi_sport", ["workout", "basketball", "pickleball"], "University District", 25, 35.1145, -89.936, uomHours, true, 6),
      makeVenue("gym_03", "Life Time Collierville", "workout_gym", ["workout"], "Collierville", 40, 35.0544438, -89.7308349, lifeTimeHours, false),
      makeVenue("gym_04", "Crunch Fitness - White Station", "workout_gym", ["workout"], "East Memphis", 30, 35.105, -89.888, crunchHours, false),
      makeVenue("gym_05", "Planet Fitness - Memphis Summer Ave", "workout_gym", ["workout"], "Summer Ave", 24, 35.1495772, -89.9045018, gymHours),
      makeVenue("gym_06", "Planet Fitness - Memphis Midtown", "workout_gym", ["workout"], "Midtown", 24, 35.142372, -90.0061508, gymHours),
      makeVenue("gym_07", "Planet Fitness - Memphis Village Plaza", "workout_gym", ["workout"], "South Memphis", 24, 35.0613029, -89.9083167, gymHours),
      makeVenue("gym_08", "Planet Fitness - Bartlett", "workout_gym", ["workout"], "Bartlett", 24, 35.2053025, -89.8718618, gymHours),
      makeVenue("gym_09", "Planet Fitness - Memphis Whitehaven", "workout_gym", ["workout"], "Whitehaven", 24, 35.036375, -90.023929, gymHours),
      makeVenue("gym_10", "Planet Fitness - Germantown", "workout_gym", ["workout"], "Germantown", 24, 35.094288, -89.80381, gymHours, false),
      makeVenue("gym_11", "Planet Fitness - Memphis Winchester Rd", "workout_gym", ["workout"], "Winchester Rd", 24, 35.0510318, -89.8264846, gymHours),
      makeVenue("gym_12", "Planet Fitness - Cordova", "workout_gym", ["workout"], "Cordova", 24, 35.1763342, -89.7914507, gymHours),
      makeVenue("gym_13", "Planet Fitness - Olive Branch", "workout_gym", ["workout"], "Olive Branch", 24, 34.9614584, -89.8971859, gymHours),
      makeVenue("gym_14", "Planet Fitness - Horn Lake", "workout_gym", ["workout"], "Horn Lake", 24, 34.9614596, -90.0452904, gymHours),
      makeVenue("gym_15", "Planet Fitness - Millington", "workout_gym", ["workout"], "Millington", 24, 35.3521036, -89.9009098, gymHours),
      makeVenue("gym_16", "ATC Fitness - Arlington", "workout_gym", ["workout"], "Arlington", 24, 35.2915602, -89.6728784, allDayHours, false),
      makeVenue("gym_17", "ATC Fitness - Bartlett", "workout_gym", ["workout"], "Bartlett", 24, 35.2073597, -89.8418697, allDayHours, false),
      makeVenue("gym_18", "ATC Fitness - Collierville", "workout_gym", ["workout"], "Collierville", 24, 35.0490135, -89.6956398, allDayHours, false),
      makeVenue("gym_19", "ATC Fitness - Cordova", "workout_gym", ["workout"], "Cordova", 24, 35.1528149, -89.7923068, allDayHours, false),
      makeVenue("gym_20", "ATC Fitness - East Memphis", "workout_gym", ["workout"], "East Memphis", 24, 35.0703356, -89.8442464, allDayHours, false),
      makeVenue("gym_21", "ATC Fitness - Exeter", "workout_gym", ["workout"], "Germantown", 24, 35.0928484, -89.8041029, allDayHours, false),
      makeVenue("gym_22", "ATC Fitness - Forest Hill", "workout_gym", ["workout"], "Germantown", 24, 35.0656756, -89.7581623, allDayHours, false),
    ],
    users: {
      u_me: {
        id: "u_me",
        display_name: "Jordan Chen",
        bio: "Evening hooper, weekend golfer, and PPL lifter.",
        home_area: "Midtown",
        location_sharing_enabled: false,
        network_user_ids: ["u_marcus", "u_elena"],
        preferences: [
          { sport: "basketball", skill_level: 3, format: "5v5", training_plan: "full_court_run", window: "18:00-20:00", preferred_venue_id: "court_01" },
          { sport: "workout", skill_level: 3, format: "hypertrophy_split", training_plan: "leg_day", window: "17:30-19:00", preferred_venue_id: "gym_01" },
          { sport: "pickleball", skill_level: 3, format: "doubles", training_plan: "kitchen_dinking_drills", window: "09:00-11:00", preferred_venue_id: "pb_01" },
          { sport: "golf", skill_level: 2, format: "9-hole", training_plan: "twilight_nine", window: "15:30-18:00", preferred_venue_id: "golf_02" },
        ],
      },
      u_marcus: {
        id: "u_marcus",
        display_name: "Marcus Vance",
        bio: "Point guard who loves uptempo 5v5 full-court runs.",
        home_area: "Midtown",
        location_sharing_enabled: true,
        network_user_ids: ["u_me"],
        preferences: [
          { sport: "basketball", skill_level: 4, format: "5v5", training_plan: "full_court_run", window: "18:30-20:30", preferred_venue_id: "court_01" },
          { sport: "workout", skill_level: 4, format: "strength_pair", training_plan: "chest_triceps", window: "17:00-18:30", preferred_venue_id: "gym_01" },
        ],
      },
      u_devon: {
        id: "u_devon",
        display_name: "Devon Brooks",
        bio: "Wing defender; always down for 5v5 after work.",
        home_area: "Westside",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "basketball", skill_level: 3, format: "5v5", training_plan: "full_court_run", window: "18:00-20:00", preferred_venue_id: "court_01" },
        ],
      },
      u_kyle: {
        id: "u_kyle",
        display_name: "Kyle Nakamura",
        bio: "3-point shooter working on half-court 3v3.",
        home_area: "Westside",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "basketball", skill_level: 2, format: "3v3", training_plan: "half_court_pickup", window: "17:30-19:30", preferred_venue_id: "court_02" },
        ],
      },
      u_elena: {
        id: "u_elena",
        display_name: "Elena Rostova",
        bio: "Consistent PPL lifter looking for a squat spotter.",
        home_area: "Midtown",
        location_sharing_enabled: true,
        network_user_ids: ["u_me"],
        preferences: [
          { sport: "workout", skill_level: 3, format: "hypertrophy_split", training_plan: "leg_day", window: "17:30-19:00", preferred_venue_id: "gym_01" },
          { sport: "pickleball", skill_level: 3, format: "doubles", training_plan: "social_rally", window: "09:30-11:30", preferred_venue_id: "pb_01" },
        ],
      },
      u_samir: {
        id: "u_samir",
        display_name: "Samir Patel",
        bio: "Bench hypertrophy sessions + Saturday pickleball.",
        home_area: "East Memphis",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "workout", skill_level: 3, format: "hypertrophy_split", training_plan: "chest_triceps", window: "18:00-19:30", preferred_venue_id: "gym_01" },
          { sport: "pickleball", skill_level: 4, format: "doubles", training_plan: "kitchen_dinking_drills", window: "09:00-11:00", preferred_venue_id: "pb_01" },
        ],
      },
      u_tessa: {
        id: "u_tessa",
        display_name: "Tessa Lindqvist",
        bio: "Functional HIIT circuits + mixed doubles pickleball.",
        home_area: "East Memphis",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "workout", skill_level: 4, format: "hiit_circuit", training_plan: "hiit_core", window: "17:00-18:30", preferred_venue_id: "gym_03" },
          { sport: "pickleball", skill_level: 3, format: "mixed_doubles", training_plan: "third_shot_drop", window: "09:30-11:30", preferred_venue_id: "pb_02" },
        ],
      },
      u_liam: {
        id: "u_liam",
        display_name: "Liam O'Connor",
        bio: "12-handicap walker; brisk pace for 18 or twilight 9.",
        home_area: "Midtown",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "golf", skill_level: 3, format: "18-hole", training_plan: "casual_round", window: "08:00-12:00", preferred_venue_id: "golf_01" },
          { sport: "golf", skill_level: 3, format: "9-hole", training_plan: "twilight_nine", window: "15:30-18:00", preferred_venue_id: "golf_02" },
        ],
      },
      u_grace: {
        id: "u_grace",
        display_name: "Grace Kim",
        bio: "Working on wedge distance control and relaxed 9-hole rounds.",
        home_area: "Bartlett",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "golf", skill_level: 2, format: "9-hole", training_plan: "twilight_nine", window: "15:00-17:30", preferred_venue_id: "golf_02" },
        ],
      },
      u_noah: {
        id: "u_noah",
        display_name: "Noah Alvarez",
        bio: "Low-handicap golfer & tournament 4.0 pickleball player.",
        home_area: "Midtown",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "golf", skill_level: 5, format: "18-hole", training_plan: "low_handicap_pace", window: "07:30-11:30", preferred_venue_id: "golf_01" },
          { sport: "pickleball", skill_level: 4, format: "doubles", training_plan: "tournament_prep", window: "09:00-11:30", preferred_venue_id: "pb_01" },
        ],
      },
      u_priya: {
        id: "u_priya",
        display_name: "Priya Nair",
        bio: "DUPR 3.5 doubles player focused on kitchen resets.",
        home_area: "University District",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "pickleball", skill_level: 3, format: "doubles", training_plan: "kitchen_dinking_drills", window: "09:00-11:00", preferred_venue_id: "pb_01" },
          { sport: "workout", skill_level: 3, format: "strength_pair", training_plan: "back_biceps", window: "17:30-19:00", preferred_venue_id: "gym_01" },
        ],
      },
    },
    userCheckins: new Map(), // user ID -> one active check-in, scoped to this demo tab
    sessions: [
      {
        id: "ses_bball_01",
        title: "Midtown 5v5 Full-Court Evening Run",
        sport: "basketball",
        format: "5v5",
        venue_id: "court_01",
        venue_name: "R. Brad Martin Student Wellness Center",
        window: "18:00-20:00",
        skill_min: 3,
        skill_max: 4,
        max_players: 10,
        host_user_id: "u_marcus",
        participant_ids: ["u_marcus", "u_devon", "p3", "p4", "p5", "p6", "p7"],
        participant_names: ["Marcus Vance", "Devon Brooks", "Andre T.", "Chris L.", "Malik R.", "Evan S.", "Trey B."],
        notes: "Competitive but friendly full-court 5s. Need 3 more wings/bigs.",
      },
      {
        id: "ses_golf_01",
        title: "Twilight 9-Hole Walking Foursome",
        sport: "golf",
        format: "9-hole",
        venue_id: "golf_02",
        venue_name: "Galloway Golf Course",
        window: "15:30-18:00",
        skill_min: 2,
        skill_max: 4,
        max_players: 4,
        host_user_id: "u_liam",
        participant_ids: ["u_liam", "u_grace"],
        participant_names: ["Liam O'Connor", "Grace Kim"],
        notes: "Relaxed walking pace after 3:30 PM. Two tee-time slots open!",
      },
      {
        id: "ses_pb_01",
        title: "3.0-4.0 Doubles Rotation & Kitchen Drills",
        sport: "pickleball",
        format: "doubles",
        venue_id: "pb_01",
        venue_name: "University of Memphis Sports Complex Pickleball Courts",
        window: "09:00-11:00",
        skill_min: 3,
        skill_max: 4,
        max_players: 4,
        host_user_id: "u_priya",
        participant_ids: ["u_priya", "u_samir", "u_elena"],
        participant_names: ["Priya Nair", "Samir Patel", "Elena Rostova"],
        notes: "20 mins of dinking warmup followed by rotating doubles games.",
      },
      {
        id: "ses_gym_01",
        title: "Heavy Squat & Leg Day Spotter Pair",
        sport: "workout",
        format: "hypertrophy_split",
        venue_id: "gym_01",
        venue_name: "R. Brad Martin Student Wellness Center",
        window: "17:30-19:00",
        skill_min: 2,
        skill_max: 4,
        max_players: 3,
        host_user_id: "u_elena",
        participant_ids: ["u_elena"],
        participant_names: ["Elena Rostova"],
        notes: "Barbell squats, RDLs, and walking lunges on Rack #3. Join to share rack & spot!",
      },
    ],
  };

  function parseMin(hhmm) {
    if (!/^(?:[01]?\d|2[0-3]):[0-5]\d$|^24:00$/.test(hhmm)) {
      throw new Error("Invalid time, expected HH:MM");
    }
    const [h, m] = hhmm.split(":").map(Number);
    return h * 60 + m;
  }

  function parseWin(w) {
    const parts = typeof w === "string" ? w.split("-") : [];
    if (parts.length !== 2) throw new Error("Invalid time window, expected HH:MM-HH:MM");
    const [start, end] = parts.map((part) => parseMin(part.trim()));
    if (start >= end) throw new Error("Start time must be strictly before end time");
    return [start, end];
  }

  function venueForSport(venueId, sport) {
    const venue = db.venues.find((item) => item.id === venueId);
    if (!venue) throw new Error(`Venue '${venueId}' not found`);
    if (sport != null && !venue.supported_sports.includes(sport)) {
      throw new Error(`Venue '${venue.id}' does not support '${sport}'`);
    }
    return venue;
  }

  function validateVenueWindow(venueId, day, window, sport) {
    const [start, end] = parseWin(window);
    if (!venueId) return;
    const venue = venueForSport(venueId, sport);
    const hours = venue.operating_hours?.[day];
    if (!hours) throw new Error(`${venue.name} is closed on ${day}`);
    const [opensAt, closesAt] = parseWin(hours);
    if (start < opensAt || end > closesAt) {
      throw new Error(
        `${venue.name} is open ${hours} on ${day}; availability ${window} must fit within those hours`
      );
    }
    return venue;
  }

  function validatePreferences(preferences) {
    for (const preference of preferences) {
      if (preference.window == null) continue;
      validateVenueWindow(
        preference.preferred_venue_id,
        preference.day_of_week || "monday",
        preference.window,
        preference.sport
      );
    }
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const R = 6371;
    const toRad = (d) => (d * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function venueSnapshot(v) {
    const extra = [...db.userCheckins.values()].filter((c) => c.venue_id === v.id).length;
    const active = v.base_active + extra;
    const pct = (active / v.capacity) * 100;
    const status = pct < 40 ? "QUIET" : pct <= 75 ? "MODERATE" : "PEAK";
    return {
      id: v.id,
      name: v.name,
      venue_type: v.venue_type,
      supported_sports: v.supported_sports,
      area: v.area,
      capacity: v.capacity,
      amenities: v.amenities,
      operating_hours: v.operating_hours,
      hours_is_estimate: v.hours_is_estimate,
      active_count: active,
      utilization_pct: Math.round(pct),
      status,
    };
  }

  function publicUser(u) {
    return {
      id: u.id,
      display_name: u.display_name,
      bio: u.bio,
      home_area: u.home_area,
      location_sharing_enabled: u.location_sharing_enabled,
      preferences: u.preferences.map((preference) => ({
        ...preference,
        day_of_week: preference.day_of_week || "monday",
      })),
      network_count: u.network_user_ids.length,
    };
  }

  function compareMatches(a, b) {
    return b.score - a.score || b.overlap_minutes - a.overlap_minutes ||
      a.candidate_id.localeCompare(b.candidate_id);
  }

  function discoverMatches(req) {
    const [rStart, rEnd] = parseWin(req.window);
    const requestedDay = req.day_of_week || "monday";
    const requester = db.users[req.requester_id];
    const netSet = new Set(requester ? requester.network_user_ids : []);
    const venueMap = Object.fromEntries(db.venues.map((v) => [v.id, v]));
    const skillPtsMap = { 0: 35, 1: 28, 2: 16, 3: 6, 4: 0 };

    const best = {};
    for (const u of Object.values(db.users)) {
      if (u.id === req.requester_id) continue;
      for (const p of u.preferences) {
        if (p.sport !== req.sport || !p.window) continue;
        if ((p.day_of_week || "monday") !== requestedDay) continue;
        const [cStart, cEnd] = parseWin(p.window);
        const overlap = Math.max(0, Math.min(rEnd, cEnd) - Math.max(rStart, cStart));
        if (overlap <= 0) continue;

        const reasons = [];
        let venuePts = 5;
        let band = "Different venue";
        if (req.venue_id && p.preferred_venue_id && req.venue_id === p.preferred_venue_id) {
          venuePts = 25;
          band = "Same venue";
          reasons.push("Same venue");
        } else if (!req.venue_id || !p.preferred_venue_id) {
          venuePts = 12;
          band = "Flexible";
          reasons.push("Flexible venue");
        } else if (venueMap[req.venue_id] && venueMap[p.preferred_venue_id]) {
          const v1 = venueMap[req.venue_id];
          const v2 = venueMap[p.preferred_venue_id];
          const km = haversineKm(v1.lat, v1.lng, v2.lat, v2.lng);
          if (km <= 2) {
            venuePts = 18;
            band = "< 2 km";
            reasons.push("Nearby venue (<2 km)");
          } else if (km <= 5) {
            venuePts = 12;
            band = "2-5 km";
            reasons.push("Same neighborhood (2-5 km)");
          } else if (km <= 15) {
            venuePts = 6;
            band = "5-15 km";
            reasons.push("Metro area (5-15 km)");
          } else {
            venuePts = 2;
            band = "> 15 km";
          }
        }

        const timePts = Math.max(1, Math.min(20, Math.round((20 * Math.min(overlap, 120)) / 120)));
        reasons.push(`${overlap}-min time overlap`);

        const diff = Math.abs(req.skill_level - p.skill_level);
        const skillPts = skillPtsMap[diff] ?? 0;
        if (diff === 0) reasons.push("Exact skill match");
        else if (diff === 1) reasons.push("Skill within 1 tier");
        else if (diff === 2) reasons.push("Skill within 2 tiers");

        let fmtPts = 10;
        const hasFmt = Boolean(req.format && p.format);
        const hasPlan = Boolean(req.training_plan && p.training_plan);
        if (hasFmt && hasPlan) {
          fmtPts = 0;
          if (req.format === p.format) {
            fmtPts += 10;
            reasons.push(`Matching ${req.format} format`);
          }
          if (req.training_plan === p.training_plan) {
            fmtPts += 10;
            reasons.push(`Same training plan (${req.training_plan.replace(/_/g, " ")})`);
          }
        } else if (hasFmt) {
          fmtPts = req.format === p.format ? 20 : 0;
          if (fmtPts) reasons.push(`Matching ${req.format} format`);
        } else if (hasPlan) {
          fmtPts = req.training_plan === p.training_plan ? 20 : 0;
          if (fmtPts) reasons.push(`Same training plan (${req.training_plan.replace(/_/g, " ")})`);
        } else {
          reasons.push("Flexible format");
        }

        const score = Math.max(1, Math.min(100, venuePts + timePts + skillPts + fmtPts));
        const card = {
          candidate_id: u.id,
          score,
          overlap_minutes: overlap,
          match_reasons: reasons,
          display_name: u.display_name,
          home_area: u.home_area,
          skill_level: p.skill_level,
          window: p.window,
          day_of_week: p.day_of_week || "monday",
          venue_name: venueMap[p.preferred_venue_id]?.name || null,
          distance_band: band,
          format: p.format,
          training_plan: p.training_plan,
          in_network: netSet.has(u.id),
        };
        if (!best[u.id] || compareMatches(card, best[u.id]) < 0) best[u.id] = card;
      }
    }
    return Object.values(best).sort(compareMatches);
  }

  function answerChat(payload) {
    const raw = payload.message || "";
    const lower = raw.toLowerCase();
    let lang = payload.language || "en";
    if (/[\u4e00-\u9fff]/.test(raw)) lang = "zh";
    else if (/[¿¡ñáéíóú]/i.test(raw) || /\b(tráfico|ocupación|cancha|gimnasio|compañero|cómo)\b/i.test(lower)) lang = "es";

    const snaps = db.venues.map(venueSnapshot);
    const sportMatch =
      /pickle|匹克球/.test(lower)
        ? "pickleball"
        : /gym|workout|健身|gimnasio|entrenamiento/.test(lower)
        ? "workout"
        : /golf|高尔夫/.test(lower)
        ? "golf"
        : /basket|hoops|5v5|篮球|baloncesto/.test(lower)
        ? "basketball"
        : null;

    if (/traffic|busy|crowd|quiet|occupancy|人流|人多|人少|空闲|忙|tráfico|ocupación|tranquilo/i.test(lower) || sportMatch) {
      const list = sportMatch ? snaps.filter((v) => v.supported_sports.includes(sportMatch)) : snaps;
      const quietest = [...list].sort((a, b) => a.utilization_pct - b.utilization_pct)[0];
      const bullets = list
        .map((v) => `• ${v.name} (${v.area}): ${v.active_count}/${v.capacity} (${v.utilization_pct}%) — ${v.status}`)
        .join("\n");
      if (lang === "zh") {
        return {
          reply: `以下是实时场馆人流状态（90 分钟有效签到）：\n${bullets}\n\n推荐错峰选择：${quietest.name}（当前仅 ${quietest.utilization_pct}%）。`,
          language: "zh",
          intent: "live_traffic",
          suggested_actions: [{ label: "查看实时场馆人流", target_tab: "occupancy", sport: sportMatch }],
          follow_up_prompts: window.RallyI18n.I18N_DICTIONARY.zh.chatQuickPrompts,
        };
      }
      if (lang === "es") {
        return {
          reply: `Tráfico en vivo de instalaciones (ventana de 90 min):\n${bullets}\n\nOpción más tranquila ahora: ${quietest.name} (${quietest.utilization_pct}%).`,
          language: "es",
          intent: "live_traffic",
          suggested_actions: [{ label: "Abrir Ocupación en Vivo", target_tab: "occupancy", sport: sportMatch }],
          follow_up_prompts: window.RallyI18n.I18N_DICTIONARY.es.chatQuickPrompts,
        };
      }
      return {
        reply: `Here is the live venue traffic right now (90-minute active check-in window):\n${bullets}\n\nBest off-peak pick right now: ${quietest.name} (${quietest.utilization_pct}% full).`,
        language: "en",
        intent: "live_traffic",
        suggested_actions: [{ label: "Open Live Occupancy", target_tab: "occupancy", sport: sportMatch }],
        follow_up_prompts: window.RallyI18n.I18N_DICTIONARY.en.chatQuickPrompts,
      };
    }

    if (/team|squad|run|foursome|组队|团队|equipo|grupo/i.test(lower)) {
      const lines = db.sessions
        .map((s) => `• ${s.title} (${s.venue_name}, ${s.window}): ${s.participant_ids.length}/${s.max_players}`)
        .join("\n");
      return {
        reply:
          lang === "zh"
            ? `当前开放的团队组队活动：\n${lines}`
            : lang === "es"
            ? `Partidos y grupos abiertos ahora:\n${lines}`
            : `Open team runs, foursomes, and gym pairs right now:\n${lines}`,
        language: lang,
        intent: "team_sessions",
        suggested_actions: [
          {
            label: lang === "zh" ? "打开团队组队与人脉" : lang === "es" ? "Ver Partidos en Equipo" : "Open Team Runs",
            target_tab: "sessions",
          },
        ],
        follow_up_prompts: window.RallyI18n.I18N_DICTIONARY[lang].chatQuickPrompts,
      };
    }

    return {
      reply:
        lang === "zh"
          ? "寻找搭档只需 3 步：1) 顶部选择运动项目；2) 在「寻找搭档」设置 1–5 级水平、时间段与训练计划；3) 点击「保存偏好并匹配最佳搭档」即可按 0–100 分查看推荐并一键连接！"
          : lang === "es"
          ? "Para encontrar compañero en 3 pasos: 1) Elige tu deporte arriba; 2) Configura nivel (1–5), horario y rutina en «Buscar Compañero»; 3) Pulsa «Guardar y Buscar» para ordenar candidatos de 0 a 100 puntos."
          : "Find a compatible buddy in 3 steps: 1) Pick your sport at the top; 2) Set your Skill Tier (1–5), Time Window, Venue, and Muscle/Format Plan; 3) Click 'Save Preference & Find Compatible Buddies' to rank partners from 0–100!",
      language: lang,
      intent: "partner_guide",
      suggested_actions: [
        {
          label: lang === "zh" ? "前往寻找搭档" : lang === "es" ? "Ir a Buscar Compañero" : "Go to Find a Partner",
          target_tab: "matcher",
        },
      ],
      follow_up_prompts: window.RallyI18n.I18N_DICTIONARY[lang].chatQuickPrompts,
    };
  }

  async function handleRequest(path, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const body = options.body ? JSON.parse(options.body) : {};
    const [pathname] = path.split("?");
    // Check elapsed time on every request, even if the tab was asleep at expiry.
    const now = Date.now();
    for (const [uid, checkin] of db.userCheckins) {
      if (Date.parse(checkin.expires_at) <= now) db.userCheckins.delete(uid);
    }

    if (pathname === "/catalog/sports") {
      return { primary_sports: Object.keys(SPORT_CATALOG), sports: SPORT_CATALOG };
    }
    if (pathname === "/venues" && method === "GET") {
      return db.venues.map(venueSnapshot);
    }
    if (pathname.startsWith("/users/") && pathname.endsWith("/active-checkin") && method === "GET") {
      const uid = pathname.split("/")[2];
      if (!db.users[uid]) throw new Error(`User '${uid}' not found`);
      const checkin = db.userCheckins.get(uid);
      return checkin ? { ...checkin } : null;
    }
    if (pathname.startsWith("/users/") && pathname.endsWith("/connections")) {
      const uid = pathname.split("/")[2];
      const u = db.users[uid];
      return (u?.network_user_ids || []).map((id) => publicUser(db.users[id])).filter(Boolean);
    }
    if (pathname.startsWith("/users/") && pathname.endsWith("/preferences") && method === "PATCH") {
      const uid = pathname.split("/")[2];
      const u = db.users[uid];
      if (!u) throw new Error(`User '${uid}' not found`);
      if (Array.isArray(body.preferences)) {
        validatePreferences(body.preferences);
        u.preferences = body.preferences;
      }
      if (typeof body.location_sharing_enabled === "boolean") {
        u.location_sharing_enabled = body.location_sharing_enabled;
        if (!u.location_sharing_enabled) db.userCheckins.delete(uid);
      }
      return publicUser(u);
    }
    if (pathname.startsWith("/users/") && method === "GET") {
      const uid = pathname.split("/")[2];
      return publicUser(db.users[uid]);
    }
    if (pathname === "/matches/discover" && method === "POST") {
      validateVenueWindow(
        body.venue_id,
        body.day_of_week || "monday",
        body.window,
        body.sport
      );
      return discoverMatches(body);
    }
    if (pathname === "/checkins" && method === "POST") {
      venueForSport(body.venue_id, body.sport);
      const u = db.users[body.user_id];
      if (!u) throw new Error(`User '${body.user_id}' not found`);
      if (body.consent_location_sharing === true) u.location_sharing_enabled = true;
      if (!u.location_sharing_enabled || body.consent_location_sharing === false) {
        throw new Error(
          "Location sharing is disabled on your profile (location_sharing_enabled=false). Opt in to live venue sharing before checking in."
        );
      }
      const checkin = {
        id: `chk_${now}_${++checkinSequence}`,
        venue_id: body.venue_id,
        sport: body.sport ?? null,
        activity_plan: body.activity_plan ?? null,
        checked_in_at: new Date(now).toISOString(),
        expires_at: new Date(now + CHECKIN_TTL_MS).toISOString(),
        checked_out_at: null,
        active: true,
      };
      db.userCheckins.set(u.id, checkin);
      return { ...checkin };
    }
    if (pathname.startsWith("/checkins/") && method === "DELETE") {
      const cid = pathname.split("/")[2];
      for (const [uid, checkin] of db.userCheckins) {
        if (checkin.id !== cid) continue;
        db.userCheckins.delete(uid);
        return { ...checkin, checked_out_at: new Date(now).toISOString(), active: false };
      }
      throw new Error(`Check-in '${cid}' not found`);
    }
    if (pathname === "/connections" && method === "POST") {
      const u = db.users[body.user_id];
      const b = db.users[body.buddy_id];
      if (u && b && !u.network_user_ids.includes(b.id)) u.network_user_ids.push(b.id);
      return publicUser(u);
    }
    if (pathname === "/sessions" && method === "GET") {
      return db.sessions.map((session) => ({
        ...session,
        day_of_week: session.day_of_week || "monday",
      }));
    }
    if (pathname === "/sessions" && method === "POST") {
      const venue = validateVenueWindow(
        body.venue_id,
        body.day_of_week || "monday",
        body.window,
        body.sport
      );
      if (!venue) throw new Error("Choose a venue for this session");
      const format = (body.format || "").trim().toLowerCase();
      const catalog = SPORT_CATALOG[body.sport];
      if (!catalog || (format !== "open" && !catalog.formats.includes(format))) {
        throw new Error(`Choose a valid format for ${body.sport}`);
      }
      const host = db.users[body.host_user_id];
      const ses = {
        id: `ses_${Date.now()}`,
        title: body.title,
        sport: body.sport,
        format,
        venue_id: venue.id,
        venue_name: venue.name,
        window: body.window,
        day_of_week: body.day_of_week || "monday",
        skill_min: 1,
        skill_max: 5,
        max_players: body.max_players || 4,
        host_user_id: body.host_user_id,
        participant_ids: [body.host_user_id],
        participant_names: [host ? host.display_name : body.host_user_id],
        notes: body.notes || "",
      };
      db.sessions.unshift(ses);
      return ses;
    }
    if (pathname.startsWith("/sessions/") && pathname.endsWith("/join")) {
      const sid = pathname.split("/")[2];
      const ses = db.sessions.find((s) => s.id === sid);
      if (ses && !ses.participant_ids.includes(body.user_id)) {
        if (ses.participant_ids.length >= ses.max_players) throw new Error("Session is full");
        ses.participant_ids.push(body.user_id);
        ses.participant_names.push(db.users[body.user_id]?.display_name || body.user_id);
      }
      return ses;
    }
    if (pathname.startsWith("/sessions/") && pathname.endsWith("/leave")) {
      const sid = pathname.split("/")[2];
      const ses = db.sessions.find((s) => s.id === sid);
      if (ses) {
        const idx = ses.participant_ids.indexOf(body.user_id);
        if (idx >= 0) {
          ses.participant_ids.splice(idx, 1);
          ses.participant_names.splice(idx, 1);
        }
      }
      return ses;
    }
    if (pathname === "/chat" && method === "POST") {
      return answerChat(body);
    }
    throw new Error(`Unhandled path ${pathname}`);
  }

  window.RallyStandaloneEngine = { handleRequest };
})();
