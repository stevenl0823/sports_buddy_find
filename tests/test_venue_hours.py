"""Facility weekday-hours validation for preferences, matching, and hosted sessions."""

from __future__ import annotations

import unittest

from src.models.schemas import (
    MatchCandidate,
    MatchRequest,
    SportPreference,
    TeamSessionCreate,
    UserPreferencesUpdate,
)
from src.services.matcher import evaluate_candidate
from src.store import InMemoryStore


class TestVenueOperatingHours(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = InMemoryStore(seed=True)

    def tearDown(self) -> None:
        self.repo.close()

    def test_valid_session_window_on_selected_weekday_is_accepted(self) -> None:
        session = self.repo.create_session(
            TeamSessionCreate(
                title="Sunday basketball run",
                sport="basketball",
                format="5v5",
                venue_id="court_01",
                window="13:00-17:00",
                day_of_week="sunday",
                host_user_id="u_me",
            )
        )

        self.assertEqual(session.day_of_week, "sunday")

    def test_after_hours_match_request_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "must fit within those hours"):
            self.repo.find_matches(
                MatchRequest(
                    sport="basketball",
                    skill_level=3,
                    venue_id="court_01",
                    day_of_week="monday",
                    window="21:00-23:00",
                )
            )

    def test_closed_weekday_is_rejected(self) -> None:
        self.repo.venues["court_01"].operating_hours["sunday"] = None

        with self.assertRaisesRegex(ValueError, "closed on Sunday"):
            self.repo.create_session(
                TeamSessionCreate(
                    title="Closed day session",
                    sport="basketball",
                    format="5v5",
                    venue_id="court_01",
                    window="14:00-16:00",
                    day_of_week="sunday",
                    host_user_id="u_me",
                )
            )

    def test_preference_update_must_fit_the_selected_venue_hours(self) -> None:
        preference = SportPreference(
            sport="basketball",
            skill_level=3,
            window="21:00-23:00",
            preferred_venue_id="court_01",
            day_of_week="monday",
        )

        with self.assertRaisesRegex(ValueError, "must fit within those hours"):
            self.repo.update_user_preferences(
                "u_me", UserPreferencesUpdate(preferences=[preference])
            )

    def test_matcher_excludes_candidates_on_another_weekday(self) -> None:
        result = evaluate_candidate(
            MatchRequest(
                sport="basketball",
                skill_level=3,
                day_of_week="monday",
                window="18:00-20:00",
            ),
            MatchCandidate(
                candidate_id="candidate",
                sport="basketball",
                skill_level=3,
                day_of_week="tuesday",
                window="18:00-20:00",
            ),
        )

        self.assertTrue(result.excluded)
        self.assertIn("Weekday mismatch", result.match_reasons)

    def test_public_venue_hours_do_not_expose_coordinates(self) -> None:
        venue = next(v for v in self.repo.list_public_venues() if v.id == "court_01")

        self.assertEqual(venue.operating_hours["sunday"], "13:00-18:00")
        self.assertNotIn("lat", venue.model_dump())
        self.assertNotIn("lng", venue.model_dump())


if __name__ == "__main__":
    unittest.main()
