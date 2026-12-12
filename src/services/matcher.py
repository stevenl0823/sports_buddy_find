"""Deterministic multi-factor partner matching algorithm (0-100 compatibility score).

Architecture:
1. Hard Filters (Strict Eligibility Gate):
   - Excludes self-matches (`requester_id == candidate_id`).
   - Excludes mismatched sports (`request.sport != candidate.sport`).
   - Excludes mismatched weekdays (`request.day_of_week != candidate.day_of_week`).
   - Excludes zero-overlap availability windows (`overlap_minutes <= 0`).
2. Weighted Soft Factors (0-100 points total):
   - Venue / Coarse Proximity Match: up to 25 pts (never exposes raw lat/lng)
   - Time Overlap Duration:          up to 20 pts (scaled vs 120-min full session)
   - Skill-Tier Proximity:           up to 35 pts (0-4 tier delta)
   - Game Format & Training Plan:    up to 20 pts (e.g. 5v5, doubles, 18-hole, leg_day)
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from src.models.schemas import MatchCandidate, MatchItem, MatchRequest, Venue

MAX_VENUE_POINTS: int = 25
MAX_TIME_POINTS: int = 20
MAX_SKILL_POINTS: int = 35
MAX_FORMAT_POINTS: int = 20

SKILL_DIFF_POINTS: dict[int, int] = {
    0: 35,
    1: 28,
    2: 16,
    3: 6,
    4: 0,
}


@dataclass(frozen=True)
class MatchEvaluation:
    """Detailed evaluation outcome (includes hard-filter exclusions for auditing & unit tests)."""

    candidate_id: str
    score: int
    overlap_minutes: int
    match_reasons: list[str]
    excluded: bool
    distance_band: str = "Unspecified"

    def to_match_item(self) -> MatchItem:
        return MatchItem(
            candidate_id=self.candidate_id,
            score=self.score,
            overlap_minutes=self.overlap_minutes,
            match_reasons=list(self.match_reasons),
        )


def compute_haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute surface distance in kilometers internally (never exposed directly in APIs)."""
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def compute_overlap_minutes(req_bounds: tuple[int, int], cand_bounds: tuple[int, int]) -> int:
    """Calculate strict overlap in minutes between two (start_min, end_min) intervals."""
    overlap_start = max(req_bounds[0], cand_bounds[0])
    overlap_end = min(req_bounds[1], cand_bounds[1])
    return max(0, overlap_end - overlap_start)


def _humanize_plan(tag: str) -> str:
    return tag.replace("_", " ").strip()


def _score_venue_and_distance(
    request: MatchRequest,
    candidate: MatchCandidate,
    venues_by_id: Mapping[str, Venue] | None = None,
) -> tuple[int, str | None, str]:
    """Return (points, optional_match_reason, coarse_distance_band)."""
    req_venue = request.venue_id.strip() if request.venue_id else None
    cand_venue = candidate.venue_id.strip() if candidate.venue_id else None

    if req_venue and cand_venue and req_venue.lower() == cand_venue.lower():
        return MAX_VENUE_POINTS, "Same venue", "Same venue"

    distance_km = candidate.distance_km
    if (
        distance_km is None
        and req_venue
        and cand_venue
        and venues_by_id is not None
    ):
        v1 = venues_by_id.get(req_venue)
        v2 = venues_by_id.get(cand_venue)
        if v1 is None or v2 is None:
            lower_map = {k.lower(): v for k, v in venues_by_id.items()}
            v1 = v1 or lower_map.get(req_venue.lower())
            v2 = v2 or lower_map.get(cand_venue.lower())
        if v1 and v2 and v1.lat is not None and v1.lng is not None and v2.lat is not None and v2.lng is not None:
            distance_km = compute_haversine_km(v1.lat, v1.lng, v2.lat, v2.lng)

    if distance_km is not None:
        if distance_km <= 2.0:
            return 18, "Nearby venue (<2 km)", "< 2 km"
        if distance_km <= 5.0:
            return 12, "Same neighborhood (2-5 km)", "2-5 km"
        if distance_km <= 15.0:
            return 6, "Metro area (5-15 km)", "5-15 km"
        return 2, None, "> 15 km"

    if not req_venue or not cand_venue:
        return 12, "Flexible venue", "Flexible"

    return 5, None, "Different venue"


def _score_time_overlap(overlap_minutes: int) -> tuple[int, str]:
    """Scale overlap duration up to 20 points (120 minutes = full 20-point session)."""
    scaled = round(MAX_TIME_POINTS * min(overlap_minutes, 120) / 120.0)
    points = max(1, min(MAX_TIME_POINTS, scaled))
    return points, f"{overlap_minutes}-min time overlap"


def _score_skill_proximity(req_skill: int, cand_skill: int) -> tuple[int, str | None]:
    """Score skill-tier delta (0..4) up to 35 points."""
    diff = abs(req_skill - cand_skill)
    points = SKILL_DIFF_POINTS.get(diff, 0)
    if diff == 0:
        return points, "Exact skill match"
    if diff == 1:
        return points, "Skill within 1 tier"
    if diff == 2:
        return points, "Skill within 2 tiers"
    return points, None


def _score_format_and_plan(request: MatchRequest, candidate: MatchCandidate) -> tuple[int, list[str]]:
    """Score game format (e.g. 5v5, doubles, 18-hole) and training/muscle plan (e.g. leg_day)."""
    req_fmt = request.format.strip() if request.format else None
    cand_fmt = candidate.format.strip() if candidate.format else None
    req_plan = request.training_plan.strip() if request.training_plan else None
    cand_plan = candidate.training_plan.strip() if candidate.training_plan else None

    has_fmt_pair = bool(req_fmt and cand_fmt)
    has_plan_pair = bool(req_plan and cand_plan)

    reasons: list[str] = []

    if has_fmt_pair and has_plan_pair:
        points = 0
        if req_fmt.lower() == cand_fmt.lower():
            points += 10
            reasons.append(f"Matching {req_fmt} format")
        if req_plan.lower() == cand_plan.lower():
            points += 10
            reasons.append(f"Same training plan ({_humanize_plan(req_plan)})")
        return points, reasons

    if has_fmt_pair:
        if req_fmt.lower() == cand_fmt.lower():
            return MAX_FORMAT_POINTS, [f"Matching {req_fmt} format"]
        return 0, []

    if has_plan_pair:
        if req_plan.lower() == cand_plan.lower():
            return MAX_FORMAT_POINTS, [f"Same training plan ({_humanize_plan(req_plan)})"]
        return 0, []

    # At least one side is open/flexible on format and training plan
    return 10, ["Flexible format"]


def evaluate_candidate(
    request: MatchRequest,
    candidate: MatchCandidate,
    venues_by_id: Mapping[str, Venue] | None = None,
) -> MatchEvaluation:
    """Evaluate a single candidate against hard filters first, then deterministic soft weights."""
    # --- Stage 1: Hard Filters ---
    if request.requester_id and request.requester_id == candidate.candidate_id:
        return MatchEvaluation(
            candidate_id=candidate.candidate_id,
            score=0,
            overlap_minutes=0,
            match_reasons=["Self match"],
            excluded=True,
        )

    if request.sport != candidate.sport:
        return MatchEvaluation(
            candidate_id=candidate.candidate_id,
            score=0,
            overlap_minutes=0,
            match_reasons=["Sport mismatch"],
            excluded=True,
        )

    if request.day_of_week != candidate.day_of_week:
        return MatchEvaluation(
            candidate_id=candidate.candidate_id,
            score=0,
            overlap_minutes=0,
            match_reasons=["Weekday mismatch"],
            excluded=True,
        )

    overlap_minutes = compute_overlap_minutes(request.window_bounds(), candidate.window_bounds())
    if overlap_minutes <= 0:
        return MatchEvaluation(
            candidate_id=candidate.candidate_id,
            score=0,
            overlap_minutes=0,
            match_reasons=["No time overlap"],
            excluded=True,
        )

    # --- Stage 2: Weighted Soft Factors ---
    reasons: list[str] = []

    venue_pts, venue_reason, distance_band = _score_venue_and_distance(
        request=request,
        candidate=candidate,
        venues_by_id=venues_by_id,
    )
    if venue_reason:
        reasons.append(venue_reason)

    time_pts, time_reason = _score_time_overlap(overlap_minutes)
    reasons.append(time_reason)

    skill_pts, skill_reason = _score_skill_proximity(request.skill_level, candidate.skill_level)
    if skill_reason:
        reasons.append(skill_reason)

    fmt_pts, fmt_reasons = _score_format_and_plan(request, candidate)
    reasons.extend(fmt_reasons)

    total_score = max(1, min(100, venue_pts + time_pts + skill_pts + fmt_pts))

    return MatchEvaluation(
        candidate_id=candidate.candidate_id,
        score=total_score,
        overlap_minutes=overlap_minutes,
        match_reasons=reasons,
        excluded=False,
        distance_band=distance_band,
    )


def search_matches(
    request: MatchRequest,
    candidates: Iterable[MatchCandidate],
    venues_by_id: Mapping[str, Venue] | None = None,
) -> list[MatchItem]:
    """Filter out hard-excluded candidates and return deterministically ranked MatchItem results."""
    evaluations = [
        evaluate_candidate(request, candidate, venues_by_id=venues_by_id)
        for candidate in candidates
    ]
    passing = [ev for ev in evaluations if not ev.excluded and ev.score > 0]
    passing.sort(key=lambda ev: (-ev.score, -ev.overlap_minutes, ev.candidate_id))
    return [ev.to_match_item() for ev in passing]
