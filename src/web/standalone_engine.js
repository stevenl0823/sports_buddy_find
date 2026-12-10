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

  const db = {
    venues: [
      {
        id: "court_01",
        name: "Midtown Hardwood Pavilion",
        venue_type: "basketball_court",
        supported_sports: ["basketball"],
        area: "Midtown",
        capacity: 20,
        amenities: ["2 Full Hardwood Courts", "Scoreboards", "Locker Rooms", "Water Station"],
        base_active: 11,
        lat: 37.7845,
        lng: -122.4089,
      },
      {
        id: "court_02",
        name: "Westside Park Outdoor Hoops",
        venue_type: "basketball_court",
        supported_sports: ["basketball"],
        area: "Westside",
        capacity: 16,
        amenities: ["Lighted Night Courts", "3v3 & 5v5 Runs", "Bleachers"],
        base_active: 4,
        lat: 37.779,
        lng: -122.4215,
      },
      {
        id: "golf_01",
        name: "Lakeside Championship Golf Course",
        venue_type: "golf_course",
        supported_sports: ["golf"],
        area: "Lakeside",
        capacity: 36,
        amenities: ["18-Hole Par 72", "Putting Green", "Short-Game Bunker", "Cart Rental"],
        base_active: 16,
        lat: 37.725,
        lng: -122.493,
      },
      {
        id: "golf_02",
        name: "Memphis Municipal Golf Course",
        venue_type: "golf_course",
        supported_sports: ["golf"],
        area: "Memphis",
        capacity: 20,
        amenities: ["9-Hole Par 31", "Toptracer Driving Bays", "Chipping Area"],
        base_active: 5,
        lat: 37.795,
        lng: -122.435,
      },
      {
        id: "pb_01",
        name: "Harborview Pickleball Club",
        venue_type: "pickleball_court",
        supported_sports: ["pickleball"],
        area: "Waterfront",
        capacity: 16,
        amenities: ["8 Cushioned Courts", "Paddle Demo Rack", "Challenge Court"],
        base_active: 10,
        lat: 37.7985,
        lng: -122.3965,
      },
      {
        id: "pb_02",
        name: "Memphis Neighborhood Pickleball Courts",
        venue_type: "pickleball_court",
        supported_sports: ["pickleball"],
        area: "Memphis",
        capacity: 12,
        amenities: ["6 Outdoor Courts", "Open Play Queue", "Night Lighting"],
        base_active: 10,
        lat: 37.7812,
        lng: -122.414,
      },
      {
        id: "gym_01",
        name: "University of Memphis Recreation & Fitness Center",
        venue_type: "workout_gym",
        supported_sports: ["workout"],
        area: "University District",
        capacity: 24,
        amenities: ["8 Power Racks", "Competition Platforms", "Dumbbells to 150 lb", "Sauna"],
        base_active: 20,
        lat: 37.7858,
        lng: -122.4062,
      },
      {
        id: "gym_02",
        name: "Apex Conditioning & Turf Club",
        venue_type: "multi_sport",
        supported_sports: ["workout", "basketball", "pickleball"],
        area: "SoMa",
        capacity: 25,
        amenities: ["40-yd Sled Turf", "HIIT Rig", "Indoor Half-Court", "Recovery Lounge"],
        base_active: 6,
        lat: 37.7765,
        lng: -122.399,
      },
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
        home_area: "SoMa",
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
        home_area: "SoMa",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "workout", skill_level: 4, format: "hiit_circuit", training_plan: "hiit_core", window: "17:00-18:30", preferred_venue_id: "gym_02" },
          { sport: "pickleball", skill_level: 3, format: "mixed_doubles", training_plan: "third_shot_drop", window: "09:30-11:30", preferred_venue_id: "pb_02" },
        ],
      },
      u_liam: {
        id: "u_liam",
        display_name: "Liam O'Connor",
        bio: "12-handicap walker; brisk pace for 18 or twilight 9.",
        home_area: "Lakeside",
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
        home_area: "North Hills",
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
        home_area: "Lakeside",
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
        home_area: "Waterfront",
        location_sharing_enabled: true,
        network_user_ids: [],
        preferences: [
          { sport: "pickleball", skill_level: 3, format: "doubles", training_plan: "kitchen_dinking_drills", window: "09:00-11:00", preferred_venue_id: "pb_01" },
          { sport: "workout", skill_level: 3, format: "strength_pair", training_plan: "back_biceps", window: "17:30-19:00", preferred_venue_id: "gym_01" },
        ],
      },
    },
    userCheckins: {}, // checkinId -> { id, venue_id, user_id, sport, active }
    sessions: [
      {
        id: "ses_bball_01",
        title: "Midtown 5v5 Full-Court Evening Run",
        sport: "basketball",
        format: "5v5",
        venue_id: "court_01",
        venue_name: "Midtown Hardwood Pavilion",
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
        venue_name: "Memphis Municipal Golf Course",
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
        venue_name: "Harborview Pickleball Club",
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
        venue_name: "University of Memphis Recreation & Fitness Center",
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
    const [h, m] = hhmm.split(":").map(Number);
    return h * 60 + m;
  }

  function parseWin(w) {
    const [a, b] = w.split("-");
    return [parseMin(a), parseMin(b)];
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
    const extra = Object.values(db.userCheckins).filter(
      (c) => c.active && c.venue_id === v.id
    ).length;
    const active = v.base_active + extra;
    const pct = Math.round((active / v.capacity) * 100);
    const status = pct < 40 ? "QUIET" : pct <= 75 ? "MODERATE" : "PEAK";
    return {
      id: v.id,
      name: v.name,
      venue_type: v.venue_type,
      supported_sports: v.supported_sports,
      area: v.area,
      capacity: v.capacity,
      amenities: v.amenities,
      active_count: active,
      utilization_pct: pct,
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
      preferences: u.preferences,
      network_count: u.network_user_ids.length,
    };
  }

  function discoverMatches(req) {
    const [rStart, rEnd] = parseWin(req.window);
    const requester = db.users[req.requester_id];
    const netSet = new Set(requester ? requester.network_user_ids : []);
    const venueMap = Object.fromEntries(db.venues.map((v) => [v.id, v]));
    const skillPtsMap = { 0: 35, 1: 28, 2: 16, 3: 6, 4: 0 };

    const best = {};
    for (const u of Object.values(db.users)) {
      if (u.id === req.requester_id) continue;
      for (const p of u.preferences) {
        if (p.sport !== req.sport || !p.window) continue;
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
          venue_name: venueMap[p.preferred_venue_id]?.name || null,
          distance_band: band,
          format: p.format,
          training_plan: p.training_plan,
          in_network: netSet.has(u.id),
        };
        if (!best[u.id] || card.score > best[u.id].score) best[u.id] = card;
      }
    }
    return Object.values(best).sort(
      (a, b) => b.score - a.score || b.overlap_minutes - a.overlap_minutes
    );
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

    if (pathname === "/catalog/sports") {
      return { primary_sports: Object.keys(SPORT_CATALOG), sports: SPORT_CATALOG };
    }
    if (pathname === "/venues" && method === "GET") {
      return db.venues.map(venueSnapshot);
    }
    if (pathname.startsWith("/users/") && pathname.endsWith("/connections")) {
      const uid = pathname.split("/")[2];
      const u = db.users[uid];
      return (u?.network_user_ids || []).map((id) => publicUser(db.users[id])).filter(Boolean);
    }
    if (pathname.startsWith("/users/") && pathname.endsWith("/preferences") && method === "PATCH") {
      const uid = pathname.split("/")[2];
      const u = db.users[uid];
      if (typeof body.location_sharing_enabled === "boolean") {
        u.location_sharing_enabled = body.location_sharing_enabled;
      }
      if (Array.isArray(body.preferences)) u.preferences = body.preferences;
      return publicUser(u);
    }
    if (pathname.startsWith("/users/") && method === "GET") {
      const uid = pathname.split("/")[2];
      return publicUser(db.users[uid]);
    }
    if (pathname === "/matches/discover" && method === "POST") {
      return discoverMatches(body);
    }
    if (pathname === "/checkins" && method === "POST") {
      const u = db.users[body.user_id];
      if (u && !u.location_sharing_enabled) {
        throw new Error(
          "Location sharing is disabled on your profile (location_sharing_enabled=false). Opt in to live venue sharing before checking in."
        );
      }
      for (const c of Object.values(db.userCheckins)) {
        if (c.user_id === body.user_id) c.active = false;
      }
      const id = `chk_${Date.now()}`;
      db.userCheckins[id] = { id, venue_id: body.venue_id, user_id: body.user_id, sport: body.sport, active: true };
      return { id, venue_id: body.venue_id, active: true };
    }
    if (pathname.startsWith("/checkins/") && method === "DELETE") {
      const cid = pathname.split("/")[2];
      if (db.userCheckins[cid]) db.userCheckins[cid].active = false;
      return { id: cid, active: false };
    }
    if (pathname === "/connections" && method === "POST") {
      const u = db.users[body.user_id];
      const b = db.users[body.buddy_id];
      if (u && b && !u.network_user_ids.includes(b.id)) u.network_user_ids.push(b.id);
      return publicUser(u);
    }
    if (pathname === "/sessions" && method === "GET") {
      return db.sessions;
    }
    if (pathname === "/sessions" && method === "POST") {
      const venue = db.venues.find((v) => v.id === body.venue_id) || db.venues[0];
      const host = db.users[body.host_user_id];
      const ses = {
        id: `ses_${Date.now()}`,
        title: body.title,
        sport: body.sport,
        format: body.format,
        venue_id: venue.id,
        venue_name: venue.name,
        window: body.window,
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
