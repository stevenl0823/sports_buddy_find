"""Unit tests for data models, input validation bounds, consent defaults, and PII exclusion."""

from __future__ import annotations

import unittest

from pydantic import ValidationError

from src.models.schemas import (
    MatchRequest,
    PublicUserProfile,
    SportPreference,
    UserCreateRequest,
    UserProfile,
    Venue,
    VenueCheckIn,
    normalize_sport,
)


class TestModelsAndGuardrails(unittest.TestCase):
    def test_location_sharing_defaults_to_false(self) -> None:
        user = UserProfile(id="u_1", display_name="Alex Rivera")
        self.assertFalse(user.location_sharing_enabled)

        req = UserCreateRequest(display_name="Alex Rivera")
        self.assertFalse(req.location_sharing_enabled)

    def test_sport_normalization_handles_pickle_ball_variants(self) -> None:
        self.assertEqual(normalize_sport("Pickle Ball"), "pickleball")
        self.assertEqual(normalize_sport("pickle-ball"), "pickleball")
        self.assertEqual(normalize_sport("pickle_ball"), "pickleball")
        self.assertEqual(normalize_sport("  BASKETBALL "), "basketball")
        self.assertEqual(normalize_sport("Golf"), "golf")
        self.assertEqual(normalize_sport("Workout"), "workout")

        with self.assertRaises(ValueError):
            normalize_sport("   ")

    def test_venue_guards_against_zero_or_negative_capacity(self) -> None:
        with self.assertRaises(ValidationError):
            Venue(id="v_zero", name="Zero Gym", capacity=0)

        with self.assertRaises(ValidationError):
            Venue(id="v_neg", name="Negative Court", capacity=-10)

    def test_skill_tier_validation_rejects_outside_1_to_5(self) -> None:
        for invalid_tier in (0, -2, 6, 99):
            with self.assertRaises(ValidationError):
                SportPreference(sport="basketball", skill_level=invalid_tier)

            with self.assertRaises(ValidationError):
                MatchRequest(sport="golf", skill=invalid_tier, window="09:00-11:00")

    def test_time_window_validation_rejects_inverted_and_equal_bounds(self) -> None:
        # Inverted window (start > end)
        with self.assertRaises(ValidationError):
            MatchRequest(sport="basketball", skill=3, window="20:00-18:00")

        # Zero-length window (start == end)
        with self.assertRaises(ValidationError):
            MatchRequest(sport="pickleball", skill=3, window="18:00-18:00")

        # Structured start_time / end_time inverted
        with self.assertRaises(ValidationError):
            MatchRequest(sport="workout", skill=3, start_time="19:30", end_time="18:00")

        # Malformed clock string
        with self.assertRaises(ValidationError):
            SportPreference(sport="golf", skill_level=2, window="25:00-26:00")

    def test_serialization_never_exposes_gps_or_pii(self) -> None:
        user = UserProfile(
            id="u_sec",
            display_name="Morgan Lee",
            email="secret@example.com",
            phone="+1-555-9999",
            lat=37.7749,
            lng=-122.4194,
        )
        dumped_user = user.model_dump()
        for forbidden_key in ("email", "phone", "lat", "lng"):
            self.assertNotIn(forbidden_key, dumped_user)

        public_user = PublicUserProfile.from_user(user).model_dump()
        for forbidden_key in ("email", "phone", "lat", "lng"):
            self.assertNotIn(forbidden_key, public_user)

        venue = Venue(
            id="v_sec",
            name="Midtown Court",
            capacity=16,
            lat=37.78,
            lng=-122.41,
        )
        dumped_venue = venue.model_dump()
        self.assertNotIn("lat", dumped_venue)
        self.assertNotIn("lng", dumped_venue)

        checkin = VenueCheckIn(id="chk_1", venue_id="v_sec", user_id="u_sec")
        self.assertNotIn("user_id", checkin.model_dump())


if __name__ == "__main__":
    unittest.main()
