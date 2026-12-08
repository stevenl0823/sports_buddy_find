"""Live venue occupancy service with 90-minute automatic TTL decay."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Iterable

from src.models.schemas import OccupancyStatus, Venue, VenueCheckIn, VenueOccupancyResponse

CHECKIN_TTL_MINUTES: int = 90
CHECKIN_TTL: timedelta = timedelta(minutes=CHECKIN_TTL_MINUTES)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive or timezone-aware datetimes to UTC for safe comparison."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def checkin_expires_at(checked_in_at: datetime, ttl_minutes: int = CHECKIN_TTL_MINUTES) -> datetime:
    """Return the automatic expiration timestamp for a check-in."""
    return ensure_utc(checked_in_at) + timedelta(minutes=ttl_minutes)


def is_checkin_active(
    checkin: VenueCheckIn,
    now: datetime | None = None,
    ttl_minutes: int = CHECKIN_TTL_MINUTES,
) -> bool:
    """Determine whether a check-in is currently active within the 90-minute TTL window."""
    ref_now = ensure_utc(now or datetime.now(timezone.utc))
    checked_in = ensure_utc(checkin.checked_in_at)

    if checkin.checked_out_at is not None:
        checked_out = ensure_utc(checkin.checked_out_at)
        if checked_out <= ref_now:
            return False

    # Future-dated check-ins beyond minor clock skew are not yet active
    if checked_in > ref_now + timedelta(seconds=5):
        return False

    expires = checked_in + timedelta(minutes=ttl_minutes)
    return ref_now < expires


def classify_occupancy_status(utilization_ratio_pct: float) -> OccupancyStatus:
    """Classify venue utilization into QUIET (<40%), MODERATE (40-75%), or PEAK (>75%)."""
    if utilization_ratio_pct < 40.0:
        return "QUIET"
    if utilization_ratio_pct <= 75.0:
        return "MODERATE"
    return "PEAK"


def compute_venue_occupancy(
    venue: Venue,
    checkins: Iterable[VenueCheckIn],
    now: datetime | None = None,
    ttl_minutes: int = CHECKIN_TTL_MINUTES,
) -> VenueOccupancyResponse:
    """Compute active check-ins and occupancy status for a venue.

    Guardrails:
    - Automatically ignores check-ins >= 90 minutes old or manually checked out.
    - Safely handles `capacity <= 0` (even if unvalidated objects are passed) without ZeroDivisionError.
    - Returns aggregate counts only — zero user IDs, raw coordinates, or check-in history.
    """
    ref_now = ensure_utc(now or datetime.now(timezone.utc))
    active_records = [
        c
        for c in checkins
        if c.venue_id == venue.id and is_checkin_active(c, now=ref_now, ttl_minutes=ttl_minutes)
    ]

    active_count = len(active_records)
    sports_counter: Counter[str] = Counter(
        c.sport for c in active_records if c.sport is not None
    )

    if venue.capacity <= 0:
        raw_pct = 0.0 if active_count == 0 else 100.0
        safe_capacity = 0
    else:
        raw_pct = (active_count / venue.capacity) * 100.0
        safe_capacity = venue.capacity

    utilization_pct = int(round(raw_pct))
    status = classify_occupancy_status(raw_pct)

    return VenueOccupancyResponse(
        venue_id=venue.id,
        venue_name=venue.name,
        capacity=safe_capacity,
        active_count=active_count,
        utilization_pct=utilization_pct,
        status=status,
        window_minutes=ttl_minutes,
        active_sports_breakdown=dict(sports_counter),
    )
