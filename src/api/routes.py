"""FastAPI route definitions enforcing privacy, consent, and schema contracts."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.auth import Actor, get_store, require_owner
from src.models.schemas import (
    PRIMARY_SPORTS,
    SPORT_CATALOG,
    SUPPORTED_LANGUAGES,
    BuddyConnectRequest,
    ChatRequest,
    ChatResponse,
    CheckInCreate,
    CheckInResponse,
    EnrichedMatchItem,
    MatchItem,
    MatchRequest,
    PublicUserProfile,
    PublicVenue,
    TeamSession,
    TeamSessionCreate,
    TeamSessionJoinRequest,
    UserCreateRequest,
    UserPreferencesUpdate,
    VenueOccupancyResponse,
)
from src.services.chatbot import generate_chat_response
from src.store import (
    ConsentRequiredError,
    DuplicateUserError,
    InMemoryStore,
    KeyNotFoundError,
    SessionCapacityError,
)

router = APIRouter()
Repository = Annotated[InMemoryStore, Depends(get_store)]


@contextmanager
def _validation_errors() -> Iterator[None]:
    """Keep store validation failures consistent across scheduling and onboarding."""
    try:
        yield
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DuplicateUserError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "sports-buddy-find"}


@router.get("/catalog/sports", tags=["catalog"])
def get_sports_catalog() -> dict[str, Any]:
    return {
        "primary_sports": list(PRIMARY_SPORTS),
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "sports": SPORT_CATALOG,
    }


# --- Venues & Live Occupancy ---


@router.get("/venues", response_model=list[PublicVenue], tags=["occupancy"])
def list_venues(
    repo: Repository,
    sport: str | None = Query(default=None, description="Optional sport filter"),
) -> list[PublicVenue]:
    try:
        return repo.list_public_venues(sport=sport)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/venues/{venue_id}/occupancy",
    response_model=VenueOccupancyResponse,
    tags=["occupancy"],
)
def get_venue_occupancy(
    venue_id: str,
    repo: Repository,
) -> VenueOccupancyResponse:
    try:
        return repo.get_venue_occupancy(venue_id)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/checkins",
    response_model=CheckInResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["occupancy"],
)
def create_checkin(
    payload: CheckInCreate,
    actor: Actor,
    repo: Repository,
) -> CheckInResponse:
    require_owner(actor, payload.user_id)
    try:
        return repo.create_checkin(payload)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConsentRequiredError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete(
    "/checkins/{checkin_id}",
    response_model=CheckInResponse,
    tags=["occupancy"],
)
def delete_checkin(
    checkin_id: str,
    actor: Actor,
    repo: Repository,
) -> CheckInResponse:
    try:
        return repo.checkout(checkin_id, user_id=actor)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Partner Matching ---


@router.post(
    "/matches/search",
    response_model=list[MatchItem],
    tags=["matching"],
)
def search_partner_matches(
    payload: MatchRequest,
    actor: Actor,
    repo: Repository,
) -> list[MatchItem]:
    """Return deterministically ranked partner matches adhering to the strict MatchItem schema."""
    if actor:
        if payload.requester_id is not None:
            require_owner(actor, payload.requester_id)
        payload = payload.model_copy(update={"requester_id": actor})
    with _validation_errors():
        return repo.find_matches(payload)


@router.post(
    "/matches/discover",
    response_model=list[EnrichedMatchItem],
    tags=["matching"],
)
def discover_partner_matches(
    payload: MatchRequest,
    actor: Actor,
    repo: Repository,
) -> list[EnrichedMatchItem]:
    """Return enriched public match cards (zero PII/GPS) for the interactive web interface."""
    if actor:
        if payload.requester_id is not None:
            require_owner(actor, payload.requester_id)
        payload = payload.model_copy(update={"requester_id": actor})
    with _validation_errors():
        return repo.discover_enriched_matches(payload)


# --- User Onboarding, Preferences & Network ---


@router.get("/me", tags=["users"])
def my_profile(actor: Actor, repo: Repository) -> PublicUserProfile:
    return repo.get_public_user(actor or "u_me")


@router.get("/users", response_model=list[PublicUserProfile], tags=["users"])
def list_users(actor: Actor, repo: Repository) -> list[PublicUserProfile]:
    if actor:
        raise HTTPException(403, "Use partner matching to find other players.")
    return repo.list_public_users()


@router.get("/users/{user_id}", response_model=PublicUserProfile, tags=["users"])
def get_user(user_id: str, actor: Actor, repo: Repository) -> PublicUserProfile:
    require_owner(actor, user_id)
    try:
        return repo.get_public_user(user_id)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/users",
    response_model=PublicUserProfile,
    status_code=status.HTTP_201_CREATED,
    tags=["users"],
)
def create_user(
    payload: UserCreateRequest,
    actor: Actor,
    repo: Repository,
) -> PublicUserProfile:
    if actor:
        raise HTTPException(403, "Profiles are created automatically at sign-in.")
    with _validation_errors():
        return repo.create_user(payload)


@router.get("/users/{user_id}/active-checkin", tags=["occupancy"])
def get_active_checkin(
    user_id: str,
    actor: Actor,
    repo: Repository,
) -> CheckInResponse | None:
    """Return only the current check-in for restoring the checkout control."""
    require_owner(actor, user_id)
    with _validation_errors():
        return repo.get_active_checkin(user_id)


@router.patch(
    "/users/{user_id}/preferences",
    response_model=PublicUserProfile,
    tags=["users"],
)
def update_preferences(
    user_id: str,
    payload: UserPreferencesUpdate,
    actor: Actor,
    repo: Repository,
) -> PublicUserProfile:
    require_owner(actor, user_id)
    with _validation_errors():
        return repo.update_user_preferences(user_id, payload)


@router.post("/connections", response_model=PublicUserProfile, tags=["network"])
def connect_buddy(
    payload: BuddyConnectRequest,
    actor: Actor,
    repo: Repository,
) -> PublicUserProfile:
    require_owner(actor, payload.user_id)
    try:
        return repo.connect_buddies(payload.user_id, payload.buddy_id)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/users/{user_id}/connections",
    response_model=list[PublicUserProfile],
    tags=["network"],
)
def get_user_connections(
    user_id: str,
    actor: Actor,
    repo: Repository,
) -> list[PublicUserProfile]:
    require_owner(actor, user_id)
    try:
        buddies = repo.list_user_connections(user_id)
        if actor:
            return [buddy.model_copy(update={"location_sharing_enabled": False, "preferences": []})
                    for buddy in buddies]
        return buddies
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Team Runs, Tee Times & Group Sessions ---


@router.get("/sessions", response_model=list[TeamSession], tags=["sessions"])
def list_team_sessions(
    actor: Actor,
    repo: Repository,
    sport: str | None = Query(default=None),
) -> list[TeamSession]:
    try:
        return repo.list_sessions(sport=sport)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post(
    "/sessions",
    response_model=TeamSession,
    status_code=status.HTTP_201_CREATED,
    tags=["sessions"],
)
def create_team_session(
    payload: TeamSessionCreate,
    actor: Actor,
    repo: Repository,
) -> TeamSession:
    require_owner(actor, payload.host_user_id)
    with _validation_errors():
        return repo.create_session(payload)


@router.post(
    "/sessions/{session_id}/join",
    response_model=TeamSession,
    tags=["sessions"],
)
def join_team_session(
    session_id: str,
    payload: TeamSessionJoinRequest,
    actor: Actor,
    repo: Repository,
) -> TeamSession:
    require_owner(actor, payload.user_id)
    try:
        return repo.join_session(session_id, payload.user_id)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except SessionCapacityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post(
    "/sessions/{session_id}/leave",
    response_model=TeamSession,
    tags=["sessions"],
)
def leave_team_session(
    session_id: str,
    payload: TeamSessionJoinRequest,
    actor: Actor,
    repo: Repository,
) -> TeamSession:
    require_owner(actor, payload.user_id)
    try:
        return repo.leave_session(session_id, payload.user_id)
    except KeyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


# --- Trilingual In-App Assistant Chatbot ---


@router.post(
    "/chat",
    response_model=ChatResponse,
    tags=["assistant"],
)
def chat_with_assistant(
    payload: ChatRequest,
    actor: Actor,
    repo: Repository,
) -> ChatResponse:
    """Answer live venue traffic, partner-matching, team-run, and privacy questions in en, zh, or es."""
    if actor:
        payload = payload.model_copy(update={"user_id": actor})
    return generate_chat_response(payload, repo)
