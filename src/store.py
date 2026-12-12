"""In-memory repository seeded with realistic venues, athletes, check-ins, and team sessions."""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from src.database import PlayerDatabase
from src.models.schemas import (
    SPORT_CATALOG,
    CheckInCreate,
    CheckInResponse,
    EnrichedMatchItem,
    MatchCandidate,
    MatchItem,
    MatchRequest,
    PublicUserProfile,
    PublicVenue,
    SportPreference,
    TeamSession,
    TeamSessionCreate,
    UserCreateRequest,
    UserPreferencesUpdate,
    UserProfile,
    Venue,
    VenueCheckIn,
    VenueOccupancyResponse,
    normalize_sport,
    parse_time_window,
)
from src.services.matcher import evaluate_candidate, search_matches
from src.services.occupancy import (
    CHECKIN_TTL,
    checkin_expires_at,
    compute_venue_occupancy,
    ensure_utc,
    is_checkin_active,
)


class KeyNotFoundError(KeyError):
    """Raised when a requested entity ID does not exist."""


class ConsentRequiredError(PermissionError):
    """Raised when a check-in is attempted while location sharing consent is disabled."""


class DuplicateUserError(ValueError):
    """Raised when registration would overwrite an existing profile."""


class SessionCapacityError(ValueError):
    """Raised when attempting to join a full team session."""


class InMemoryStore:
    """Thread-safe application state store with privacy-safe query helpers."""

    def __init__(
        self,
        seed: bool = True,
        database_path: str | Path | None = None,
        *,
        demo_data: bool = True,
        project_id: str | None = None,
        database_url: str | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._demo_data = demo_data
        if database_url is not None and (database_path is not None or demo_data or not project_id):
            raise ValueError("PostgreSQL requires a Firebase project and a separate account database.")
        self._revision: int | None = None
        scope = "demo" if demo_data else f"accounts:{project_id or ''}"
        self._database = PlayerDatabase(database_path, database_url, scope)
        self.venues: dict[str, Venue] = {}
        self.users: dict[str, UserProfile] = {}
        self.checkins: dict[str, VenueCheckIn] = {}
        self.sessions: dict[str, TeamSession] = {}
        if seed:
            self.reset_to_seed()
        with self._access():
            if self._database.pool is None:
                self._restore_persisted_state()

    @contextmanager
    def _access(self) -> Iterator[None]:
        """Keep writes atomic and refresh indexes across overlapping Render deploys."""
        with self._lock:
            db = self._database
            if db.pool is None:
                with db.transaction():
                    yield
                return
            # Rows can be shared by two processes during rollout. One lock per
            # operation also serializes capacity checks, joins and consent changes.
            committed = False
            try:
                with db.transaction():
                    revision = db.execute(
                        "SELECT revision FROM app_scope WHERE id=1 FOR UPDATE"
                    ).fetchone()[0]
                    if self._revision != revision:
                        self.users.clear()
                        self.sessions.clear()
                        self.checkins.clear()
                        self._restore_persisted_state()
                    yield
                    if db.changed:
                        db.execute("UPDATE app_scope SET revision=revision+1 WHERE id=1")
                        revision += 1
                self._revision = revision
                committed = True
            finally:
                if not committed:
                    # A failed commit or aborted operation must never leave local
                    # state visible as if it had reached the database.
                    self._revision = None

    def _restore_persisted_state(self) -> None:
        """Restore users, sessions, connections and unexpired check-ins."""
        with self._lock:
            for (payload,) in self._database.execute("SELECT payload FROM users"):
                user = UserProfile.model_validate_json(payload)
                self.users[user.id] = user
            for user_id, payload in self._database.execute(
                "SELECT user_id, payload FROM active_checkins"
            ):
                # VenueCheckIn excludes user_id from serialized API data.
                record = VenueCheckIn(user_id=user_id, **json.loads(payload))
                self.checkins[record.id] = record
            self._prune_expired_checkins(datetime.now(UTC))
            for (payload,) in self._database.execute("SELECT payload FROM team_sessions"):
                session = TeamSession.model_validate_json(payload)
                self.sessions[session.id] = session
            for user_id, buddy_id in self._database.execute(
                "SELECT user_id, buddy_id FROM buddy_connections"
            ):
                user = self.users.get(user_id)
                if user is not None and buddy_id in self.users and buddy_id not in user.network_user_ids:
                    user.network_user_ids.append(buddy_id)

    def _persist_user(self, user: UserProfile) -> None:
        self._database.execute(
            """
            INSERT INTO users (id, payload) VALUES (?, ?)
            ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
            """,
            (user.id, user.model_dump_json()),
        )
        if not user.location_sharing_enabled:
            self._database.execute(
                "DELETE FROM active_checkins WHERE user_id = ?", (user.id,)
            )
        if not user.location_sharing_enabled:
            self._forget_checkins(user.id)

    def _persist_session(self, session: TeamSession) -> None:
        self._database.execute(
            """
            INSERT INTO team_sessions (id, payload) VALUES (?, ?)
            ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
            """,
            (session.id, session.model_dump_json()),
        )

    def close(self) -> None:
        """Close the local database or the PostgreSQL pool."""
        with self._lock:
            self._database.close()

    def reset_to_seed(self, reference_now: datetime | None = None) -> None:
        """Populate realistic demo data across Basketball, Golf, Pickleball, and Workout."""
        with self._lock:
            now = reference_now or datetime.now(UTC)
            self.venues.clear()
            self.users.clear()
            self.checkins.clear()
            self.sessions.clear()

            all_week = {day: "06:00-20:00" for day in (
                "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"
            )}
            gym_hours = {
                **{day: "05:00-22:00" for day in (
                    "monday", "tuesday", "wednesday", "thursday", "friday"
                )},
                "saturday": "06:00-20:00",
                "sunday": "06:00-20:00",
            }
            uom_hours = {
                "monday": "05:30-22:00",
                "tuesday": "05:30-22:00",
                "wednesday": "05:30-22:00",
                "thursday": "05:30-22:00",
                "friday": "05:30-20:00",
                "saturday": "09:00-18:00",
                "sunday": "13:00-18:00",
            }
            lifetime_hours = {
                "monday": "04:00-24:00",
                "tuesday": "04:00-24:00",
                "wednesday": "04:00-24:00",
                "thursday": "04:00-24:00",
                "friday": "04:00-22:00",
                "saturday": "05:00-22:00",
                "sunday": "05:00-22:00",
            }
            crunch_hours = {
                "monday": "05:00-24:00",
                "tuesday": "00:00-24:00",
                "wednesday": "00:00-24:00",
                "thursday": "00:00-24:00",
                "friday": "00:00-23:00",
                "saturday": "07:00-21:00",
                "sunday": "07:00-21:00",
            }
            always_open = {day: "00:00-24:00" for day in all_week}

            def venue(
                venue_id: str,
                name: str,
                venue_type: str,
                sports: list[str],
                area: str,
                capacity: int,
                lat: float,
                lng: float,
                hours: dict[str, str | None],
                estimate: bool = True,
            ) -> Venue:
                return Venue(
                    id=venue_id,
                    name=name,
                    venue_type=venue_type,
                    supported_sports=sports,
                    area=area,
                    capacity=capacity,
                    amenities=["Public facility", "Check current schedule before visiting"],
                    lat=lat,
                    lng=lng,
                    operating_hours=hours,
                    hours_is_estimate=estimate,
                )

            seeded_venues = [
                venue("court_01", "R. Brad Martin Student Wellness Center", "basketball_court",
                      ["basketball"], "University District", 20, 35.1186, -89.9380, uom_hours),
                venue("court_02", "Overton Park Basketball Courts", "basketball_court",
                      ["basketball"], "Midtown", 16, 35.1353, -89.9946, all_week),
                venue("golf_01", "Overton Park 9", "golf_course", ["golf"], "Midtown",
                      36, 35.1353, -89.9946, all_week),
                venue("golf_02", "Galloway Golf Course", "golf_course", ["golf"], "East Memphis",
                      20, 35.1375, -89.8705, all_week),
                venue("golf_03", "The Links at Audubon", "golf_course", ["golf"], "East Memphis",
                      24, 35.1030, -89.8710, all_week),
                venue("golf_04", "Wedgewood Golf Club", "golf_course", ["golf"], "Olive Branch",
                      36, 34.95544, -89.89699, all_week),
                venue("golf_05", "Brownstone Country Club and Resort", "golf_course", ["golf"],
                      "Marion", 36, 35.19672, -90.20498, all_week),
                venue("golf_06", "Southaven Golf Center", "golf_course", ["golf"], "Southaven",
                      20, 34.99042, -89.97395, all_week),
                venue("golf_07", "Orgill Golf Course", "golf_course", ["golf"], "Millington",
                      24, 35.33166, -89.89458, all_week),
                venue("golf_08", "Timber Truss Golf Course", "golf_course", ["golf"], "Olive Branch",
                      36, 34.98118, -89.82318, all_week),
                venue("golf_09", "Lakeland Golf Club", "golf_course", ["golf"], "Lakeland",
                      24, 35.21497, -89.74649, all_week),
                venue("golf_10", "Forest Hill Golf Course", "golf_course", ["golf"], "Drummonds",
                      24, 35.4674, -89.95634, all_week),
                venue("pb_01", "University of Memphis Sports Complex Pickleball Courts",
                      "pickleball_court", ["pickleball"], "University District", 16, 35.1145,
                      -89.9360, uom_hours),
                venue("pb_02", "Memphis Neighborhood Pickleball Courts", "pickleball_court",
                      ["pickleball"], "Memphis", 12, 35.1495, -90.0490, all_week),
                venue("gym_01", "R. Brad Martin Student Wellness Center", "workout_gym",
                      ["workout"], "University District", 24, 35.1186, -89.9380, uom_hours),
                venue("gym_02", "University of Memphis Sports Complex", "multi_sport",
                      ["workout", "basketball", "pickleball"], "University District", 25, 35.1145,
                      -89.9360, uom_hours),
                venue("gym_03", "Life Time Collierville", "workout_gym", ["workout"],
                      "Collierville", 40, 35.0544438, -89.7308349, lifetime_hours, False),
                venue("gym_04", "Crunch Fitness - White Station", "workout_gym", ["workout"],
                      "East Memphis", 30, 35.1050, -89.8880, crunch_hours, False),
                venue("gym_05", "Planet Fitness - Memphis Summer Ave", "workout_gym",
                      ["workout"], "Summer Ave", 24, 35.1495772, -89.9045018, gym_hours),
                venue("gym_06", "Planet Fitness - Memphis Midtown", "workout_gym",
                      ["workout"], "Midtown", 24, 35.142372, -90.0061508, gym_hours),
                venue("gym_07", "Planet Fitness - Memphis Village Plaza", "workout_gym",
                      ["workout"], "South Memphis", 24, 35.0613029, -89.9083167, gym_hours),
                venue("gym_08", "Planet Fitness - Bartlett", "workout_gym",
                      ["workout"], "Bartlett", 24, 35.2053025, -89.8718618, gym_hours),
                venue("gym_09", "Planet Fitness - Memphis Whitehaven", "workout_gym",
                      ["workout"], "Whitehaven", 24, 35.036375, -90.023929, gym_hours),
                venue("gym_10", "Planet Fitness - Germantown", "workout_gym",
                      ["workout"], "Germantown", 24, 35.094288, -89.80381, gym_hours, False),
                venue("gym_11", "Planet Fitness - Memphis Winchester Rd", "workout_gym",
                      ["workout"], "Winchester Rd", 24, 35.0510318, -89.8264846, gym_hours),
                venue("gym_12", "Planet Fitness - Cordova", "workout_gym",
                      ["workout"], "Cordova", 24, 35.1763342, -89.7914507, gym_hours),
                venue("gym_13", "Planet Fitness - Olive Branch", "workout_gym",
                      ["workout"], "Olive Branch", 24, 34.9614584, -89.8971859, gym_hours),
                venue("gym_14", "Planet Fitness - Horn Lake", "workout_gym",
                      ["workout"], "Horn Lake", 24, 34.9614596, -90.0452904, gym_hours),
                venue("gym_15", "Planet Fitness - Millington", "workout_gym",
                      ["workout"], "Millington", 24, 35.3521036, -89.9009098, gym_hours),
                venue("gym_16", "ATC Fitness - Arlington", "workout_gym", ["workout"],
                      "Arlington", 24, 35.2915602, -89.6728784, always_open, False),
                venue("gym_17", "ATC Fitness - Bartlett", "workout_gym", ["workout"],
                      "Bartlett", 24, 35.2073597, -89.8418697, always_open, False),
                venue("gym_18", "ATC Fitness - Collierville", "workout_gym", ["workout"],
                      "Collierville", 24, 35.0490135, -89.6956398, always_open, False),
                venue("gym_19", "ATC Fitness - Cordova", "workout_gym", ["workout"],
                      "Cordova", 24, 35.1528149, -89.7923068, always_open, False),
                venue("gym_20", "ATC Fitness - East Memphis", "workout_gym", ["workout"],
                      "East Memphis", 24, 35.0703356, -89.8442464, always_open, False),
                venue("gym_21", "ATC Fitness - Exeter", "workout_gym", ["workout"],
                      "Germantown", 24, 35.0928484, -89.8041029, always_open, False),
                venue("gym_22", "ATC Fitness - Forest Hill", "workout_gym", ["workout"],
                      "Germantown", 24, 35.0656756, -89.7581623, always_open, False),
            ]
            for v in seeded_venues:
                self.venues[v.id] = v

            if not self._demo_data:
                return

            # Default interactive user ("You"): location_sharing_enabled MUST default to False!
            seeded_users = [
                UserProfile(
                    id="u_me",
                    display_name="Jordan Chen",
                    bio="Evening hooper, weekend 18-hole golfer, and push/pull/legs lifter looking for consistent training partners.",
                    home_area="Midtown",
                    location_sharing_enabled=False,
                    preferences=[
                        SportPreference(
                            sport="basketball",
                            skill_level=3,
                            format="5v5",
                            training_plan="full_court_run",
                            window="18:00-20:00",
                            preferred_venue_id="court_01",
                        ),
                        SportPreference(
                            sport="workout",
                            skill_level=3,
                            format="hypertrophy_split",
                            training_plan="leg_day",
                            window="17:30-19:00",
                            day_of_week="monday",
                            preferred_venue_id="gym_01",
                        ),
                        SportPreference(
                            sport="pickleball",
                            skill_level=3,
                            format="doubles",
                            training_plan="kitchen_dinking_drills",
                            window="09:00-11:00",
                            preferred_venue_id="pb_01",
                        ),
                        SportPreference(
                            sport="golf",
                            skill_level=2,
                            format="9-hole",
                            training_plan="twilight_nine",
                            window="15:30-18:00",
                            preferred_venue_id="golf_02",
                        ),
                    ],
                    network_user_ids=["u_marcus", "u_elena"],
                    email="jordan.private@example.com",
                    phone="+1-555-0100",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_marcus",
                    display_name="Marcus Vance",
                    bio="Point guard who loves uptempo 5v5 full-court runs and spacing.",
                    home_area="Midtown",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="basketball",
                            skill_level=4,
                            format="5v5",
                            training_plan="full_court_run",
                            window="18:30-20:30",
                            preferred_venue_id="court_01",
                        ),
                        SportPreference(
                            sport="workout",
                            skill_level=4,
                            format="strength_pair",
                            training_plan="chest_triceps",
                            window="17:00-18:30",
                            preferred_venue_id="gym_01",
                        ),
                    ],
                    network_user_ids=["u_me"],
                    email="marcus.private@example.com",
                    phone="+1-555-0101",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_devon",
                    display_name="Devon Brooks",
                    bio="Wing defender; always down for 5v5 or 3v3 after work.",
                    home_area="Westside",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="basketball",
                            skill_level=3,
                            format="5v5",
                            training_plan="full_court_run",
                            window="18:00-20:00",
                            day_of_week="monday",
                            preferred_venue_id="court_01",
                        )
                    ],
                    email="devon.private@example.com",
                    phone="+1-555-0102",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_kyle",
                    display_name="Kyle Nakamura",
                    bio="3-point shooter working on off-dribble drills and half-court 3v3.",
                    home_area="Westside",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="basketball",
                            skill_level=2,
                            format="3v3",
                            training_plan="half_court_pickup",
                            window="17:30-19:30",
                            preferred_venue_id="court_02",
                        )
                    ],
                    email="kyle.private@example.com",
                    phone="+1-555-0103",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_elena",
                    display_name="Elena Rostova",
                    bio="Consistent PPL lifter. Looking for a reliable squat/leg-day spotter.",
                    home_area="Midtown",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="workout",
                            skill_level=3,
                            format="hypertrophy_split",
                            training_plan="leg_day",
                            window="17:30-19:00",
                            preferred_venue_id="gym_01",
                        ),
                        SportPreference(
                            sport="pickleball",
                            skill_level=3,
                            format="doubles",
                            training_plan="social_rally",
                            window="09:30-11:30",
                            preferred_venue_id="pb_01",
                        ),
                    ],
                    network_user_ids=["u_me"],
                    email="elena.private@example.com",
                    phone="+1-555-0104",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_samir",
                    display_name="Samir Patel",
                    bio="Bench & incline hypertrophy sessions + Saturday morning pickleball.",
                    home_area="East Memphis",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="workout",
                            skill_level=3,
                            format="hypertrophy_split",
                            training_plan="chest_triceps",
                            window="18:00-19:30",
                            preferred_venue_id="gym_01",
                        ),
                        SportPreference(
                            sport="pickleball",
                            skill_level=4,
                            format="doubles",
                            training_plan="kitchen_dinking_drills",
                            window="09:00-11:00",
                            preferred_venue_id="pb_01",
                        ),
                    ],
                    email="samir.private@example.com",
                    phone="+1-555-0105",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_tessa",
                    display_name="Tessa Lindqvist",
                    bio="Functional HIIT circuits at Life Time, plus doubles pickleball.",
                    home_area="East Memphis",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="workout",
                            skill_level=4,
                            format="hiit_circuit",
                            training_plan="hiit_core",
                            window="17:00-18:30",
                            preferred_venue_id="gym_03",
                        ),
                        SportPreference(
                            sport="pickleball",
                            skill_level=3,
                            format="mixed_doubles",
                            training_plan="third_shot_drop",
                            window="09:30-11:30",
                            preferred_venue_id="pb_02",
                        ),
                    ],
                    email="tessa.private@example.com",
                    phone="+1-555-0106",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_liam",
                    display_name="Liam O'Connor",
                    bio="12-handicap walker; brisk 3h45m pace for 18 holes or twilight 9.",
                    home_area="Midtown",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="golf",
                            skill_level=3,
                            format="18-hole",
                            training_plan="casual_round",
                            window="08:00-12:00",
                            preferred_venue_id="golf_01",
                        ),
                        SportPreference(
                            sport="golf",
                            skill_level=3,
                            format="9-hole",
                            training_plan="twilight_nine",
                            window="15:30-18:00",
                            preferred_venue_id="golf_02",
                        ),
                    ],
                    email="liam.private@example.com",
                    phone="+1-555-0107",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_grace",
                    display_name="Grace Kim",
                    bio="Working on wedge distance control and relaxed 9-hole rounds.",
                    home_area="Bartlett",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="golf",
                            skill_level=2,
                            format="9-hole",
                            training_plan="twilight_nine",
                            window="15:00-17:30",
                            preferred_venue_id="golf_02",
                        ),
                        SportPreference(
                            sport="golf",
                            skill_level=2,
                            format="driving_range",
                            training_plan="short_game_chipping",
                            window="16:00-18:00",
                            preferred_venue_id="golf_02",
                        ),
                    ],
                    email="grace.private@example.com",
                    phone="+1-555-0108",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_noah",
                    display_name="Noah Alvarez",
                    bio="Scratch-aspiring golfer & tournament 4.0 pickleball player.",
                    home_area="Midtown",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="golf",
                            skill_level=5,
                            format="18-hole",
                            training_plan="low_handicap_pace",
                            window="07:30-11:30",
                            preferred_venue_id="golf_01",
                        ),
                        SportPreference(
                            sport="pickleball",
                            skill_level=4,
                            format="doubles",
                            training_plan="tournament_prep",
                            window="09:00-11:30",
                            preferred_venue_id="pb_01",
                        ),
                    ],
                    email="noah.private@example.com",
                    phone="+1-555-0109",
                    lat=35.1495,
                    lng=-90.049,
                ),
                UserProfile(
                    id="u_priya",
                    display_name="Priya Nair",
                    bio="DUPR 3.5 doubles player focused on kitchen resets and third-shot drops.",
                    home_area="University District",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="pickleball",
                            skill_level=3,
                            format="doubles",
                            training_plan="kitchen_dinking_drills",
                            window="09:00-11:00",
                            preferred_venue_id="pb_01",
                        ),
                        SportPreference(
                            sport="workout",
                            skill_level=3,
                            format="strength_pair",
                            training_plan="back_biceps",
                            window="17:30-19:00",
                            preferred_venue_id="gym_01",
                        ),
                    ],
                    email="priya.private@example.com",
                    phone="+1-555-0110",
                    lat=35.1495,
                    lng=-90.049,
                ),
            ]
            for u in seeded_users:
                self.users[u.id] = u

            # Seed realistic live check-ins:
            # - court_01 (cap 20): 11 active (<90 min) -> 55% MODERATE + 3 expired (>90 min, ignored!)
            # - court_02 (cap 16): 4 active -> 25% QUIET
            # - gym_01   (cap 24): 20 active -> 83% PEAK
            # - pb_01    (cap 16): 10 active -> 62% MODERATE
            # - golf_02  (cap 20): 5 active  -> 25% QUIET
            # - golf_01  (cap 36): 16 active -> 44% MODERATE
            # - pb_02    (cap 12): 10 active -> 83% PEAK
            # - gym_02   (cap 25): 6 active  -> 24% QUIET
            seed_counts: list[tuple[str, str, int, int]] = [
                ("court_01", "basketball", 11, 3),
                ("court_02", "basketball", 4, 2),
                ("gym_01", "workout", 20, 4),
                ("pb_01", "pickleball", 10, 2),
                ("golf_02", "golf", 5, 1),
                ("golf_01", "golf", 16, 3),
                ("pb_02", "pickleball", 10, 1),
                ("gym_02", "workout", 6, 2),
            ]
            idx = 1
            for venue_id, sport_name, active_n, expired_n in seed_counts:
                for offset in range(active_n):
                    cid = f"chk_seed_{idx:03d}"
                    idx += 1
                    self.checkins[cid] = VenueCheckIn(
                        id=cid,
                        venue_id=venue_id,
                        user_id=f"seed_member_{idx}",
                        sport=sport_name,
                        checked_in_at=now - timedelta(minutes=8 + (offset * 3) % 72),
                    )
                for offset in range(expired_n):
                    cid = f"chk_exp_{idx:03d}"
                    idx += 1
                    self.checkins[cid] = VenueCheckIn(
                        id=cid,
                        venue_id=venue_id,
                        user_id=f"seed_expired_{idx}",
                        sport=sport_name,
                        checked_in_at=now - timedelta(minutes=95 + offset * 15),
                    )

            # Seed open Team Squads & Multi-Player Runs (team sports & network building)
            seeded_sessions = [
                TeamSession(
                    id="ses_bball_01",
                    title="Midtown 5v5 Full-Court Evening Run",
                    sport="basketball",
                    format="5v5",
                    training_plan="full_court_run",
                    venue_id="court_01",
                    venue_name="R. Brad Martin Student Wellness Center",
                    window="18:00-20:00",
                    skill_min=3,
                    skill_max=4,
                    max_players=10,
                    host_user_id="u_marcus",
                    participant_ids=["u_marcus", "u_devon", "seed_p3", "seed_p4", "seed_p5", "seed_p6", "seed_p7"],
                    participant_names=["Marcus Vance", "Devon Brooks", "Andre T.", "Chris L.", "Malik R.", "Evan S.", "Trey B."],
                    notes="Competitive but friendly full-court 5s. Calling fouls fairly; need 3 more wings/bigs.",
                ),
                TeamSession(
                    id="ses_golf_01",
                    title="Twilight 9-Hole Walking Foursome",
                    sport="golf",
                    format="9-hole",
                    training_plan="twilight_nine",
                    venue_id="golf_02",
                    venue_name="Galloway Golf Course",
                    window="15:30-18:00",
                    skill_min=2,
                    skill_max=4,
                    max_players=4,
                    host_user_id="u_liam",
                    participant_ids=["u_liam", "u_grace"],
                    participant_names=["Liam O'Connor", "Grace Kim"],
                    notes="Relaxed walking pace after 3:30 PM. Two tee-time slots open in our group!",
                ),
                TeamSession(
                    id="ses_pb_01",
                    title="3.0-4.0 Doubles Rotation & Kitchen Drills",
                    sport="pickleball",
                    format="doubles",
                    training_plan="kitchen_dinking_drills",
                    venue_id="pb_01",
                    venue_name="University of Memphis Sports Complex Pickleball Courts",
                    window="09:00-11:00",
                    skill_min=3,
                    skill_max=4,
                    max_players=4,
                    host_user_id="u_priya",
                    participant_ids=["u_priya", "u_samir", "u_elena"],
                    participant_names=["Priya Nair", "Samir Patel", "Elena Rostova"],
                    notes="20 mins of dinking/reset warmup followed by rotating doubles games. Need 1 fourth!",
                ),
                TeamSession(
                    id="ses_gym_01",
                    title="Heavy Squat & Leg Day Spotter Pair",
                    sport="workout",
                    format="hypertrophy_split",
                    training_plan="leg_day",
                    venue_id="gym_01",
                    venue_name="R. Brad Martin Student Wellness Center",
                    window="17:30-19:00",
                    skill_min=2,
                    skill_max=4,
                    max_players=3,
                    host_user_id="u_elena",
                    participant_ids=["u_elena"],
                    participant_names=["Elena Rostova"],
                    notes="Working through barbell squats, RDLs, and walking lunges on Rack #3. Join to share rack & spot!",
                ),
            ]
            for s in seeded_sessions:
                self.sessions[s.id] = s

    # --- Venue & Occupancy Operations ---

    @staticmethod
    def _validate_venue_window(venue: Venue, day_of_week: str, window: str) -> None:
        operating_window = venue.operating_hours.get(day_of_week)
        if operating_window is None:
            if not venue.operating_hours:
                raise ValueError(f"Operating hours are not configured for {venue.name}")
            raise ValueError(f"{venue.name} is closed on {day_of_week.title()}")

        start, end, _ = parse_time_window(window=window)
        open_start, open_end, _ = parse_time_window(window=operating_window)
        if start < open_start or end > open_end:
            raise ValueError(
                f"{venue.name} is open {operating_window} on {day_of_week.title()}; "
                f"availability {window} must fit within those hours"
            )

    def _validate_preferences(self, preferences: list[SportPreference]) -> None:
        for preference in preferences:
            if not preference.preferred_venue_id or not preference.window:
                continue
            venue = self.venues.get(preference.preferred_venue_id)
            if venue is None:
                raise KeyNotFoundError(
                    f"Venue '{preference.preferred_venue_id}' not found"
                )
            if preference.sport not in venue.supported_sports:
                raise ValueError(
                    f"Venue '{venue.id}' does not support '{preference.sport}'"
                )
            self._validate_venue_window(
                venue, preference.day_of_week, preference.window
            )

    def _validate_match_request(self, request: MatchRequest) -> None:
        if not request.venue_id:
            return
        venue = self.venues.get(request.venue_id)
        if venue is None:
            raise KeyNotFoundError(f"Venue '{request.venue_id}' not found")
        if request.sport not in venue.supported_sports:
            raise ValueError(
                f"Venue '{venue.id}' does not support '{request.sport}'"
            )
        self._validate_venue_window(
            venue, request.day_of_week, request.window or ""
        )

    def list_public_venues(self, sport: str | None = None, now: datetime | None = None) -> list[PublicVenue]:
        with self._access():
            norm_sport = normalize_sport(sport) if sport else None
            self._prune_expired_checkins(now or datetime.now(UTC))
            results: list[PublicVenue] = []
            for venue in self.venues.values():
                if norm_sport and norm_sport not in venue.supported_sports:
                    continue
                occ = compute_venue_occupancy(venue, self.checkins.values(), now=now)
                results.append(
                    PublicVenue(
                        id=venue.id,
                        name=venue.name,
                        venue_type=venue.venue_type,
                        supported_sports=venue.supported_sports,
                        area=venue.area,
                        capacity=venue.capacity,
                        amenities=venue.amenities,
                        operating_hours=venue.operating_hours,
                        hours_is_estimate=venue.hours_is_estimate,
                        active_count=occ.active_count,
                        utilization_pct=occ.utilization_pct,
                        status=occ.status,
                    )
                )
            return results

    def get_venue_occupancy(self, venue_id: str, now: datetime | None = None) -> VenueOccupancyResponse:
        with self._access():
            venue = self.venues.get(venue_id)
            if venue is None:
                raise KeyNotFoundError(f"Venue '{venue_id}' not found")
            self._prune_expired_checkins(now or datetime.now(UTC))
            return compute_venue_occupancy(venue, self.checkins.values(), now=now)

    def _prune_expired_checkins(self, now: datetime) -> None:
        """Called under the store lock on startup and when reading or writing occupancy."""
        cutoff = ensure_utc(now) - CHECKIN_TTL
        expired = [
            record for record in self.checkins.values()
            if ensure_utc(record.checked_in_at) <= cutoff
        ]
        if expired:
            self._database.executemany(
                "DELETE FROM active_checkins WHERE user_id = ?",
                ((record.user_id,) for record in expired),
            )
            for record in expired:
                del self.checkins[record.id]

    def _forget_checkins(self, user_id: str) -> None:
        for record in list(self.checkins.values()):
            if record.user_id == user_id:
                del self.checkins[record.id]

    @staticmethod
    def _checkin_response(record: VenueCheckIn) -> CheckInResponse:
        return CheckInResponse(
            id=record.id,
            venue_id=record.venue_id,
            sport=record.sport,
            activity_plan=record.activity_plan,
            checked_in_at=record.checked_in_at,
            expires_at=checkin_expires_at(record.checked_in_at),
            checked_out_at=record.checked_out_at,
            active=record.checked_out_at is None,
        )

    def get_active_checkin(
        self, user_id: str, now: datetime | None = None
    ) -> CheckInResponse | None:
        with self._access():
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            ref_now = now or datetime.now(UTC)
            self._prune_expired_checkins(ref_now)
            if user.location_sharing_enabled:
                for record in self.checkins.values():
                    if record.user_id == user_id and is_checkin_active(record, now=ref_now):
                        return self._checkin_response(record)
            return None

    def create_checkin(self, payload: CheckInCreate, now: datetime | None = None) -> CheckInResponse:
        with self._access():
            ref_now = now or datetime.now(UTC)
            venue = self.venues.get(payload.venue_id)
            if venue is None:
                raise KeyNotFoundError(f"Venue '{payload.venue_id}' not found")

            if (
                payload.sport is not None
                and venue.supported_sports
                and payload.sport not in venue.supported_sports
            ):
                raise ValueError(
                    f"Venue '{venue.id}' supports {venue.supported_sports}, not '{payload.sport}'"
                )

            if payload.consent_location_sharing is False:
                raise ConsentRequiredError(
                    "Check-in rejected: location sharing consent must be enabled to check in."
                )

            user = self.users.get(payload.user_id)
            if user is None:
                if payload.consent_location_sharing is not True:
                    raise ConsentRequiredError(
                        "Location sharing consent is required before checking in."
                    )
            elif payload.consent_location_sharing is True:
                user.location_sharing_enabled = True
                self._persist_user(user)
            elif not user.location_sharing_enabled:
                raise ConsentRequiredError(
                    "Location sharing is disabled on your profile (location_sharing_enabled=false). "
                    "Opt in to live venue sharing before checking in."
                )

            self._prune_expired_checkins(ref_now)
            checkin_id = f"chk_{uuid.uuid4().hex[:10]}"
            record = VenueCheckIn(
                id=checkin_id,
                venue_id=payload.venue_id,
                user_id=payload.user_id,
                sport=payload.sport,
                activity_plan=payload.activity_plan,
                checked_in_at=ref_now,
            )
            # One row per player. Moving venues replaces the previous location.
            self._database.execute(
                """INSERT INTO active_checkins (user_id, payload) VALUES (?, ?)
                   ON CONFLICT(user_id) DO UPDATE SET payload = excluded.payload""",
                (record.user_id, record.model_dump_json()),
            )
            self._forget_checkins(payload.user_id)
            self.checkins[checkin_id] = record
            return self._checkin_response(record)

    def checkout(
        self,
        checkin_id: str,
        now: datetime | None = None,
        *,
        user_id: str | None = None,
    ) -> CheckInResponse:
        with self._access():
            ref_now = now or datetime.now(UTC)
            self._prune_expired_checkins(ref_now)
            record = self.checkins.get(checkin_id)
            if record is None or (user_id is not None and record.user_id != user_id):
                raise KeyNotFoundError(f"Check-in '{checkin_id}' not found")
            if record.checked_out_at is None:
                self._database.execute(
                    "DELETE FROM active_checkins WHERE user_id = ?", (record.user_id,)
                )
                # Only keep an in-memory receipt until the original TTL for retrying DELETE.
                record.checked_out_at = ref_now
            return self._checkin_response(record)

    # --- User & Preferences Operations ---

    def list_public_users(self) -> list[PublicUserProfile]:
        with self._access():
            return [PublicUserProfile.from_user(u) for u in self.users.values()]

    def get_public_user(self, user_id: str) -> PublicUserProfile:
        with self._access():
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            return PublicUserProfile.from_user(user)

    def create_user(self, payload: UserCreateRequest) -> PublicUserProfile:
        with self._access():
            uid = payload.id or f"u_{uuid.uuid4().hex[:8]}"
            if uid in self.users:
                raise DuplicateUserError("A profile with this ID already exists")
            self._validate_preferences(payload.preferences)
            profile = UserProfile(
                id=uid,
                display_name=payload.display_name,
                bio=payload.bio,
                home_area=payload.home_area,
                location_sharing_enabled=payload.location_sharing_enabled,
                preferences=payload.preferences,
                email=payload.email,
                phone=payload.phone,
                lat=payload.lat,
                lng=payload.lng,
            )
            # Registration must never upsert. The unique key also protects against
            # a second registration that committed after the in-memory check.
            result = self._database.execute(
                "INSERT INTO users (id, payload) VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                (uid, profile.model_dump_json()),
            )
            if not result.rowcount:
                raise DuplicateUserError("A profile with this ID already exists")
            self._database.execute("DELETE FROM active_checkins WHERE user_id = ?", (uid,))
            self._forget_checkins(uid)
            self.users[uid] = profile
            return PublicUserProfile.from_user(profile)

    def update_user_preferences(self, user_id: str, payload: UserPreferencesUpdate) -> PublicUserProfile:
        with self._access():
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            if payload.preferences is not None:
                self._validate_preferences(payload.preferences)
            if payload.location_sharing_enabled is not None:
                user.location_sharing_enabled = payload.location_sharing_enabled
            if payload.home_area is not None:
                user.home_area = payload.home_area
            if payload.bio is not None:
                user.bio = payload.bio
            if payload.preferences is not None:
                user.preferences = payload.preferences
            self._persist_user(user)
            return PublicUserProfile.from_user(user)

    # --- Candidate Pool & Partner Matching ---

    def _build_store_candidates(self, request: MatchRequest) -> Iterator[tuple[MatchCandidate, UserProfile]]:
        """Avoid constructing and validating models for unrelated sports and days."""
        for user in self.users.values():
            if user.id == request.requester_id:
                continue
            for pref in user.preferences:
                if not pref.window or pref.sport != request.sport or pref.day_of_week != request.day_of_week:
                    continue
                cand = MatchCandidate(
                    candidate_id=user.id,
                    display_name=user.display_name,
                    sport=pref.sport,
                    skill_level=pref.skill_level,
                    window=pref.window,
                    day_of_week=pref.day_of_week,
                    venue_id=pref.preferred_venue_id,
                    format=pref.format,
                    training_plan=pref.training_plan,
                    home_area=user.home_area,
                )
                yield cand, user

    def find_matches(self, request: MatchRequest) -> list[MatchItem]:
        with self._access():
            self._validate_match_request(request)
            if request.candidates is not None:
                return search_matches(request, request.candidates, venues_by_id=self.venues)
            candidates = (cand for cand, _ in self._build_store_candidates(request))
            # Deduplicate best match per user_id if a user has multiple preference entries for same sport
            raw_items = search_matches(request, candidates, venues_by_id=self.venues)
            seen: set[str] = set()
            deduped: list[MatchItem] = []
            for item in raw_items:
                if item.candidate_id not in seen:
                    seen.add(item.candidate_id)
                    deduped.append(item)
            return deduped

    def discover_enriched_matches(self, request: MatchRequest) -> list[EnrichedMatchItem]:
        with self._access():
            self._validate_match_request(request)
            requester = self.users.get(request.requester_id) if request.requester_id else None
            network_set = set(requester.network_user_ids) if requester else set()

            best_by_user: dict[str, EnrichedMatchItem] = {}
            for cand, user in self._build_store_candidates(request):
                ev = evaluate_candidate(request, cand, venues_by_id=self.venues)
                if ev.excluded or ev.score <= 0:
                    continue
                venue_name = self.venues[cand.venue_id].name if cand.venue_id and cand.venue_id in self.venues else None
                enriched = EnrichedMatchItem(
                    candidate_id=user.id,
                    score=ev.score,
                    overlap_minutes=ev.overlap_minutes,
                    match_reasons=ev.match_reasons,
                    display_name=user.display_name,
                    home_area=user.home_area,
                    skill_level=cand.skill_level,
                    window=cand.window or "",
                    day_of_week=cand.day_of_week,
                    venue_name=venue_name,
                    distance_band=ev.distance_band,
                    format=cand.format,
                    training_plan=cand.training_plan,
                    in_network=user.id in network_set,
                )
                prior = best_by_user.get(user.id)
                if prior is None or (enriched.score, enriched.overlap_minutes) > (
                    prior.score, prior.overlap_minutes
                ):
                    best_by_user[user.id] = enriched

            ranked = list(best_by_user.values())
            ranked.sort(key=lambda item: (-item.score, -item.overlap_minutes, item.candidate_id))
            return ranked

    # --- Team Sessions & Buddy Network ---

    def list_sessions(self, sport: str | None = None) -> list[TeamSession]:
        with self._access():
            norm_sport = normalize_sport(sport) if sport else None
            items = [
                s for s in self.sessions.values() if norm_sport is None or s.sport == norm_sport
            ]
            return items

    def create_session(self, payload: TeamSessionCreate) -> TeamSession:
        with self._access():
            venue = self.venues.get(payload.venue_id)
            if venue is None:
                raise KeyNotFoundError(f"Venue '{payload.venue_id}' not found")
            if payload.sport not in venue.supported_sports:
                raise ValueError(
                    f"Venue '{venue.id}' does not support '{payload.sport}'"
                )
            self._validate_venue_window(venue, payload.day_of_week, payload.window)
            session_format = payload.format.strip().lower()
            if session_format != "open" and session_format not in SPORT_CATALOG[payload.sport]["formats"]:
                raise ValueError(f"Choose a valid format for {payload.sport}")
            host = self.users.get(payload.host_user_id)
            host_name = host.display_name if host else payload.host_user_id
            sid = f"ses_{uuid.uuid4().hex[:8]}"
            session = TeamSession(
                id=sid,
                title=payload.title,
                sport=payload.sport,
                format=session_format,
                training_plan=payload.training_plan,
                venue_id=venue.id,
                venue_name=venue.name,
                window=payload.window,
                day_of_week=payload.day_of_week,
                skill_min=payload.skill_min,
                skill_max=payload.skill_max,
                max_players=payload.max_players,
                host_user_id=payload.host_user_id,
                participant_ids=[payload.host_user_id],
                participant_names=[host_name],
                notes=payload.notes,
            )
            self.sessions[sid] = session
            self._persist_session(session)
            return session

    def join_session(self, session_id: str, user_id: str) -> TeamSession:
        with self._access():
            session = self.sessions.get(session_id)
            if session is None:
                raise KeyNotFoundError(f"Session '{session_id}' not found")
            if user_id in session.participant_ids:
                return session
            if len(session.participant_ids) >= session.max_players:
                raise SessionCapacityError("This team session is already full")
            user = self.users.get(user_id)
            name = user.display_name if user else user_id
            session.participant_ids.append(user_id)
            session.participant_names.append(name)
            self._persist_session(session)
            return session

    def leave_session(self, session_id: str, user_id: str) -> TeamSession:
        with self._access():
            session = self.sessions.get(session_id)
            if session is None:
                raise KeyNotFoundError(f"Session '{session_id}' not found")
            if user_id in session.participant_ids:
                idx = session.participant_ids.index(user_id)
                session.participant_ids.pop(idx)
                if idx < len(session.participant_names):
                    session.participant_names.pop(idx)
                    self._persist_session(session)
            return session

    def connect_buddies(self, user_id: str, buddy_id: str) -> PublicUserProfile:
        with self._access():
            if user_id == buddy_id:
                raise ValueError("Cannot add yourself as a buddy connection")
            user = self.users.get(user_id)
            buddy = self.users.get(buddy_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            if buddy is None:
                raise KeyNotFoundError(f"Buddy '{buddy_id}' not found")
            if buddy_id not in user.network_user_ids:
                user.network_user_ids.append(buddy_id)
            if user_id not in buddy.network_user_ids:
                buddy.network_user_ids.append(user_id)
            self._persist_user(user)
            self._persist_user(buddy)
            self._database.executemany(
                """
                INSERT INTO buddy_connections (user_id, buddy_id)
                VALUES (?, ?) ON CONFLICT DO NOTHING
                """,
                ((user_id, buddy_id), (buddy_id, user_id)),
            )
            return PublicUserProfile.from_user(user)

    def list_user_connections(self, user_id: str) -> list[PublicUserProfile]:
        with self._access():
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            return [
                PublicUserProfile.from_user(self.users[bid])
                for bid in user.network_user_ids
                if bid in self.users
            ]
