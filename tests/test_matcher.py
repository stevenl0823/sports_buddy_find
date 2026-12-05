"""Unit tests for deterministic partner matching scorer, hard filters, and soft factor weights."""

from __future__ import annotations

import unittest

from src.models.schemas import MatchCandidate, MatchRequest, Venue
from src.services.matcher import evaluate_candidate, search_matches


class TestPartnerMatcher(unittest.TestCase):
    def test_reference_example_1_strong_match(self) -> None:
        """Reference Example 1:
        Requester {sport: 'basketball', skill: 3, format: '5v5', window: '18:00-20:00', venue: 'court_01'}
        vs Candidate {sport: 'basketball', skill: 4, format: '5v5', window: '18:30-20:30', venue: 'court_01'}
        -> score: 88, overlap_minutes: 90,
           match_reasons: ['Same venue', '90-min time overlap', 'Skill within 1 tier', 'Matching 5v5 format'].
        """
        req = MatchRequest(
            sport="basketball",
            skill=3,
            format="5v5",
            window="18:00-20:00",
            venue="court_01",
        )
        cand = MatchCandidate(
            candidate_id="cand_01",
            sport="basketball",
            skill=4,
            format="5v5",
            window="18:30-20:30",
            venue="court_01",
        )

        ev = evaluate_candidate(req, cand)
        self.assertFalse(ev.excluded)
        self.assertEqual(ev.score, 88)
        self.assertEqual(ev.overlap_minutes, 90)
        self.assertEqual(
            ev.match_reasons,
            ["Same venue", "90-min time overlap", "Skill within 1 tier", "Matching 5v5 format"],
        )

        results = search_matches(req, [cand])
        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0].model_dump(),
            {
                "candidate_id": "cand_01",
                "score": 88,
                "overlap_minutes": 90,
                "match_reasons": [
                    "Same venue",
                    "90-min time overlap",
                    "Skill within 1 tier",
                    "Matching 5v5 format",
                ],
            },
        )

    def test_reference_example_2_hard_filter_sport_mismatch(self) -> None:
        """Reference Example 2:
        Requester {sport: 'basketball', skill: 2, window: '18:00-19:00'}
        vs Candidate {sport: 'tennis', skill: 2, window: '18:00-19:00'}
        -> Excluded (score: 0, reason: 'Sport mismatch').
        """
        req = MatchRequest(sport="basketball", skill=2, window="18:00-19:00")
        cand = MatchCandidate(candidate_id="cand_tennis", sport="tennis", skill=2, window="18:00-19:00")

        ev = evaluate_candidate(req, cand)
        self.assertTrue(ev.excluded)
        self.assertEqual(ev.score, 0)
        self.assertEqual(ev.match_reasons, ["Sport mismatch"])

        # Excluded candidates must not appear in search_matches output
        self.assertEqual(search_matches(req, [cand]), [])

    def test_hard_filters_exclude_zero_overlap_and_self_match(self) -> None:
        req = MatchRequest(
            requester_id="u_self",
            sport="pickleball",
            skill=3,
            window="09:00-10:30",
        )
        touching_no_overlap = MatchCandidate(
            candidate_id="u_late",
            sport="pickleball",
            skill=3,
            window="10:30-12:00",
        )
        self_cand = MatchCandidate(
            candidate_id="u_self",
            sport="pickleball",
            skill=3,
            window="09:00-10:30",
        )

        ev_no_overlap = evaluate_candidate(req, touching_no_overlap)
        self.assertTrue(ev_no_overlap.excluded)
        self.assertEqual(ev_no_overlap.score, 0)
        self.assertEqual(ev_no_overlap.match_reasons, ["No time overlap"])

        ev_self = evaluate_candidate(req, self_cand)
        self.assertTrue(ev_self.excluded)
        self.assertEqual(ev_self.score, 0)
        self.assertEqual(ev_self.match_reasons, ["Self match"])

        self.assertEqual(search_matches(req, [touching_no_overlap, self_cand]), [])

    def test_workout_same_muscle_group_plan_ranks_higher(self) -> None:
        req = MatchRequest(
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="leg_day",
            window="17:30-19:30",
            venue="gym_01",
        )
        same_muscle = MatchCandidate(
            candidate_id="u_leg_buddy",
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="leg_day",
            window="17:30-19:30",
            venue="gym_01",
        )
        diff_muscle = MatchCandidate(
            candidate_id="u_chest_buddy",
            sport="workout",
            skill=3,
            format="hypertrophy_split",
            training_plan="chest_triceps",
            window="17:30-19:30",
            venue="gym_01",
        )

        ranked = search_matches(req, [diff_muscle, same_muscle])
        self.assertEqual([m.candidate_id for m in ranked], ["u_leg_buddy", "u_chest_buddy"])
        self.assertEqual(ranked[0].score, 100)
        self.assertIn("Same training plan (leg day)", ranked[0].match_reasons)
        self.assertGreater(ranked[0].score, ranked[1].score)

    def test_coarse_distance_bands_from_internal_venue_coordinates(self) -> None:
        venues = {
            "v_a": Venue(id="v_a", name="Court A", capacity=10, lat=37.7845, lng=-122.4089),
            "v_near": Venue(id="v_near", name="Court Near", capacity=10, lat=37.7890, lng=-122.4120),
            "v_far": Venue(id="v_far", name="Court Far", capacity=10, lat=37.6200, lng=-122.3800),
        }
        req = MatchRequest(sport="pickle ball", skill=3, window="09:00-11:00", venue="V_A", format="doubles")
        near_cand = MatchCandidate(
            candidate_id="c_near",
            sport="pickleball",
            skill=3,
            window="09:00-11:00",
            venue="V_NEAR",
            format="doubles",
        )
        far_cand = MatchCandidate(
            candidate_id="c_far",
            sport="pickleball",
            skill=3,
            window="09:00-11:00",
            venue="v_far",
            format="doubles",
        )

        ev_near = evaluate_candidate(req, near_cand, venues_by_id=venues)
        ev_far = evaluate_candidate(req, far_cand, venues_by_id=venues)

        self.assertEqual(ev_near.distance_band, "< 2 km")
        self.assertEqual(ev_far.distance_band, "> 15 km")
        self.assertGreater(ev_near.score, ev_far.score)


if __name__ == "__main__":
    unittest.main()
