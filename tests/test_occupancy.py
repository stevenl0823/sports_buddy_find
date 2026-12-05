"""Unit tests for live venue occupancy calculation, 90-minute TTL decay, and capacity edge cases."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from src.models.schemas import Venue, VenueCheckIn
from src.services.occupancy import compute_venue_occupancy


class TestOccupancyService(unittest.TestCase):
    def setUp(self) -> None:
        self.ref_now = datetime(2026, 12, 5, 18, 0, 0, tzinfo=timezone.utc)

    def test_reference_example_3_occupancy_decay(self) -> None:
        """Reference Example 3:
        Venue capacity: 20 with 10 check-ins under 90 minutes old and 6 older than 90 minutes
        -> active_count: 10, utilization_pct: 50, status: 'MODERATE'.
        """
        venue = Venue(id="court_01", name="Court 01", capacity=20, supported_sports=["basketball"])
        checkins: list[VenueCheckIn] = []

        # 10 active check-ins (< 90 minutes old)
        for i in range(10):
            checkins.append(
                VenueCheckIn(
                    id=f"active_{i}",
                    venue_id="court_01",
                    user_id=f"user_a_{i}",
                    sport="basketball",
                    checked_in_at=self.ref_now - timedelta(minutes=10 + i * 7),
                )
            )

        # 6 expired check-ins (> 90 minutes old)
        for i in range(6):
            checkins.append(
                VenueCheckIn(
                    id=f"expired_{i}",
                    venue_id="court_01",
                    user_id=f"user_e_{i}",
                    sport="basketball",
                    checked_in_at=self.ref_now - timedelta(minutes=91 + i * 12),
                )
            )

        occ = compute_venue_occupancy(venue, checkins, now=self.ref_now)
        self.assertEqual(occ.active_count, 10)
        self.assertEqual(occ.utilization_pct, 50)
        self.assertEqual(occ.status, "MODERATE")

    def test_exact_90_minute_ttl_boundary_and_manual_checkout(self) -> None:
        venue = Venue(id="gym_01", name="IronWorks", capacity=10, supported_sports=["workout"])
        checkins = [
            # 89m 59s old -> still active
            VenueCheckIn(
                id="c_just_inside",
                venue_id="gym_01",
                user_id="u1",
                checked_in_at=self.ref_now - timedelta(minutes=89, seconds=59),
            ),
            # Exactly 90m 00s old -> expired
            VenueCheckIn(
                id="c_exact_90",
                venue_id="gym_01",
                user_id="u2",
                checked_in_at=self.ref_now - timedelta(minutes=90),
            ),
            # 15m old, but manually checked out 5m ago -> inactive
            VenueCheckIn(
                id="c_checked_out",
                venue_id="gym_01",
                user_id="u3",
                checked_in_at=self.ref_now - timedelta(minutes=15),
                checked_out_at=self.ref_now - timedelta(minutes=5),
            ),
            # Different venue -> ignored
            VenueCheckIn(
                id="c_other_venue",
                venue_id="pb_01",
                user_id="u4",
                checked_in_at=self.ref_now - timedelta(minutes=5),
            ),
        ]

        occ = compute_venue_occupancy(venue, checkins, now=self.ref_now)
        self.assertEqual(occ.active_count, 1)
        self.assertEqual(occ.utilization_pct, 10)
        self.assertEqual(occ.status, "QUIET")

    def test_status_classification_thresholds(self) -> None:
        venue = Venue(id="v_100", name="Test Arena", capacity=100)

        def make_n_active(n: int) -> list[VenueCheckIn]:
            return [
                VenueCheckIn(
                    id=f"c_{i}",
                    venue_id="v_100",
                    user_id=f"u_{i}",
                    checked_in_at=self.ref_now - timedelta(minutes=20),
                )
                for i in range(n)
            ]

        # 39% -> QUIET (< 40%)
        occ_39 = compute_venue_occupancy(venue, make_n_active(39), now=self.ref_now)
        self.assertEqual(occ_39.status, "QUIET")

        # 40% -> MODERATE (40-75% inclusive)
        occ_40 = compute_venue_occupancy(venue, make_n_active(40), now=self.ref_now)
        self.assertEqual(occ_40.status, "MODERATE")

        # 75% -> MODERATE (40-75% inclusive)
        occ_75 = compute_venue_occupancy(venue, make_n_active(75), now=self.ref_now)
        self.assertEqual(occ_75.status, "MODERATE")

        # 76% -> PEAK (> 75%)
        occ_76 = compute_venue_occupancy(venue, make_n_active(76), now=self.ref_now)
        self.assertEqual(occ_76.status, "PEAK")

    def test_defensive_zero_capacity_handling_never_divides_by_zero(self) -> None:
        # Bypass Pydantic validation using model_construct to verify defense-in-depth
        unvalidated_zero_venue = Venue.model_construct(
            id="v_zero",
            name="Closed Court",
            venue_type="basketball_court",
            supported_sports=["basketball"],
            area="Downtown",
            capacity=0,
            amenities=[],
        )

        occ_empty = compute_venue_occupancy(unvalidated_zero_venue, [], now=self.ref_now)
        self.assertEqual(occ_empty.active_count, 0)
        self.assertEqual(occ_empty.utilization_pct, 0)
        self.assertEqual(occ_empty.status, "QUIET")

        active_checkin = VenueCheckIn(
            id="c1",
            venue_id="v_zero",
            user_id="u1",
            checked_in_at=self.ref_now - timedelta(minutes=5),
        )
        occ_non_empty = compute_venue_occupancy(unvalidated_zero_venue, [active_checkin], now=self.ref_now)
        self.assertEqual(occ_non_empty.active_count, 1)
        self.assertEqual(occ_non_empty.utilization_pct, 100)
        self.assertEqual(occ_non_empty.status, "PEAK")


if __name__ == "__main__":
    unittest.main()
