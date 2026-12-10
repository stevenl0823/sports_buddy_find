"""In-memory repository seeded with realistic venues, athletes, check-ins, and team sessions."""

from __future__ import annotations

import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.models.schemas import (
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
)
from src.services.matcher import evaluate_candidate, search_matches
from src.services.occupancy import (
    CHECKIN_TTL_MINUTES,
    checkin_expires_at,
    compute_venue_occupancy,
    is_checkin_active,
)


class KeyNotFoundError(KeyError):
    """Raised when a requested entity ID does not exist."""


class ConsentRequiredError(PermissionError):
    """Raised when a check-in is attempted while location sharing consent is disabled."""


class SessionCapacityError(ValueError):
    """Raised when attempting to join a full team session."""


class InMemoryStore:
    """Thread-safe application state store with privacy-safe query helpers."""

    def __init__(self, seed: bool = True, database_path: str | Path | None = None) -> None:
        self._lock = threading.RLock()
        self._database = sqlite3.connect(
            str(database_path) if database_path is not None else ":memory:",
            check_same_thread=False,
        )
        self._database.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS team_sessions (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS buddy_connections (
                user_id TEXT NOT NULL,
                buddy_id TEXT NOT NULL,
                PRIMARY KEY (user_id, buddy_id)
            );
            """
        )
        self.venues: dict[str, Venue] = {}
        self.users: dict[str, UserProfile] = {}
        self.checkins: dict[str, VenueCheckIn] = {}
        self.sessions: dict[str, TeamSession] = {}
        if seed:
            self.reset_to_seed()
        self._restore_persisted_state()

    def _restore_persisted_state(self) -> None:
        """Overlay saved user and session updates onto the deterministic seed data."""
        with self._lock:
            for (payload,) in self._database.execute("SELECT payload FROM users"):
                user = UserProfile.model_validate_json(payload)
                self.users[user.id] = user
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
        self._database.commit()

    def _persist_session(self, session: TeamSession) -> None:
        self._database.execute(
            """
            INSERT INTO team_sessions (id, payload) VALUES (?, ?)
            ON CONFLICT(id) DO UPDATE SET payload = excluded.payload
            """,
            (session.id, session.model_dump_json()),
        )
        self._database.commit()

    def close(self) -> None:
        """Close the backing SQLite connection."""
        with self._lock:
            self._database.close()

    def reset_to_seed(self, reference_now: datetime | None = None) -> None:
        """Populate realistic demo data across Basketball, Golf, Pickleball, and Workout."""
        with self._lock:
            now = reference_now or datetime.now(timezone.utc)
            self.venues.clear()
            self.users.clear()
            self.checkins.clear()
            self.sessions.clear()

            seeded_venues = [
                Venue(
                    id="court_01",
                    name="Midtown Hardwood Pavilion",
                    venue_type="basketball_court",
                    supported_sports=["basketball"],
                    area="Midtown",
                    capacity=20,
                    amenities=["2 Full Hardwood Courts", "Scoreboards", "Locker Rooms", "Water Station"],
                    lat=37.7845,
                    lng=-122.4089,
                ),
                Venue(
                    id="court_02",
                    name="Westside Park Outdoor Hoops",
                    venue_type="basketball_court",
                    supported_sports=["basketball"],
                    area="Westside",
                    capacity=16,
                    amenities=["Lighted Night Courts", "3v3 & 5v5 Runs", "Bleachers"],
                    lat=37.7790,
                    lng=-122.4215,
                ),
                Venue(
                    id="golf_01",
                    name="Lakeside Championship Golf Course",
                    venue_type="golf_course",
                    supported_sports=["golf"],
                    area="Lakeside",
                    capacity=36,
                    amenities=["18-Hole Par 72", "Putting Green", "Short-Game Bunker", "Cart Rental"],
                    lat=37.7250,
                    lng=-122.4930,
                ),
                Venue(
                    id="golf_02",
                    name="Memphis Municipal Golf Course",
                    venue_type="golf_course",
                    supported_sports=["golf"],
                    area="Memphis",
                    capacity=20,
                    amenities=["9-Hole Par 31", "Toptracer Driving Bays", "Chipping Area"],
                    lat=37.7950,
                    lng=-122.4350,
                ),
                Venue(
                    id="pb_01",
                    name="Harborview Pickleball Club",
                    venue_type="pickleball_court",
                    supported_sports=["pickleball"],
                    area="Waterfront",
                    capacity=16,
                    amenities=["8 Cushioned Courts", "Paddle Demo Rack", "Challenge Court"],
                    lat=37.7985,
                    lng=-122.3965,
                ),
                Venue(
                    id="pb_02",
                    name="Memphis Neighborhood Pickleball Courts",
                    venue_type="pickleball_court",
                    supported_sports=["pickleball"],
                    area="Memphis",
                    capacity=12,
                    amenities=["6 Outdoor Courts", "Open Play Queue", "Night Lighting"],
                    lat=37.7812,
                    lng=-122.4140,
                ),
                Venue(
                    id="gym_01",
                    name="University of Memphis Recreation & Fitness Center",
                    venue_type="workout_gym",
                    supported_sports=["workout"],
                    area="University District",
                    capacity=24,
                    amenities=["8 Power Racks", "Competition Platforms", "Dumbbells to 150 lb", "Sauna"],
                    lat=37.7858,
                    lng=-122.4062,
                ),
                Venue(
                    id="gym_02",
                    name="Apex Conditioning & Turf Club",
                    venue_type="multi_sport",
                    supported_sports=["workout", "basketball", "pickleball"],
                    area="SoMa",
                    capacity=25,
                    amenities=["40-yd Sled Turf", "HIIT Rig", "Indoor Half-Court", "Recovery Lounge"],
                    lat=37.7765,
                    lng=-122.3990,
                ),
            ]
            for v in seeded_venues:
                self.venues[v.id] = v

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
                    lat=37.7848,
                    lng=-122.4085,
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
                    lat=37.7840,
                    lng=-122.4092,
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
                            preferred_venue_id="court_01",
                        )
                    ],
                    email="devon.private@example.com",
                    phone="+1-555-0102",
                    lat=37.7794,
                    lng=-122.4210,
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
                    lat=37.7788,
                    lng=-122.4220,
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
                    lat=37.7860,
                    lng=-122.4065,
                ),
                UserProfile(
                    id="u_samir",
                    display_name="Samir Patel",
                    bio="Bench & incline hypertrophy sessions + Saturday morning pickleball.",
                    home_area="SoMa",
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
                    lat=37.7770,
                    lng=-122.3995,
                ),
                UserProfile(
                    id="u_tessa",
                    display_name="Tessa Lindqvist",
                    bio="Functional HIIT & sled circuits at Apex, plus doubles pickleball.",
                    home_area="SoMa",
                    location_sharing_enabled=True,
                    preferences=[
                        SportPreference(
                            sport="workout",
                            skill_level=4,
                            format="hiit_circuit",
                            training_plan="hiit_core",
                            window="17:00-18:30",
                            preferred_venue_id="gym_02",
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
                    lat=37.7762,
                    lng=-122.3988,
                ),
                UserProfile(
                    id="u_liam",
                    display_name="Liam O'Connor",
                    bio="12-handicap walker; brisk 3h45m pace for 18 holes or twilight 9.",
                    home_area="Lakeside",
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
                    lat=37.7260,
                    lng=-122.4920,
                ),
                UserProfile(
                    id="u_grace",
                    display_name="Grace Kim",
                    bio="Working on wedge distance control and relaxed 9-hole rounds.",
                    home_area="North Hills",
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
                    lat=37.7945,
                    lng=-122.4345,
                ),
                UserProfile(
                    id="u_noah",
                    display_name="Noah Alvarez",
                    bio="Scratch-aspiring golfer & tournament 4.0 pickleball player.",
                    home_area="Lakeside",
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
                    lat=37.7270,
                    lng=-122.4910,
                ),
                UserProfile(
                    id="u_priya",
                    display_name="Priya Nair",
                    bio="DUPR 3.5 doubles player focused on kitchen resets and third-shot drops.",
                    home_area="Waterfront",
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
                    lat=37.7980,
                    lng=-122.3970,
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
                    venue_name="Midtown Hardwood Pavilion",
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
                    venue_name="Memphis Municipal Golf Course",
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
                    venue_name="Harborview Pickleball Club",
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
                    venue_name="University of Memphis Recreation & Fitness Center",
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

    def list_public_venues(self, sport: str | None = None, now: datetime | None = None) -> list[PublicVenue]:
        with self._lock:
            norm_sport = normalize_sport(sport) if sport else None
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
                        active_count=occ.active_count,
                        utilization_pct=occ.utilization_pct,
                        status=occ.status,
                    )
                )
            return results

    def get_venue_occupancy(self, venue_id: str, now: datetime | None = None) -> VenueOccupancyResponse:
        with self._lock:
            venue = self.venues.get(venue_id)
            if venue is None:
                raise KeyNotFoundError(f"Venue '{venue_id}' not found")
            return compute_venue_occupancy(venue, self.checkins.values(), now=now)

    def create_checkin(self, payload: CheckInCreate, now: datetime | None = None) -> CheckInResponse:
        with self._lock:
            ref_now = now or datetime.now(timezone.utc)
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

            # Prevent duplicate simultaneous active check-ins by the same user
            for existing in self.checkins.values():
                if existing.user_id == payload.user_id and is_checkin_active(existing, now=ref_now):
                    existing.checked_out_at = ref_now

            checkin_id = f"chk_{uuid.uuid4().hex[:10]}"
            record = VenueCheckIn(
                id=checkin_id,
                venue_id=payload.venue_id,
                user_id=payload.user_id,
                sport=payload.sport,
                activity_plan=payload.activity_plan,
                checked_in_at=ref_now,
            )
            self.checkins[checkin_id] = record
            return CheckInResponse(
                id=record.id,
                venue_id=record.venue_id,
                sport=record.sport,
                activity_plan=record.activity_plan,
                checked_in_at=record.checked_in_at,
                expires_at=checkin_expires_at(record.checked_in_at, CHECKIN_TTL_MINUTES),
                checked_out_at=None,
                active=True,
            )

    def checkout(self, checkin_id: str, now: datetime | None = None) -> CheckInResponse:
        with self._lock:
            ref_now = now or datetime.now(timezone.utc)
            record = self.checkins.get(checkin_id)
            if record is None:
                raise KeyNotFoundError(f"Check-in '{checkin_id}' not found")
            if record.checked_out_at is None:
                record.checked_out_at = ref_now
            return CheckInResponse(
                id=record.id,
                venue_id=record.venue_id,
                sport=record.sport,
                activity_plan=record.activity_plan,
                checked_in_at=record.checked_in_at,
                expires_at=checkin_expires_at(record.checked_in_at, CHECKIN_TTL_MINUTES),
                checked_out_at=record.checked_out_at,
                active=False,
            )

    # --- User & Preferences Operations ---

    def list_public_users(self) -> list[PublicUserProfile]:
        with self._lock:
            return [PublicUserProfile.from_user(u) for u in self.users.values()]

    def get_public_user(self, user_id: str) -> PublicUserProfile:
        with self._lock:
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            return PublicUserProfile.from_user(user)

    def create_user(self, payload: UserCreateRequest) -> PublicUserProfile:
        with self._lock:
            uid = payload.id or f"u_{uuid.uuid4().hex[:8]}"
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
            self.users[uid] = profile
            self._persist_user(profile)
            return PublicUserProfile.from_user(profile)

    def update_user_preferences(self, user_id: str, payload: UserPreferencesUpdate) -> PublicUserProfile:
        with self._lock:
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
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

    def _build_store_candidates(self) -> list[tuple[MatchCandidate, UserProfile]]:
        pairs: list[tuple[MatchCandidate, UserProfile]] = []
        for user in self.users.values():
            for pref in user.preferences:
                if not pref.window:
                    continue
                cand = MatchCandidate(
                    candidate_id=user.id,
                    display_name=user.display_name,
                    sport=pref.sport,
                    skill_level=pref.skill_level,
                    window=pref.window,
                    venue_id=pref.preferred_venue_id,
                    format=pref.format,
                    training_plan=pref.training_plan,
                    home_area=user.home_area,
                )
                pairs.append((cand, user))
        return pairs

    def find_matches(self, request: MatchRequest) -> list[MatchItem]:
        with self._lock:
            if request.candidates is not None:
                return search_matches(request, request.candidates, venues_by_id=self.venues)
            candidates = [cand for cand, _ in self._build_store_candidates()]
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
        with self._lock:
            requester = self.users.get(request.requester_id) if request.requester_id else None
            network_set = set(requester.network_user_ids) if requester else set()

            best_by_user: dict[str, EnrichedMatchItem] = {}
            for cand, user in self._build_store_candidates():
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
                    venue_name=venue_name,
                    distance_band=ev.distance_band,
                    format=cand.format,
                    training_plan=cand.training_plan,
                    in_network=user.id in network_set,
                )
                prior = best_by_user.get(user.id)
                if prior is None or enriched.score > prior.score:
                    best_by_user[user.id] = enriched

            ranked = list(best_by_user.values())
            ranked.sort(key=lambda item: (-item.score, -item.overlap_minutes, item.candidate_id))
            return ranked

    # --- Team Sessions & Buddy Network ---

    def list_sessions(self, sport: str | None = None) -> list[TeamSession]:
        with self._lock:
            norm_sport = normalize_sport(sport) if sport else None
            items = [
                s for s in self.sessions.values() if norm_sport is None or s.sport == norm_sport
            ]
            return items

    def create_session(self, payload: TeamSessionCreate) -> TeamSession:
        with self._lock:
            venue = self.venues.get(payload.venue_id)
            if venue is None:
                raise KeyNotFoundError(f"Venue '{payload.venue_id}' not found")
            host = self.users.get(payload.host_user_id)
            host_name = host.display_name if host else payload.host_user_id
            sid = f"ses_{uuid.uuid4().hex[:8]}"
            session = TeamSession(
                id=sid,
                title=payload.title,
                sport=payload.sport,
                format=payload.format,
                training_plan=payload.training_plan,
                venue_id=venue.id,
                venue_name=venue.name,
                window=payload.window,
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
        with self._lock:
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
        with self._lock:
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
        with self._lock:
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
                INSERT OR IGNORE INTO buddy_connections (user_id, buddy_id)
                VALUES (?, ?)
                """,
                ((user_id, buddy_id), (buddy_id, user_id)),
            )
            self._database.commit()
            return PublicUserProfile.from_user(user)

    def list_user_connections(self, user_id: str) -> list[PublicUserProfile]:
        with self._lock:
            user = self.users.get(user_id)
            if user is None:
                raise KeyNotFoundError(f"User '{user_id}' not found")
            return [
                PublicUserProfile.from_user(self.users[bid])
                for bid in user.network_user_ids
                if bid in self.users
            ]


store = InMemoryStore(
    seed=True,
    database_path=Path(__file__).resolve().parent.parent / "sports_buddy.db",
)
