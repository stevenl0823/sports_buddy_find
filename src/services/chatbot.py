"""Grounded trilingual in-app assistant (English, Chinese, Spanish) for Rally & Rep.

Capabilities:
1. Answers real-time venue traffic / occupancy questions across specific gyms, courts,
   pickleball facilities, and golf courses using live 90-minute decaying check-in data.
2. Guides users through finding compatible sports/workout partners (0-100 scoring,
   skill tiers, time overlap, and same-day muscle-group splits).
3. Explains team runs, tee-time foursomes, doubles groups, and Buddy Network navigation.
4. Answers privacy, opt-in consent, and check-in expiration questions with zero PII/GPS leakage.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from src.models.schemas import (
    ChatIntent,
    ChatNavAction,
    ChatRequest,
    ChatResponse,
    MatchRequest,
    PublicVenue,
    SupportedLanguage,
)

if TYPE_CHECKING:
    from src.store import InMemoryStore

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_SPANISH_CHARS_RE = re.compile(r"[¿¡ñáéíóúü]", re.IGNORECASE)

_SPANISH_WORDS = {
    "hola",
    "como",
    "cómo",
    "donde",
    "dónde",
    "cancha",
    "canchas",
    "gimnasio",
    "trafico",
    "tráfico",
    "ocupacion",
    "ocupación",
    "companero",
    "compañero",
    "compañeros",
    "jugar",
    "entrenamiento",
    "baloncesto",
    "equipo",
    "privacidad",
    "ayuda",
    "cuánta",
    "gente",
    "tranquilo",
}

_SPORT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "pickleball": ("pickleball", "pickle ball", "pickle-ball", "paddle", "匹克球"),
    "workout": (
        "workout",
        "gym",
        "gyms",
        "fitness",
        "weights",
        "weightlifting",
        "leg day",
        "chest",
        "spotter",
        "健身",
        "健身房",
        "力量",
        "撸铁",
        "练腿",
        "练胸",
        "gimnasio",
        "gimnasios",
        "entrenamiento",
        "pesas",
        "pierna",
    ),
    "basketball": (
        "basketball",
        "hoops",
        "bball",
        "hardwood",
        "5v5",
        "3v3",
        "篮球",
        "篮球场",
        "baloncesto",
        "basquet",
        "básquet",
    ),
    "golf": (
        "golf",
        "course",
        "driving range",
        "foursome",
        "9-hole",
        "18-hole",
        "tee time",
        "高尔夫",
        "高尔夫球场",
        "campo de golf",
        "hoyos",
    ),
}

_VENUE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "court_01": ("court_01", "midtown hardwood", "hardwood pavilion", "中城篮球", "midtown court"),
    "court_02": ("court_02", "westside park", "westside hoops", "outdoor hoops", "西区篮球"),
    "golf_01": ("golf_01", "lakeside", "championship golf", "湖畔高尔夫"),
    "golf_02": ("golf_02", "pinecrest", "executive 9", "practice range", "松岭高尔夫"),
    "pb_01": ("pb_01", "harborview", "海港匹克球"),
    "pb_02": ("pb_02", "civic commons", "paddle courts", "市政匹克球"),
    "gym_01": ("gym_01", "ironworks", "barbell", "铁工厂", "铁工坊"),
    "gym_02": ("gym_02", "apex", "turf club", "conditioning", "巅峰健身"),
}

_TRAFFIC_KEYWORDS = (
    "traffic",
    "busy",
    "crowd",
    "crowded",
    "occupancy",
    "quiet",
    "quietest",
    "peak",
    "moderate",
    "full",
    "empty",
    "how many people",
    "headcount",
    "capacity",
    "live status",
    "人流",
    "人多",
    "人少",
    "拥挤",
    "热闹",
    "空闲",
    "忙不忙",
    "多少人",
    "几个人",
    "高峰",
    "实时",
    "场馆状态",
    "tráfico",
    "trafico",
    "ocupación",
    "ocupacion",
    "lleno",
    "gente",
    "concurrido",
    "tranquilo",
    "vacio",
    "vacío",
    "capacidad",
)

_PARTNER_KEYWORDS = (
    "find partner",
    "find a partner",
    "find buddy",
    "find a buddy",
    "match",
    "matching",
    "partner",
    "buddy",
    "buddies",
    "score",
    "skill",
    "play with",
    "train with",
    "workout with",
    "how to find",
    "找搭子",
    "找伙伴",
    "找球友",
    "匹配",
    "搭档",
    "怎么找",
    "如何找",
    "评分",
    "水平",
    "一起练",
    "一起打",
    "compañero",
    "companero",
    "compañeros",
    "pareja",
    "emparejar",
    "buscar",
    "encontrar",
    "puntaje",
    "nivel",
)

_TEAM_KEYWORDS = (
    "team",
    "squad",
    "session",
    "sessions",
    "open run",
    "team run",
    "foursome",
    "roster",
    "join",
    "host",
    "network",
    "crew",
    "teammate",
    "teammates",
    "组队",
    "团队",
    "队伍",
    "活动",
    "加入",
    "发起",
    "人脉",
    "好友网络",
    "队友",
    "equipo",
    "equipos",
    "grupo",
    "grupos",
    "sesión",
    "sesiones",
    "unirse",
    "organizar",
    "red",
)

_PRIVACY_KEYWORDS = (
    "privacy",
    "gps",
    "coordinate",
    "location sharing",
    "consent",
    "expire",
    "expiration",
    "90 min",
    "90-min",
    "ttl",
    "check in",
    "check-in",
    "checkin",
    "check out",
    "checkout",
    "safe",
    "隐私",
    "定位",
    "位置",
    "坐标",
    "签到",
    "签退",
    "过期",
    "90分钟",
    "安全",
    "授权",
    "privacidad",
    "ubicación",
    "ubicacion",
    "coordenadas",
    "consentimiento",
    "expira",
    "90 minutos",
    "registro",
    "check-in",
)

_SPORT_LABELS: dict[SupportedLanguage, dict[str, str]] = {
    "en": {
        "basketball": "Basketball",
        "golf": "Golf",
        "pickleball": "Pickleball",
        "workout": "Workout",
    },
    "zh": {
        "basketball": "篮球",
        "golf": "高尔夫",
        "pickleball": "匹克球",
        "workout": "健身训练",
    },
    "es": {
        "basketball": "Baloncesto",
        "golf": "Golf",
        "pickleball": "Pickleball",
        "workout": "Entrenamiento",
    },
}

_STATUS_LABELS: dict[SupportedLanguage, dict[str, str]] = {
    "en": {"QUIET": "QUIET (<40%)", "MODERATE": "MODERATE (40-75%)", "PEAK": "PEAK (>75%)"},
    "zh": {"QUIET": "空闲 (<40%)", "MODERATE": "适中 (40-75%)", "PEAK": "高峰 (>75%)"},
    "es": {"QUIET": "TRANQUILO (<40%)", "MODERATE": "MODERADO (40-75%)", "PEAK": "HORA PICO (>75%)"},
}


def detect_effective_language(message: str, requested_lang: SupportedLanguage) -> SupportedLanguage:
    """Auto-detect Chinese or Spanish query text, otherwise honor the UI language selection."""
    if _CJK_RE.search(message):
        return "zh"
    tokens = set(re.findall(r"[a-záéíóúüñ]+", message.lower()))
    if _SPANISH_CHARS_RE.search(message) or len(tokens & _SPANISH_WORDS) >= 1:
        return "es"
    return requested_lang


def _detect_sport_in_text(text_lower: str) -> str | None:
    for sport, keywords in _SPORT_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return sport
    return None


def _detect_venues_in_text(text_lower: str, all_venues: list[PublicVenue]) -> list[PublicVenue]:
    matched_ids: list[str] = []
    for vid, keywords in _VENUE_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            matched_ids.append(vid)
    for venue in all_venues:
        if venue.name.lower() in text_lower and venue.id not in matched_ids:
            matched_ids.append(venue.id)
    if not matched_ids:
        return []
    by_id = {v.id: v for v in all_venues}
    return [by_id[vid] for vid in matched_ids if vid in by_id]


def _classify_intent(text_lower: str, matched_venues: list[PublicVenue], matched_sport: str | None) -> ChatIntent:
    has_traffic = any(kw in text_lower for kw in _TRAFFIC_KEYWORDS)
    has_partner = any(kw in text_lower for kw in _PARTNER_KEYWORDS)
    has_team = any(kw in text_lower for kw in _TEAM_KEYWORDS)
    has_privacy = any(kw in text_lower for kw in _PRIVACY_KEYWORDS)

    if has_traffic or (matched_venues and not has_partner and not has_team):
        return "live_traffic"
    if has_privacy:
        return "privacy_info"
    if has_team:
        return "team_sessions"
    if has_partner:
        return "partner_guide"
    if matched_sport:
        return "live_traffic"
    return "app_overview"


def _follow_ups(lang: SupportedLanguage) -> list[str]:
    if lang == "zh":
        return [
            "现在匹克球场或健身房人多吗？",
            "怎么找到水平相近的运动搭子？",
            "目前有哪些可以加入的团队组队活动？",
            "签到定位隐私和90分钟自动过期是怎么工作的？",
        ]
    if lang == "es":
        return [
            "¿Cómo está el tráfico en vivo en las canchas de pickleball o gimnasios?",
            "¿Cómo encuentro un compañero de mi mismo nivel?",
            "¿Qué partidos en equipo están abiertos ahora?",
            "¿Cómo funciona la privacidad y el check-in de 90 minutos?",
        ]
    return [
        "How is live traffic at the pickleball courts or gyms right now?",
        "How do I find a compatible partner at my skill level?",
        "What open team runs or foursomes can I join?",
        "How do location privacy and 90-minute check-ins work?",
    ]


def generate_chat_response(request: ChatRequest, repo: InMemoryStore) -> ChatResponse:
    """Produce a deterministic, live-data-grounded assistant response in en, zh, or es."""
    lang = detect_effective_language(request.message, request.language)  # type: ignore[arg-type]
    text_lower = request.message.lower()

    all_venues = repo.list_public_venues()
    matched_sport = _detect_sport_in_text(text_lower)
    matched_venues = _detect_venues_in_text(text_lower, all_venues)
    intent = _classify_intent(text_lower, matched_venues, matched_sport)

    effective_sport = matched_sport or request.active_sport or "basketball"
    sport_label = _SPORT_LABELS[lang].get(effective_sport, effective_sport)

    # ------------------------------------------------------------------
    # 1. LIVE VENUE TRAFFIC / OCCUPANCY
    # ------------------------------------------------------------------
    if intent == "live_traffic":
        if matched_venues:
            target_venues = matched_venues
        elif matched_sport:
            target_venues = [v for v in all_venues if matched_sport in v.supported_sports]
        else:
            target_venues = all_venues

        sorted_by_quiet = sorted(target_venues, key=lambda v: (v.utilization_pct, v.active_count))
        quietest = sorted_by_quiet[0] if sorted_by_quiet else None

        lines: list[str] = []
        for v in target_venues:
            st_lbl = _STATUS_LABELS[lang][v.status]
            if lang == "zh":
                lines.append(f"• {v.name}（{v.area}）：当前 {v.active_count}/{v.capacity} 人（{v.utilization_pct}%）— {st_lbl}")
            elif lang == "es":
                lines.append(f"• {v.name} ({v.area}): {v.active_count}/{v.capacity} atletas activos ({v.utilization_pct}%) — {st_lbl}")
            else:
                lines.append(f"• {v.name} ({v.area}): {v.active_count}/{v.capacity} active ({v.utilization_pct}%) — {st_lbl}")

        venue_block = "\n".join(lines)
        if lang == "zh":
            rec = f"\n\n推荐错峰选择：{quietest.name} 目前最宽松（仅 {quietest.utilization_pct}% 容量）。所有签到满 90 分钟会自动过期。" if quietest else ""
            reply = f"以下是实时场馆人流状态（基于 90 分钟有效签到统计）：\n{venue_block}{rec}"
            actions = [
                ChatNavAction(label="查看实时场馆人流", target_tab="occupancy", sport=matched_sport),
                ChatNavAction(label=f"匹配{sport_label}伙伴", target_tab="matcher", sport=effective_sport),
            ]
        elif lang == "es":
            rec = (
                f"\n\nRecomendación con menos tráfico: {quietest.name} es la opción más tranquila ahora ({quietest.utilization_pct}% de capacidad). Los registros expiran automáticamente a los 90 minutos."
                if quietest
                else ""
            )
            reply = f"Aquí tienes el tráfico en vivo de las instalaciones (ventana activa de 90 min):\n{venue_block}{rec}"
            actions = [
                ChatNavAction(label="Abrir Ocupación en Vivo", target_tab="occupancy", sport=matched_sport),
                ChatNavAction(label=f"Buscar compañero de {sport_label}", target_tab="matcher", sport=effective_sport),
            ]
        else:
            rec = (
                f"\n\nBest off-peak pick right now: {quietest.name} ({quietest.utilization_pct}% full). Check-ins automatically expire after 90 minutes."
                if quietest
                else ""
            )
            reply = f"Here is the live venue traffic right now (90-minute active check-in window):\n{venue_block}{rec}"
            actions = [
                ChatNavAction(label="Open Live Occupancy", target_tab="occupancy", sport=matched_sport),
                ChatNavAction(label=f"Find {sport_label} Partners", target_tab="matcher", sport=effective_sport),
            ]

        return ChatResponse(
            reply=reply,
            language=lang,
            intent=intent,
            referenced_venues=target_venues,
            suggested_actions=actions,
            follow_up_prompts=_follow_ups(lang),
        )

    # ------------------------------------------------------------------
    # 2. HOW TO FIND A PARTNER & SCORING EXPLANATION
    # ------------------------------------------------------------------
    if intent == "partner_guide":
        sample_matches = repo.discover_enriched_matches(
            MatchRequest(
                requester_id=request.user_id,
                sport=effective_sport,
                skill_level=3,
                window="08:00-21:00",
            )
        )
        top_names = ", ".join(f"{m.display_name} ({m.score})" for m in sample_matches[:3])

        if lang == "zh":
            preview = f"\n\n当前社区中【{sport_label}】推荐搭档示例：{top_names}。" if top_names else ""
            reply = (
                f"在 Rally & Rep 寻找运动搭子只需 3 步：\n"
                f"1. 在顶部选择运动项目（篮球、高尔夫、匹克球或健身训练），并进入「寻找搭档」标签页。\n"
                f"2. 设置您的水平等级（1–5 级）、空闲时间段、偏好场馆以及当日计划（如 5v5、双打或健身部位如“腿部训练”）。\n"
                f"3. 点击「保存偏好并匹配最佳搭档」——系统按 0–100 分进行确定性匹配（水平接近 35 分 + 场馆/距离区间 25 分 + 时间重合 20 分 + 赛制/训练计划 20 分），点击「+ 连接伙伴」即可加入您的人脉网络！{preview}"
            )
            actions = [
                ChatNavAction(label=f"前往寻找{sport_label}搭档", target_tab="matcher", sport=effective_sport),
                ChatNavAction(label="查看团队组队活动", target_tab="sessions", sport=effective_sport),
            ]
        elif lang == "es":
            preview = f"\n\nCompañeros compatibles disponibles ahora en {sport_label}: {top_names}." if top_names else ""
            reply = (
                f"Cómo encontrar tu compañero ideal en 3 pasos:\n"
                f"1. Elige tu deporte arriba (Baloncesto, Golf, Pickleball o Entrenamiento) y abre la pestaña «Buscar Compañero».\n"
                f"2. Configura tu nivel (1–5), horario disponible, instalación preferida y formato o grupo muscular del día (por ejemplo, 5v5, dobles o Día de Pierna).\n"
                f"3. Haz clic en «Guardar y Buscar Compañeros»: nuestro algoritmo calcula un puntaje de 0–100 (Nivel 35 pts + Lugar/Distancia 25 pts + Tiempo compartido 20 pts + Formato/Plan 20 pts). ¡Luego pulsa «+ Conectar» para sumarlo a tu red!{preview}"
            )
            actions = [
                ChatNavAction(label=f"Buscar compañero de {sport_label}", target_tab="matcher", sport=effective_sport),
                ChatNavAction(label="Ver Partidos en Equipo", target_tab="sessions", sport=effective_sport),
            ]
        else:
            preview = f"\n\nCurrently active {sport_label} partners you can match with include: {top_names}." if top_names else ""
            reply = (
                f"Here is how to find a compatible sports or workout buddy in 3 steps:\n"
                f"1. Pick your sport at the top (Basketball, Golf, Pickleball, or Workout) and open the 'Find a Partner' tab.\n"
                f"2. Set your Skill Tier (1–5), Available Time Window, Preferred Venue, and Game Format or Muscle-Group Plan (such as 5v5, Doubles, 9-Hole, or Leg Day).\n"
                f"3. Click 'Save Preference & Find Compatible Buddies' — our algorithm ranks candidates from 0–100 (Skill Proximity 35 pts + Venue/Distance Band 25 pts + Time Overlap 20 pts + Format/Training Plan 20 pts). Click '+ Connect Buddy' on any card to add them to your network!{preview}"
            )
            actions = [
                ChatNavAction(label=f"Go to {sport_label} Matcher", target_tab="matcher", sport=effective_sport),
                ChatNavAction(label="Browse Team Runs", target_tab="sessions", sport=effective_sport),
            ]

        return ChatResponse(
            reply=reply,
            language=lang,
            intent=intent,
            suggested_actions=actions,
            follow_up_prompts=_follow_ups(lang),
        )

    # ------------------------------------------------------------------
    # 3. TEAM RUNS, TEE TIMES & BUDDY NETWORK
    # ------------------------------------------------------------------
    if intent == "team_sessions":
        sessions = repo.list_sessions(sport=matched_sport)
        if not sessions:
            sessions = repo.list_sessions()

        bullets: list[str] = []
        for s in sessions[:4]:
            open_spots = max(0, s.max_players - len(s.participant_ids))
            if lang == "zh":
                bullets.append(f"• {s.title}（{s.venue_name}，{s.window}）：已报名 {len(s.participant_ids)}/{s.max_players} 人，剩余 {open_spots} 个名额")
            elif lang == "es":
                bullets.append(f"• {s.title} ({s.venue_name}, {s.window}): {len(s.participant_ids)}/{s.max_players} jugadores ({open_spots} cupos libres)")
            else:
                bullets.append(f"• {s.title} ({s.venue_name}, {s.window}): {len(s.participant_ids)}/{s.max_players} players ({open_spots} spots open)")

        roster_text = "\n".join(bullets)
        if lang == "zh":
            reply = (
                f"您可以在「团队组队与人脉」标签页加入现有的多人球局/四人高尔夫/双打轮转/深蹲互助组，或点击「+ 发起组队」创建新活动：\n{roster_text}"
            )
            actions = [ChatNavAction(label="打开团队组队与人脉", target_tab="sessions", sport=matched_sport)]
        elif lang == "es":
            reply = (
                f"En la pestaña «Partidos en Equipo y Red» puedes unirte a grupos abiertos (5v5, foursomes de golf, dobles de pickleball o parejas de gimnasio) o publicar el tuyo:\n{roster_text}"
            )
            actions = [ChatNavAction(label="Abrir Partidos en Equipo", target_tab="sessions", sport=matched_sport)]
        else:
            reply = (
                f"In the 'Team Runs & Network' tab, you can join multi-player pickup runs, golf foursomes, pickleball doubles rotations, or gym spotter pairs—or click '+ Host a Squad / Run' to start your own:\n{roster_text}"
            )
            actions = [ChatNavAction(label="Open Team Runs & Network", target_tab="sessions", sport=matched_sport)]

        return ChatResponse(
            reply=reply,
            language=lang,
            intent=intent,
            suggested_actions=actions,
            follow_up_prompts=_follow_ups(lang),
        )

    # ------------------------------------------------------------------
    # 4. PRIVACY, CONSENT & 90-MINUTE CHECK-IN RULES
    # ------------------------------------------------------------------
    if intent == "privacy_info":
        if lang == "zh":
            reply = (
                "Rally & Rep 采用严格的隐私优先保护机制：\n"
                "• 默认关闭定位分享：您的场馆签到分享开关（location_sharing_enabled）默认关闭，需在「实时人流」页面主动开启后才可签到。\n"
                "• 零精确坐标泄露：系统绝不对外暴露原始 GPS 经纬度、邮箱、电话或历史行踪，仅展示场馆总人数及粗略距离区间（如“同一场馆”或“< 2 km”）。\n"
                "• 90 分钟自动过期：每次签到在 90 分钟后自动失效，您也可随时点击「立即签退」手动结束。"
            )
            actions = [ChatNavAction(label="管理签到隐私开关", target_tab="occupancy")]
        elif lang == "es":
            reply = (
                "Rally & Rep protege tu privacidad por diseño:\n"
                "• Consentimiento opcional (desactivado por defecto): El uso compartido de asistencia está apagado hasta que lo actives en «Ocupación en Vivo».\n"
                "• Cero exposición de GPS o datos privados: Nunca compartimos coordenadas exactas (lat/lng), correo, teléfono ni historial de visitas; solo conteos agregados y rangos aproximados (< 2 km).\n"
                "• Expiración automática en 90 min: Tu check-in caduca solo tras 90 minutos o al pulsar «Salir Ahora»."
            )
            actions = [ChatNavAction(label="Configurar Consentimiento", target_tab="occupancy")]
        else:
            reply = (
                "Rally & Rep enforces strict privacy-by-design guardrails:\n"
                "• Opt-In Only (Off by Default): Venue check-in sharing (`location_sharing_enabled`) starts disabled until you toggle it on in the 'Live Occupancy' tab.\n"
                "• Zero GPS or PII Exposure: Raw coordinates, email, phone, and check-in history are never returned—only aggregate venue headcounts and coarse distance bands (e.g., 'Same venue' or '< 2 km').\n"
                "• 90-Minute Auto-Expiry: Every check-in automatically expires after 90 minutes, or you can click 'Check Out Now' anytime."
            )
            actions = [ChatNavAction(label="Manage Check-In Privacy", target_tab="occupancy")]

        return ChatResponse(
            reply=reply,
            language=lang,
            intent=intent,
            suggested_actions=actions,
            follow_up_prompts=_follow_ups(lang),
        )

    # ------------------------------------------------------------------
    # 5. GENERAL APP OVERVIEW & NAVIGATION HELP
    # ------------------------------------------------------------------
    if lang == "zh":
        reply = (
            "您好！我是 Rally & Rep 运动助手，支持中文、English 和 Español。我可以帮您：\n"
            "1. 查询实时场馆人流：直接问我“现在匹克球场人多吗？”或“哪个健身房最空闲？”\n"
            "2. 寻找最佳运动搭档：在「寻找搭档」设置篮球、高尔夫、匹克球或健身训练偏好，获取 0–100 分匹配推荐。\n"
            "3. 加入团队活动与建立人脉：在「团队组队与人脉」报名多人球局或连接长期运动伙伴。"
        )
        actions = [
            ChatNavAction(label="寻找运动搭档", target_tab="matcher"),
            ChatNavAction(label="查看实时人流", target_tab="occupancy"),
            ChatNavAction(label="团队组队与人脉", target_tab="sessions"),
        ]
    elif lang == "es":
        reply = (
            "¡Hola! Soy el asistente de Rally & Rep (disponible en Español, English y 中文). Puedo ayudarte con:\n"
            "1. Tráfico en vivo: Pregúntame «¿Cómo está el tráfico en las canchas de pickleball o en el gimnasio?»\n"
            "2. Buscar compañero (0–100 pts): Filtra por Baloncesto, Golf, Pickleball o Entrenamiento según tu nivel, horario y rutina.\n"
            "3. Partidos en equipo y red: Únete a juegos grupales abiertos y guarda compañeros de confianza."
        )
        actions = [
            ChatNavAction(label="Buscar Compañero", target_tab="matcher"),
            ChatNavAction(label="Ocupación en Vivo", target_tab="occupancy"),
            ChatNavAction(label="Partidos en Equipo", target_tab="sessions"),
        ]
    else:
        reply = (
            "Hi! I'm your Rally & Rep Assistant (available in English, 中文, and Español). Here is how I can help:\n"
            "1. Live Venue Traffic: Ask me 'How busy are the pickleball courts?' or 'Which gym is quietest right now?'\n"
            "2. Find a Partner (0–100 Match): Match across Basketball, Golf, Pickleball, and Workout by skill tier, time window, and muscle-group plan.\n"
            "3. Team Runs & Network: Join open 5v5 runs, golf foursomes, doubles groups, or connect buddies to your network."
        )
        actions = [
            ChatNavAction(label="Find a Partner", target_tab="matcher"),
            ChatNavAction(label="Live Occupancy", target_tab="occupancy"),
            ChatNavAction(label="Team Runs & Network", target_tab="sessions"),
        ]

    return ChatResponse(
        reply=reply,
        language=lang,
        intent="app_overview",
        suggested_actions=actions,
        follow_up_prompts=_follow_ups(lang),
    )
