"""Typed domain and API schemas with privacy, consent, and validation guardrails."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

PRIMARY_SPORTS: tuple[str, ...] = ("basketball", "golf", "pickleball", "workout")
DAY_OF_WEEK_KEYS: tuple[str, ...] = (
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
)

SPORT_CATALOG: dict[str, dict[str, Any]] = {
    "basketball": {
        "label": "Basketball",
        "formats": ["5v5", "3v3", "2v2", "1v1", "shootaround"],
        "training_plans": [
            "full_court_run",
            "half_court_pickup",
            "shooting_drills",
            "ball_handling",
            "competitive_scrimmage",
        ],
        "default_team_size": 10,
    },
    "golf": {
        "label": "Golf",
        "formats": ["18-hole", "9-hole", "driving_range", "scramble_foursome"],
        "training_plans": [
            "casual_round",
            "low_handicap_pace",
            "short_game_chipping",
            "long_iron_range",
            "twilight_nine",
        ],
        "default_team_size": 4,
    },
    "pickleball": {
        "label": "Pickleball",
        "formats": ["doubles", "mixed_doubles", "singles", "open_play"],
        "training_plans": [
            "kitchen_dinking_drills",
            "third_shot_drop",
            "king_of_the_court",
            "social_rally",
            "tournament_prep",
        ],
        "default_team_size": 4,
    },
    "workout": {
        "label": "Workout",
        "formats": ["strength_pair", "hypertrophy_split", "hiit_circuit", "powerlifting_spotter", "cardio_pace"],
        "training_plans": [
            "chest_triceps",
            "back_biceps",
            "leg_day",
            "shoulders_arms",
            "full_body",
            "hiit_core",
        ],
        "default_team_size": 2,
    },
}

OccupancyStatus = Literal["QUIET", "MODERATE", "PEAK"]
DayOfWeek = Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
VenueType = Literal[
    "basketball_court",
    "golf_course",
    "pickleball_court",
    "workout_gym",
    "multi_sport",
]

_SPORT_ALIASES: dict[str, str] = {
    "pickle ball": "pickleball",
    "pickle-ball": "pickleball",
    "pickle_ball": "pickleball",
    "bball": "basketball",
    "hoops": "basketball",
    "gym": "workout",
    "fitness": "workout",
    "weightlifting": "workout",
}

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def normalize_sport(raw: str) -> str:
    """Normalize sport names (e.g., 'Pickle Ball' -> 'pickleball') and reject blank strings."""
    if not isinstance(raw, str) or not raw:
        raise ValueError("Sport must be a non-empty string")
    cleaned = " ".join(raw.strip().lower().split())
    if not cleaned:
        raise ValueError("Sport must not be empty")
    if cleaned in _SPORT_ALIASES:
        return _SPORT_ALIASES[cleaned]
    slug = re.sub(r"[\s\-]+", "_", cleaned)
    if not re.match(r"^[a-z0-9_]+$", slug):
        raise ValueError(f"Invalid sport identifier: {raw!r}")
    return slug


def parse_hhmm_to_minutes(hhmm: str) -> int:
    """Parse 'HH:MM' into minutes since 00:00 (allows 24:00 only as end-of-day)."""
    if not isinstance(hhmm, str) or not hhmm:
        raise ValueError("Time must be formatted as HH:MM")
    match = _TIME_RE.match(hhmm.strip())
    if not match:
        raise ValueError(f"Invalid time format {hhmm!r}; expected HH:MM")
    hours, minutes = int(match.group(1)), int(match.group(2))
    if hours == 24 and minutes == 0:
        return 1440
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise ValueError(f"Time out of valid 24-hour range: {hhmm!r}")
    return hours * 60 + minutes


def format_minutes_to_hhmm(total_minutes: int) -> str:
    """Format minutes since midnight as 'HH:MM'."""
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"


def parse_time_window(window: str | None = None, start_time: str | None = None, end_time: str | None = None) -> tuple[int, int, str]:
    """Validate and normalize a time window into (start_min, end_min, 'HH:MM-HH:MM').

    Enforces start < end (guards against inverted or zero-duration windows).
    """
    if window:
        parts = window.strip().split("-")
        if len(parts) != 2:
            raise ValueError(f"Invalid time window {window!r}; expected 'HH:MM-HH:MM'")
        start_min = parse_hhmm_to_minutes(parts[0])
        end_min = parse_hhmm_to_minutes(parts[1])
    elif start_time and end_time:
        start_min = parse_hhmm_to_minutes(start_time)
        end_min = parse_hhmm_to_minutes(end_time)
    else:
        raise ValueError("Either 'window' ('HH:MM-HH:MM') or both 'start_time' and 'end_time' are required")

    if start_min >= end_min:
        raise ValueError(
            f"Inverted or empty time window ({format_minutes_to_hhmm(start_min)}-{format_minutes_to_hhmm(end_min)}): "
            "start time must be strictly before end time"
        )
    canonical = f"{format_minutes_to_hhmm(start_min)}-{format_minutes_to_hhmm(end_min)}"
    return start_min, end_min, canonical


class SportPreference(BaseModel):
    """User's preference and current training plan for a sport."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    sport: str
    skill_level: int = Field(
        ...,
        ge=1,
        le=5,
        validation_alias=AliasChoices("skill_level", "skill"),
        description="Skill tier from 1 (Beginner) to 5 (Competitive)",
    )
    format: str | None = Field(
        default=None,
        validation_alias=AliasChoices("format", "game_format"),
        description="Preferred game format (e.g. 5v5, 18-hole, doubles, strength_pair)",
    )
    training_plan: str | None = Field(
        default=None,
        validation_alias=AliasChoices("training_plan", "workout_focus"),
        description="Specific day plan or muscle focus (e.g. leg_day, chest_triceps, short_game_chipping)",
    )
    window: str | None = Field(
        default=None,
        description="Preferred availability window in HH:MM-HH:MM format",
    )
    day_of_week: DayOfWeek = "monday"
    preferred_venue_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("preferred_venue_id", "venue_id", "venue"),
    )

    @field_validator("sport")
    @classmethod
    def _validate_sport(cls, value: str) -> str:
        return normalize_sport(value)

    @field_validator("format", "training_plan")
    @classmethod
    def _normalize_optional_tag(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @field_validator("window")
    @classmethod
    def _validate_optional_window(cls, value: str | None) -> str | None:
        if value is None:
            return None
        _, _, canonical = parse_time_window(window=value)
        return canonical


class UserProfile(BaseModel):
    """Internal user model.

    Privacy & Consent Guardrails:
    - `location_sharing_enabled` strictly defaults to `False` (explicit opt-in required).
    - Raw GPS (`lat`, `lng`) and contact PII (`email`, `phone`) are marked `exclude=True`
      so serialization never leaks sensitive data.
    """

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str = Field(..., min_length=1)
    display_name: str = Field(..., min_length=1, max_length=80)
    bio: str = Field(default="", max_length=280)
    home_area: str = Field(default="Downtown", max_length=80)
    location_sharing_enabled: bool = Field(default=False)
    preferences: list[SportPreference] = Field(default_factory=list)
    network_user_ids: list[str] = Field(default_factory=list)

    # Sensitive internal-only fields — NEVER serialized to public API responses
    email: str | None = Field(default=None, exclude=True, repr=False)
    phone: str | None = Field(default=None, exclude=True, repr=False)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0, exclude=True, repr=False)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0, exclude=True, repr=False)


class PublicUserProfile(BaseModel):
    """Sanitized public representation of a user profile (zero GPS/PII/check-in history)."""

    id: str
    display_name: str
    bio: str
    home_area: str
    location_sharing_enabled: bool
    preferences: list[SportPreference]
    network_count: int = 0

    @classmethod
    def from_user(cls, user: UserProfile) -> PublicUserProfile:
        return cls(
            id=user.id,
            display_name=user.display_name,
            bio=user.bio,
            home_area=user.home_area,
            location_sharing_enabled=user.location_sharing_enabled,
            preferences=user.preferences,
            network_count=len(user.network_user_ids),
        )


class UserCreateRequest(BaseModel):
    """Payload to register or onboard a user profile."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str | None = None
    display_name: str = Field(..., min_length=1, max_length=80)
    bio: str = Field(default="", max_length=280)
    home_area: str = Field(default="Downtown", max_length=80)
    location_sharing_enabled: bool = Field(default=False)
    preferences: list[SportPreference] = Field(default_factory=list)
    email: str | None = None
    phone: str | None = None
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0)


class UserPreferencesUpdate(BaseModel):
    """Payload to update a user's sport preferences and location-sharing consent."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    location_sharing_enabled: bool | None = None
    home_area: str | None = Field(default=None, max_length=80)
    bio: str | None = Field(default=None, max_length=280)
    preferences: list[SportPreference] | None = None


class Venue(BaseModel):
    """Internal sports venue schema. Raw coordinates are kept internal for distance-band calculation."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1, max_length=120)
    venue_type: VenueType = "multi_sport"
    supported_sports: list[str] = Field(default_factory=list)
    area: str = Field(default="Central", max_length=80)
    capacity: int = Field(..., gt=0, description="Maximum active athlete capacity (must be > 0)")
    amenities: list[str] = Field(default_factory=list)
    operating_hours: dict[str, str | None] = Field(default_factory=dict)
    hours_is_estimate: bool = True

    # Internal-only coordinates used exclusively for coarse distance-band calculation
    lat: float | None = Field(default=None, ge=-90.0, le=90.0, exclude=True, repr=False)
    lng: float | None = Field(default=None, ge=-180.0, le=180.0, exclude=True, repr=False)

    @field_validator("operating_hours")
    @classmethod
    def _validate_operating_hours(cls, hours: dict[str, str | None]) -> dict[str, str | None]:
        for day, window in hours.items():
            if day not in DAY_OF_WEEK_KEYS:
                raise ValueError(f"Invalid operating-hours weekday: {day}")
            if window is not None:
                parse_time_window(window=window)
        return hours

    @field_validator("supported_sports")
    @classmethod
    def _normalize_sports(cls, values: list[str]) -> list[str]:
        return [normalize_sport(v) for v in values]


class PublicVenue(BaseModel):
    """Public venue metadata with optional live occupancy snapshot (never exposes raw lat/lng)."""

    id: str
    name: str
    venue_type: VenueType
    supported_sports: list[str]
    area: str
    capacity: int
    amenities: list[str]
    operating_hours: dict[str, str | None] = Field(default_factory=dict)
    hours_is_estimate: bool = True
    active_count: int = 0
    utilization_pct: int = 0
    status: OccupancyStatus = "QUIET"


class VenueCheckIn(BaseModel):
    """Internal check-in record with 90-minute automatic TTL and manual checkout support."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str = Field(..., min_length=1)
    venue_id: str = Field(..., min_length=1)
    user_id: str = Field(..., min_length=1, exclude=True, repr=False)
    sport: str | None = None
    activity_plan: str | None = None
    checked_in_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    checked_out_at: datetime | None = None

    @field_validator("sport")
    @classmethod
    def _validate_optional_sport(cls, value: str | None) -> str | None:
        return normalize_sport(value) if value is not None else None


class CheckInCreate(BaseModel):
    """Request payload for `POST /checkins`."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    venue_id: str = Field(..., min_length=1)
    user_id: str = Field(..., min_length=1)
    sport: str | None = None
    activity_plan: str | None = None
    consent_location_sharing: bool | None = Field(
        default=None,
        description="Explicit opt-in flag that can enable location sharing during check-in",
    )

    @field_validator("sport")
    @classmethod
    def _validate_optional_sport(cls, value: str | None) -> str | None:
        return normalize_sport(value) if value is not None else None


class CheckInResponse(BaseModel):
    """Privacy-safe response returned upon check-in or checkout."""

    id: str
    venue_id: str
    sport: str | None = None
    activity_plan: str | None = None
    checked_in_at: datetime
    expires_at: datetime
    checked_out_at: datetime | None = None
    active: bool


class VenueOccupancyResponse(BaseModel):
    """Live occupancy summary for `GET /venues/{id}/occupancy`."""

    venue_id: str
    venue_name: str
    capacity: int
    active_count: int
    utilization_pct: int
    status: OccupancyStatus
    window_minutes: int = 90
    active_sports_breakdown: dict[str, int] = Field(default_factory=dict)


class MatchCandidate(BaseModel):
    """Candidate availability and sport specification for deterministic partner matching."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    candidate_id: str = Field(
        ...,
        min_length=1,
        validation_alias=AliasChoices("candidate_id", "user_id", "id"),
    )
    display_name: str | None = None
    sport: str
    skill_level: int = Field(
        ...,
        ge=1,
        le=5,
        validation_alias=AliasChoices("skill_level", "skill"),
    )
    window: str | None = None
    day_of_week: DayOfWeek = "monday"
    start_time: str | None = None
    end_time: str | None = None
    venue_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("venue_id", "venue"),
    )
    format: str | None = Field(
        default=None,
        validation_alias=AliasChoices("format", "game_format"),
    )
    training_plan: str | None = Field(
        default=None,
        validation_alias=AliasChoices("training_plan", "workout_focus"),
    )
    home_area: str | None = None
    distance_km: float | None = Field(default=None, ge=0.0, exclude=True, repr=False)

    @field_validator("sport")
    @classmethod
    def _validate_sport(cls, value: str) -> str:
        return normalize_sport(value)

    @model_validator(mode="after")
    def _normalize_window(self) -> MatchCandidate:
        _, _, canonical = parse_time_window(
            window=self.window,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        self.window = canonical
        parts = canonical.split("-")
        self.start_time, self.end_time = parts[0], parts[1]
        return self

    def window_bounds(self) -> tuple[int, int]:
        start_min, end_min, _ = parse_time_window(window=self.window)
        return start_min, end_min


class MatchRequest(BaseModel):
    """Partner search request for `POST /matches/search`."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    requester_id: str | None = Field(default=None)
    sport: str
    skill_level: int = Field(
        ...,
        ge=1,
        le=5,
        validation_alias=AliasChoices("skill_level", "skill"),
    )
    window: str | None = None
    day_of_week: DayOfWeek = "monday"
    start_time: str | None = None
    end_time: str | None = None
    venue_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("venue_id", "venue"),
    )
    format: str | None = Field(
        default=None,
        validation_alias=AliasChoices("format", "game_format"),
    )
    training_plan: str | None = Field(
        default=None,
        validation_alias=AliasChoices("training_plan", "workout_focus"),
    )
    candidates: list[MatchCandidate] | None = Field(
        default=None,
        description="Optional candidate pool; if omitted, searches registered candidates in the app store",
    )

    @field_validator("sport")
    @classmethod
    def _validate_sport(cls, value: str) -> str:
        return normalize_sport(value)

    @model_validator(mode="after")
    def _normalize_window(self) -> MatchRequest:
        _, _, canonical = parse_time_window(
            window=self.window,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        self.window = canonical
        parts = canonical.split("-")
        self.start_time, self.end_time = parts[0], parts[1]
        return self

    def window_bounds(self) -> tuple[int, int]:
        start_min, end_min, _ = parse_time_window(window=self.window)
        return start_min, end_min


class MatchItem(BaseModel):
    """Strict output schema required for each match candidate."""

    candidate_id: str
    score: int = Field(..., ge=0, le=100)
    overlap_minutes: int = Field(..., ge=0)
    match_reasons: list[str]


class EnrichedMatchItem(MatchItem):
    """Extended UI match card payload (adds public profile tags & coarse distance band; zero GPS/PII)."""

    display_name: str
    home_area: str
    skill_level: int
    window: str
    day_of_week: DayOfWeek = "monday"
    venue_name: str | None = None
    distance_band: str
    format: str | None = None
    training_plan: str | None = None
    in_network: bool = False


class TeamSession(BaseModel):
    """Multi-player pickup run, golf foursome, doubles rotation, or workout partner session."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    id: str
    title: str = Field(..., min_length=3, max_length=120)
    sport: str
    format: str
    training_plan: str | None = None
    venue_id: str
    venue_name: str
    window: str
    day_of_week: DayOfWeek = "monday"
    skill_min: int = Field(default=1, ge=1, le=5)
    skill_max: int = Field(default=5, ge=1, le=5)
    max_players: int = Field(..., ge=2, le=30)
    host_user_id: str
    participant_ids: list[str] = Field(default_factory=list)
    participant_names: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=240)

    @field_validator("sport")
    @classmethod
    def _validate_sport(cls, value: str) -> str:
        return normalize_sport(value)

    @model_validator(mode="after")
    def _validate_bounds(self) -> TeamSession:
        _, _, canonical = parse_time_window(window=self.window)
        self.window = canonical
        if self.skill_min > self.skill_max:
            raise ValueError("skill_min cannot exceed skill_max")
        return self

    @property
    def open_spots(self) -> int:
        return max(0, self.max_players - len(self.participant_ids))


class TeamSessionCreate(BaseModel):
    """Request payload to host a new team run or group workout."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    title: str = Field(..., min_length=3, max_length=120)
    sport: str
    format: str
    training_plan: str | None = None
    venue_id: str
    window: str
    day_of_week: DayOfWeek = "monday"
    skill_min: int = Field(default=1, ge=1, le=5)
    skill_max: int = Field(default=5, ge=1, le=5)
    max_players: int = Field(default=4, ge=2, le=30)
    host_user_id: str
    notes: str = Field(default="", max_length=240)


class TeamSessionJoinRequest(BaseModel):
    """Request payload to join or leave a team session."""

    user_id: str = Field(..., min_length=1)


class BuddyConnectRequest(BaseModel):
    """Request payload to connect two athletes in each other's sports buddy network."""

    user_id: str = Field(..., min_length=1)
    buddy_id: str = Field(..., min_length=1)


SupportedLanguage = Literal["en", "zh", "es"]
SUPPORTED_LANGUAGES: tuple[SupportedLanguage, ...] = ("en", "zh", "es")

_LANG_ALIASES: dict[str, SupportedLanguage] = {
    "en": "en",
    "en-us": "en",
    "en-gb": "en",
    "english": "en",
    "zh": "zh",
    "zh-cn": "zh",
    "zh-tw": "zh",
    "zh-hans": "zh",
    "chinese": "zh",
    "中文": "zh",
    "es": "es",
    "es-es": "es",
    "es-mx": "es",
    "spanish": "es",
    "español": "es",
    "espanol": "es",
}


def normalize_language(raw: str | None) -> SupportedLanguage:
    """Normalize language identifiers to 'en', 'zh', or 'es'."""
    if raw is None:
        return "en"
    key = raw.strip().lower()
    if key in _LANG_ALIASES:
        return _LANG_ALIASES[key]
    raise ValueError(f"Unsupported language {raw!r}; expected one of {SUPPORTED_LANGUAGES}")


ChatIntent = Literal[
    "live_traffic",
    "partner_guide",
    "team_sessions",
    "privacy_info",
    "app_overview",
]


class ChatNavAction(BaseModel):
    """Clickable in-app navigation chip returned by the assistant."""

    label: str
    target_tab: Literal["matcher", "occupancy", "sessions"]
    sport: str | None = None


class ChatRequest(BaseModel):
    """Request payload for `POST /chat`."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    message: str = Field(..., min_length=1, max_length=600)
    language: str = Field(default="en")
    user_id: str | None = Field(default="u_me")
    active_sport: str | None = Field(default=None)

    @field_validator("message")
    @classmethod
    def _validate_non_blank_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Chat message must not be blank")
        return cleaned

    @field_validator("language")
    @classmethod
    def _validate_language(cls, value: str) -> SupportedLanguage:
        return normalize_language(value)

    @field_validator("active_sport")
    @classmethod
    def _validate_active_sport(cls, value: str | None) -> str | None:
        return normalize_sport(value) if value else None


class ChatResponse(BaseModel):
    """Privacy-safe assistant reply grounded in live venue occupancy and app workflows."""

    reply: str
    language: SupportedLanguage
    intent: ChatIntent
    referenced_venues: list[PublicVenue] = Field(default_factory=list)
    suggested_actions: list[ChatNavAction] = Field(default_factory=list)
    follow_up_prompts: list[str] = Field(default_factory=list)
