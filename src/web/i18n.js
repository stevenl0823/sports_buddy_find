/* ==========================================================================
   Rally & Rep — Trilingual Internationalization Catalog (English, 中文, Español)
   ========================================================================== */

const I18N_DICTIONARY = {
  en: {
    brandSubtitle:
      "Match with players at your skill tier, sync same-day workout splits or team runs, and check live court & gym crowding before you head out.",
    buddiesCount: (area, n) => `${area} · ${n} ${n === 1 ? "buddy" : "buddies"} in network`,
    sports: {
      basketball: "Basketball",
      golf: "Golf",
      pickleball: "Pickleball",
      workout: "Workout",
    },
    tabs: {
      matcher: "Find a Partner",
      occupancy: "Live Occupancy",
      sessions: "Team Runs & Network",
    },
    prefHeading: "Your Session Plan",
    prefDesc:
      "Set your preferences first. Our deterministic scorer ranks partners (0–100) by skill proximity, time overlap, venue distance band, and game/workout plan.",
    labelSport: "Sport / Activity",
    labelSkill: "Skill Level Tier (1–5)",
    labelFrom: "Available From",
    labelUntil: "Available Until",
    labelDay: "Day of Week",
    days: {
      monday: "Monday",
      tuesday: "Tuesday",
      wednesday: "Wednesday",
      thursday: "Thursday",
      friday: "Friday",
      saturday: "Saturday",
      sunday: "Sunday",
    },
    facilityHours: "Facility hours",
    hoursClosed: "Closed",
    hoursEstimated: "Typical hours (estimate); verify with the facility before visiting.",
    labelVenue: "Preferred Venue",
    labelFormat: "Game Format / Session Style",
    labelPlan: "Today's Focus / Muscle Group Plan",
    anyVenue: "Any / Flexible Venue",
    anyFormat: "Any Format",
    anyPlan: "Open / Flexible Plan",
    btnFindMatches: "Save Preference & Find Compatible Buddies",
    compatibleBuddiesHeading: (sportLabel) => `Compatible ${sportLabel} Buddies`,
    partnersMatchedCount: (n) => `${n} ${n === 1 ? "partner" : "partners"} matched`,
    matchDialLabel: "Match",
    inNetwork: "In Network",
    connectBuddy: "+ Connect Buddy",
    tierWord: "Tier",
    windowWord: "Window",
    overlapShort: (m) => `${m}m overlap`,
    planWord: "Plan",
    emptyMatchesTitle: "No overlapping partners for this exact window yet.",
    emptyMatchesDesc:
      "Try widening your availability window or check Open Team Runs to host a session!",
    consentTitle: "Opt-In Venue Check-In Sharing",
    consentDesc:
      "Off by default for your privacy. Raw GPS coordinates are never exposed — check-ins only update aggregate venue headcount and expire automatically after 90 minutes.",
    consentOn: "Opted In (90m TTL)",
    consentOff: "Sharing Disabled",
    liveSportVenuesHeading: (sportLabel) => `Live ${sportLabel} Venues`,
    allVenuesHeading: "All Local Courts, Courses & Gyms",
    showAllVenuesBtn: (n) => `Show All ${n} Venues`,
    filterBySportBtn: (sportLabel) => `Filter by ${sportLabel}`,
    supportsLabel: "Supports",
    activeAthletes: (active, cap) => `<strong>${active}</strong> / ${cap} active athletes`,
    capacityPct: (pct) => `<strong>${pct}%</strong> capacity`,
    ttlNote: "Auto-expires after 90 min",
    checkInHere: "Check In Here",
    checkOutNow: "Check Out Now",
    statusLabels: {
      QUIET: "QUIET",
      MODERATE: "MODERATE",
      PEAK: "PEAK",
    },
    sessionsHeading: "Open Team Runs, Tee Times & Gym Pairs",
    sessionsDesc:
      "Need teammates for 5v5 basketball, a golf foursome, doubles pickleball, or a squat spotter? Join an open roster or start one.",
    btnHostToggle: "+ Host a Squad / Run",
    hostFormHeading: "Host a New Open Session",
    hostTitleLabel: "Session Title",
    hostTitlePlaceholder: "e.g., Evening 5v5 Full-Court Run or Chest & Triceps Spotter Pair",
    hostSportLabel: "Sport",
    hostVenueLabel: "Venue",
    hostFormatLabel: "Format",
    hostSpotsLabel: "Total Spots Needed",
    hostStartLabel: "Start Time",
    hostEndLabel: "End Time",
    hostDayLabel: "Day of Week",
    hostNotesLabel: "Session Notes / Plan",
    hostNotesPlaceholder: "Share pace, court number, or workout exercises...",
    btnPublishSession: "Publish Open Run",
    btnCancel: "Cancel",
    playersOpenPill: (filled, max, open) => `${filled}/${max} Players (${open} open)`,
    rosterPrefix: "Roster",
    joinSquad: "Join Squad",
    leaveRoster: "Leave Roster",
    rosterFull: "Roster Full",
    networkHeading: "Your Buddy Network",
    networkDesc:
      "Trusted teammates, foursome regulars, and workout spotters you have connected with.",
    emptyNetwork: "No buddies connected yet. Match with a partner to start your crew!",
    skillDescriptions: {
      1: "Tier 1 — Beginner / learning fundamentals",
      2: "Tier 2 — Casual recreational participant",
      3: "Tier 3 — Intermediate regular player",
      4: "Tier 4 — Advanced / club-level competitor",
      5: "Tier 5 — Competitive / tournament intensity",
    },
    toastInvalidWindow: "Invalid time window: start time must be strictly before end time.",
    toastVenueClosed: (venue, day) => `${venue} is closed on ${day}.`,
    toastOutsideHours: (venue, day, hours) =>
      `${venue} is open ${hours} on ${day}; choose a window within those hours.`,
    toastPrefSaved: (n) => `Preferences saved — found ${n} compatible partners.`,
    toastConsentOn: "Opt-in venue sharing enabled. Your check-ins will auto-expire after 90 minutes.",
    toastConsentOff: "Venue check-in sharing disabled.",
    toastCheckedIn: "Checked in! Live venue occupancy updated (auto-expires in 90 min).",
    toastCheckedOut: "Checked out manually. Live occupancy updated.",
    toastConnected: (name) => `Connected with ${name}! Added to your Buddy Network.`,
    toastSessionPublished: "Open session published! Teammates can now join your roster.",
    toastJoinedSquad: "Joined the squad roster!",
    toastLeftSquad: "Removed from session roster.",
    chatLauncher: "Ask Assistant",
    chatTitle: "Rally & Rep Assistant",
    chatSubtitle: "Live venue traffic & app navigation",
    chatPlaceholder: "Ask about gym/pickleball traffic or how to find a partner...",
    chatSend: "Send",
    chatWelcome:
      "Hi! Ask me about live traffic at any gym, basketball court, golf course, or public pickleball court—or how to match with a partner and navigate the app.",
    chatQuickPrompts: [
      "Pickleball live traffic",
      "Quietest gym right now",
      "How to find a partner",
      "Open team runs",
    ],
  },

  zh: {
    brandSubtitle:
      "精准匹配同水平运动搭子，同步当日健身部位或团队球局，出门前随时查看球场与健身房实时人流。",
    buddiesCount: (area, n) => `${area} · 已连接 ${n} 位运动伙伴`,
    sports: {
      basketball: "篮球",
      golf: "高尔夫",
      pickleball: "匹克球",
      workout: "健身训练",
    },
    tabs: {
      matcher: "寻找搭档",
      occupancy: "实时人流",
      sessions: "团队组队与人脉",
    },
    prefHeading: "您的运动偏好与计划",
    prefDesc:
      "请先设置运动偏好。系统按 0–100 分确定性算法，综合水平接近度、时间重合、场馆距离区间与训练计划为您排序。",
    labelSport: "运动项目",
    labelSkill: "水平等级 (1–5 级)",
    labelFrom: "空闲开始时间",
    labelUntil: "空闲结束时间",
    labelDay: "星期",
    days: {
      monday: "星期一",
      tuesday: "星期二",
      wednesday: "星期三",
      thursday: "星期四",
      friday: "星期五",
      saturday: "星期六",
      sunday: "星期日",
    },
    facilityHours: "场馆开放时间",
    hoursClosed: "休息",
    hoursEstimated: "典型时间（估算）；访问前请向场馆确认。",
    labelVenue: "偏好场馆",
    labelFormat: "比赛赛制 / 训练形式",
    labelPlan: "今日训练重点 / 目标肌群",
    anyVenue: "不限 / 灵活场馆",
    anyFormat: "不限赛制",
    anyPlan: "开放 / 灵活计划",
    btnFindMatches: "保存偏好并匹配最佳搭档",
    compatibleBuddiesHeading: (sportLabel) => `推荐的${sportLabel}搭档`,
    partnersMatchedCount: (n) => `已匹配 ${n} 位伙伴`,
    matchDialLabel: "匹配分",
    inNetwork: "已在人脉中",
    connectBuddy: "+ 连接伙伴",
    tierWord: "等级",
    windowWord: "时段",
    overlapShort: (m) => `重合 ${m} 分钟`,
    planWord: "计划",
    emptyMatchesTitle: "该时间段暂时没有重合的运动伙伴。",
    emptyMatchesDesc: "建议适当放宽空闲时间段，或前往「团队组队与人脉」发起新活动！",
    consentTitle: "场馆签到实时分享（自愿开启）",
    consentDesc:
      "为保护隐私默认关闭。系统绝不暴露原始 GPS 坐标，签到仅用于统计场馆当前总人数，并在 90 分钟后自动过期。",
    consentOn: "已开启 (90分钟有效)",
    consentOff: "分享已关闭",
    liveSportVenuesHeading: (sportLabel) => `${sportLabel}场馆实时人流`,
    allVenuesHeading: "全部本地球场、高尔夫球场与健身房",
    showAllVenuesBtn: (n) => `显示全部 ${n} 个场馆`,
    filterBySportBtn: (sportLabel) => `仅看${sportLabel}场馆`,
    supportsLabel: "支持项目",
    activeAthletes: (active, cap) => `当前活跃 <strong>${active}</strong> / ${cap} 人`,
    capacityPct: (pct) => `使用率 <strong>${pct}%</strong>`,
    ttlNote: "签到 90 分钟后自动过期",
    checkInHere: "在此签到",
    checkOutNow: "立即签退",
    statusLabels: {
      QUIET: "空闲",
      MODERATE: "适中",
      PEAK: "高峰",
    },
    sessionsHeading: "开放团队球局、高尔夫组队与健身互助",
    sessionsDesc:
      "需要 5v5 篮球队友、高尔夫四人组、匹克球双打搭档或深蹲保护伙伴？一键加入现有队伍或发起新活动。",
    btnHostToggle: "+ 发起组队 / 球局",
    hostFormHeading: "发起新的开放组队活动",
    hostTitleLabel: "活动标题",
    hostTitlePlaceholder: "例如：晚间 5v5 全场篮球局 或 胸肌三头肌互助组",
    hostSportLabel: "运动项目",
    hostVenueLabel: "活动场馆",
    hostFormatLabel: "赛制 / 形式",
    hostSpotsLabel: "所需总人数",
    hostStartLabel: "开始时间",
    hostEndLabel: "结束时间",
    hostDayLabel: "星期",
    hostNotesLabel: "活动说明 / 训练安排",
    hostNotesPlaceholder: "填写打球节奏、场地编号或训练动作安排...",
    btnPublishSession: "发布开放活动",
    btnCancel: "取消",
    playersOpenPill: (filled, max, open) => `${filled}/${max} 人 (余 ${open} 位)`,
    rosterPrefix: "当前名单",
    joinSquad: "加入队伍",
    leaveRoster: "退出队伍",
    rosterFull: "名额已满",
    networkHeading: "您的运动伙伴网络",
    networkDesc: "您已连接的常驻队友、高尔夫球友与健身互助搭档。",
    emptyNetwork: "暂未连接伙伴。先在匹配列表点击「+ 连接伙伴」建立您的运动圈吧！",
    skillDescriptions: {
      1: "1 级 — 新手入门 / 学习基础动作",
      2: "2 级 — 休闲运动爱好者",
      3: "3 级 — 进阶常驻玩家",
      4: "4 级 — 高阶俱乐部竞争水平",
      5: "5 级 — 竞技 / 比赛级高强度",
    },
    toastInvalidWindow: "时间段无效：开始时间必须早于结束时间。",
    toastVenueClosed: (venue, day) => `${venue}在${day}休息。`,
    toastOutsideHours: (venue, day, hours) =>
      `${venue}在${day}的开放时间为${hours}；请选择该时段内的时间。`,
    toastPrefSaved: (n) => `偏好已保存 — 为您找到 ${n} 位匹配伙伴。`,
    toastConsentOn: "已开启场馆签到分享（每次签到 90 分钟后自动过期）。",
    toastConsentOff: "场馆签到分享已关闭。",
    toastCheckedIn: "签到成功！场馆实时人流已更新（90 分钟后自动过期）。",
    toastCheckedOut: "已手动签退，实时人流已更新。",
    toastConnected: (name) => `已与 ${name} 建立连接并加入伙伴网络！`,
    toastSessionPublished: "组队活动已发布！其他运动者现在可以加入您的名单。",
    toastJoinedSquad: "已成功加入队伍名单！",
    toastLeftSquad: "已退出该活动名单。",
    chatLauncher: "智能助手",
    chatTitle: "Rally & Rep 运动助手",
    chatSubtitle: "实时场馆人流查询与功能导航",
    chatPlaceholder: "询问健身房/匹克球场实时人流，或如何找搭子...",
    chatSend: "发送",
    chatWelcome:
      "您好！您可以直接问我任意健身房、篮球场、高尔夫或公共匹克球场的实时人流，也可以让我教您如何匹配搭档与使用各项功能。",
    chatQuickPrompts: [
      "现在匹克球场人多吗？",
      "哪个健身房目前最空闲？",
      "怎么找到同水平运动搭子？",
      "有哪些开放的团队组队活动？",
    ],
  },

  es: {
    brandSubtitle:
      "Conecta con deportistas de tu mismo nivel, coordina rutinas de gimnasio o partidos en equipo y consulta la ocupación en vivo antes de salir.",
    buddiesCount: (area, n) => `${area} · ${n} ${n === 1 ? "compañero" : "compañeros"} en tu red`,
    sports: {
      basketball: "Baloncesto",
      golf: "Golf",
      pickleball: "Pickleball",
      workout: "Entrenamiento",
    },
    tabs: {
      matcher: "Buscar Compañero",
      occupancy: "Ocupación en Vivo",
      sessions: "Partidos en Equipo y Red",
    },
    prefHeading: "Tu Plan de Sesión",
    prefDesc:
      "Configura tus preferencias primero. Nuestro algoritmo determinista ordena compañeros (0–100) según nivel, horario compartido, cercanía y rutina.",
    labelSport: "Deporte / Actividad",
    labelSkill: "Nivel de Habilidad (1–5)",
    labelFrom: "Disponible Desde",
    labelUntil: "Disponible Hasta",
    labelDay: "Día de la Semana",
    days: {
      monday: "Lunes",
      tuesday: "Martes",
      wednesday: "Miércoles",
      thursday: "Jueves",
      friday: "Viernes",
      saturday: "Sábado",
      sunday: "Domingo",
    },
    facilityHours: "Horario del centro",
    hoursClosed: "Cerrado",
    hoursEstimated: "Horario típico (estimado); confirma con el centro antes de ir.",
    labelVenue: "Instalación Preferida",
    labelFormat: "Formato de Juego / Estilo",
    labelPlan: "Enfoque de Hoy / Grupo Muscular",
    anyVenue: "Cualquier Instalación / Flexible",
    anyFormat: "Cualquier Formato",
    anyPlan: "Plan Abierto / Flexible",
    btnFindMatches: "Guardar Preferencia y Buscar Compañeros",
    compatibleBuddiesHeading: (sportLabel) => `Compañeros Compatibles de ${sportLabel}`,
    partnersMatchedCount: (n) => `${n} ${n === 1 ? "compañero encontrado" : "compañeros encontrados"}`,
    matchDialLabel: "Puntos",
    inNetwork: "En tu Red",
    connectBuddy: "+ Conectar",
    tierWord: "Nivel",
    windowWord: "Horario",
    overlapShort: (m) => `${m}m compartidos`,
    planWord: "Plan",
    emptyMatchesTitle: "Aún no hay compañeros con horario compartido en esta ventana exacta.",
    emptyMatchesDesc:
      "¡Prueba ampliando tu horario disponible o revisa Partidos en Equipo para crear una sesión!",
    consentTitle: "Compartir Check-In en Instalaciones (Opcional)",
    consentDesc:
      "Desactivado por defecto para tu privacidad. Nunca exponemos coordenadas GPS: el registro solo actualiza el aforo total y expira a los 90 minutos.",
    consentOn: "Activado (TTL 90m)",
    consentOff: "Uso Compartido Desactivado",
    liveSportVenuesHeading: (sportLabel) => `Instalaciones en Vivo de ${sportLabel}`,
    allVenuesHeading: "Todas las Canchas, Campos y Gimnasios",
    showAllVenuesBtn: (n) => `Ver las ${n} Instalaciones`,
    filterBySportBtn: (sportLabel) => `Filtrar por ${sportLabel}`,
    supportsLabel: "Deportes",
    activeAthletes: (active, cap) => `<strong>${active}</strong> / ${cap} atletas activos`,
    capacityPct: (pct) => `<strong>${pct}%</strong> de capacidad`,
    ttlNote: "Expira automáticamente en 90 min",
    checkInHere: "Registrar Entrada",
    checkOutNow: "Salir Ahora",
    statusLabels: {
      QUIET: "TRANQUILO",
      MODERATE: "MODERADO",
      PEAK: "HORA PICO",
    },
    sessionsHeading: "Partidos en Equipo, Salidas de Golf y Parejas de Gym",
    sessionsDesc:
      "¿Buscas equipo para baloncesto 5v5, un grupo de golf, dobles de pickleball o apoyo en sentadillas? Únete a un grupo abierto o crea uno.",
    btnHostToggle: "+ Crear Grupo / Partido",
    hostFormHeading: "Organizar Nueva Sesión Abierta",
    hostTitleLabel: "Título de la Sesión",
    hostTitlePlaceholder: "p. ej., Partido Nocturno 5v5 o Pareja de Pecho y Tríceps",
    hostSportLabel: "Deporte",
    hostVenueLabel: "Instalación",
    hostFormatLabel: "Formato",
    hostSpotsLabel: "Cupos Totales",
    hostStartLabel: "Hora de Inicio",
    hostEndLabel: "Hora de Fin",
    hostDayLabel: "Día de la Semana",
    hostNotesLabel: "Notas / Plan de Entrenamiento",
    hostNotesPlaceholder: "Comparte ritmo, número de cancha o ejercicios...",
    btnPublishSession: "Publicar Sesión",
    btnCancel: "Cancelar",
    playersOpenPill: (filled, max, open) => `${filled}/${max} Jugadores (${open} libres)`,
    rosterPrefix: "Equipo",
    joinSquad: "Unirse al Grupo",
    leaveRoster: "Salir del Grupo",
    rosterFull: "Grupo Completo",
    networkHeading: "Tu Red de Compañeros",
    networkDesc:
      "Compañeros de equipo, amigos de golf y parejas de entrenamiento conectados contigo.",
    emptyNetwork: "Aún no tienes conexiones. ¡Conecta con un compañero compatible para armar tu red!",
    skillDescriptions: {
      1: "Nivel 1 — Principiante / aprendiendo fundamentos",
      2: "Nivel 2 — Participante recreativo casual",
      3: "Nivel 3 — Jugador intermedio habitual",
      4: "Nivel 4 — Avanzado / nivel competitivo de club",
      5: "Nivel 5 — Competitivo / intensidad de torneo",
    },
    toastInvalidWindow: "Horario inválido: la hora de inicio debe ser anterior a la hora de fin.",
    toastVenueClosed: (venue, day) => `${venue} cierra los ${day}.`,
    toastOutsideHours: (venue, day, hours) =>
      `${venue} abre de ${hours} los ${day}; elige un horario dentro de ese intervalo.`,
    toastPrefSaved: (n) => `Preferencias guardadas — ${n} compañeros compatibles encontrados.`,
    toastConsentOn: "Check-in en vivo activado. Tus registros expirarán automáticamente en 90 minutos.",
    toastConsentOff: "Uso compartido de check-in desactivado.",
    toastCheckedIn: "¡Entrada registrada! Ocupación en vivo actualizada (expira en 90 min).",
    toastCheckedOut: "Salida registrada manualmente. Ocupación actualizada.",
    toastConnected: (name) => `¡Conectaste con ${name}! Añadido a tu Red de Compañeros.`,
    toastSessionPublished: "¡Sesión abierta publicada! Otros deportistas ya pueden unirse.",
    toastJoinedSquad: "¡Te uniste al grupo con éxito!",
    toastLeftSquad: "Saliste de la lista del grupo.",
    chatLauncher: "Asistente",
    chatTitle: "Asistente Rally & Rep",
    chatSubtitle: "Tráfico en vivo y guía de la app",
    chatPlaceholder: "Pregunta por el tráfico en gimnasios/pickleball o cómo buscar pareja...",
    chatSend: "Enviar",
    chatWelcome:
      "¡Hola! Pregúntame por el tráfico en vivo de cualquier gimnasio, cancha de baloncesto, campo de golf o cancha pública de pickleball, o cómo encontrar compañero.",
    chatQuickPrompts: [
      "Tráfico en canchas de pickleball",
      "Gimnasio más tranquilo ahora",
      "¿Cómo encuentro un compañero?",
      "Partidos en equipo abiertos",
    ],
  },
};

const SLUG_TRANSLATIONS = {
  zh: {
    "5v5": "5v5 全场",
    "3v3": "3v3 半场",
    "2v2": "2v2 对抗",
    "1v1": "1v1 单挑",
    shootaround: "投篮热身",
    full_court_run: "全场跑动对抗",
    half_court_pickup: "半场野球局",
    shooting_drills: "投篮专项训练",
    ball_handling: "控球运球训练",
    competitive_scrimmage: "高强度实战对抗",
    "18-hole": "18 洞标准赛",
    "9-hole": "9 洞休闲赛",
    driving_range: "练习场挥杆",
    scramble_foursome: "四人最佳球位赛",
    casual_round: "休闲下场",
    low_handicap_pace: "低差点快节奏",
    short_game_chipping: "短杆切推练习",
    long_iron_range: "长铁杆练习",
    twilight_nine: "傍晚 9 洞步行",
    doubles: "双打",
    mixed_doubles: "混双",
    singles: "单打",
    open_play: "开放轮转局",
    kitchen_dinking_drills: "网前丁克球练习",
    third_shot_drop: "第三拍过渡球",
    king_of_the_court: "擂台升降赛",
    social_rally: "社交休闲对拉",
    tournament_prep: "比赛备战训练",
    strength_pair: "力量结伴",
    hypertrophy_split: "增肌分化训练",
    hiit_circuit: "HIIT 循环燃脂",
    powerlifting_spotter: "三大项保护搭档",
    cardio_pace: "有氧配速伴练",
    chest_triceps: "胸肌与三头肌",
    back_biceps: "背部与二头肌",
    leg_day: "腿部训练 (Leg Day)",
    shoulders_arms: "肩部与手臂",
    full_body: "全身综合力量",
    hiit_core: "高强度间歇与核心",
  },
  es: {
    "5v5": "5 contra 5",
    "3v3": "3 contra 3",
    "2v2": "2 contra 2",
    "1v1": "1 contra 1",
    shootaround: "Práctica de tiro",
    full_court_run: "Partido cancha completa",
    half_court_pickup: "Partido media cancha",
    shooting_drills: "Ejercicios de tiro",
    ball_handling: "Manejo de balón",
    competitive_scrimmage: "Partido competitivo",
    "18-hole": "18 Hoyos",
    "9-hole": "9 Hoyos",
    driving_range: "Campo de práctica",
    scramble_foursome: "Foursome Scramble",
    casual_round: "Ronda recreativa",
    low_handicap_pace: "Ritmo hándicap bajo",
    short_game_chipping: "Juego corto y approach",
    long_iron_range: "Hierros largos",
    twilight_nine: "9 hoyos al atardecer",
    doubles: "Dobles",
    mixed_doubles: "Dobles mixtos",
    singles: "Individuales",
    open_play: "Juego abierto",
    kitchen_dinking_drills: "Práctica de dinks en cocina",
    third_shot_drop: "Drop de tercer golpe",
    king_of_the_court: "Rey de la pista",
    social_rally: "Peloteo social",
    tournament_prep: "Preparación de torneo",
    strength_pair: "Pareja de fuerza",
    hypertrophy_split: "Rutina de hipertrofia",
    hiit_circuit: "Circuito HIIT",
    powerlifting_spotter: "Spotter de powerlifting",
    cardio_pace: "Ritmo cardiovascular",
    chest_triceps: "Pecho y tríceps",
    back_biceps: "Espalda y bíceps",
    leg_day: "Día de pierna",
    shoulders_arms: "Hombros y brazos",
    full_body: "Cuerpo completo",
    hiit_core: "HIIT y abdomen",
  },
};

function translateReason(reason, lang) {
  if (lang === "en" || !reason) return reason;
  if (lang === "zh") {
    if (reason === "Same venue") return "同一场馆";
    if (reason === "Nearby venue (<2 km)") return "附近场馆 (<2 km)";
    if (reason === "Same neighborhood (2-5 km)") return "同片区 (2-5 km)";
    if (reason === "Metro area (5-15 km)") return "同城范围 (5-15 km)";
    if (reason === "Flexible venue") return "场馆灵活";
    if (reason === "Exact skill match") return "水平完全一致";
    if (reason === "Skill within 1 tier") return "水平相差 1 级以内";
    if (reason === "Skill within 2 tiers") return "水平相差 2 级以内";
    if (reason === "Flexible format") return "赛制灵活";
    const ov = reason.match(/^(\d+)-min time overlap$/);
    if (ov) return `${ov[1]} 分钟时间重合`;
    const fmt = reason.match(/^Matching (.+) format$/);
    if (fmt) return `相同赛制 (${SLUG_TRANSLATIONS.zh[fmt[1]] || fmt[1]})`;
    const plan = reason.match(/^Same training plan \((.+)\)$/);
    if (plan) {
      const key = plan[1].replace(/\s+/g, "_");
      return `相同训练计划 (${SLUG_TRANSLATIONS.zh[key] || plan[1]})`;
    }
    return reason;
  }
  if (lang === "es") {
    if (reason === "Same venue") return "Misma instalación";
    if (reason === "Nearby venue (<2 km)") return "Instalación cercana (<2 km)";
    if (reason === "Same neighborhood (2-5 km)") return "Misma zona (2-5 km)";
    if (reason === "Metro area (5-15 km)") return "Área metropolitana (5-15 km)";
    if (reason === "Flexible venue") return "Lugar flexible";
    if (reason === "Exact skill match") return "Mismo nivel exacto";
    if (reason === "Skill within 1 tier") return "Nivel a 1 rango";
    if (reason === "Skill within 2 tiers") return "Nivel a 2 rangos";
    if (reason === "Flexible format") return "Formato flexible";
    const ov = reason.match(/^(\d+)-min time overlap$/);
    if (ov) return `${ov[1]} min de horario compartido`;
    const fmt = reason.match(/^Matching (.+) format$/);
    if (fmt) return `Formato ${SLUG_TRANSLATIONS.es[fmt[1]] || fmt[1]}`;
    const plan = reason.match(/^Same training plan \((.+)\)$/);
    if (plan) {
      const key = plan[1].replace(/\s+/g, "_");
      return `Mismo plan (${SLUG_TRANSLATIONS.es[key] || plan[1]})`;
    }
    return reason;
  }
  return reason;
}

function translateDistanceBand(band, lang) {
  if (lang === "en" || !band) return band;
  const map = {
    zh: {
      "Same venue": "同一场馆",
      "Flexible": "灵活地点",
      "Different venue": "不同场馆",
    },
    es: {
      "Same venue": "Mismo lugar",
      "Flexible": "Flexible",
      "Different venue": "Otro lugar",
    },
  };
  return map[lang]?.[band] || band;
}

window.RallyI18n = {
  I18N_DICTIONARY,
  SLUG_TRANSLATIONS,
  translateReason,
  translateDistanceBand,
};
