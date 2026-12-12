"""Map verified Firebase Google sign-ins to public, app-specific player IDs."""

from hashlib import sha256
from threading import local
from typing import Annotated

import cachecontrol
import requests
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth import exceptions
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token

from src.models.schemas import UserCreateRequest
from src.store import DuplicateUserError, InMemoryStore, KeyNotFoundError

_bearer = HTTPBearer(auto_error=False)
_transport = local()


def get_store(request: Request) -> InMemoryStore:
    return request.app.state.store


def _certificate_request() -> GoogleRequest:
    # Honor Google's cache lifetime for signing certificates. Never cache ID tokens.
    if not hasattr(_transport, "request"):
        session = cachecontrol.CacheControl(requests.Session())
        _transport.request = GoogleRequest(session=session)
    return _transport.request


def current_player(
    request: Request,
    repo: Annotated[InMemoryStore, Depends(get_store)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str | None:
    """Only the local demo permits caller-selected identities."""
    project_id = request.app.state.project_id
    if project_id is None:
        return None

    unauthorized = HTTPException(401, "Sign in with Google to continue.", headers={"WWW-Authenticate": "Bearer"})
    if not credentials:
        raise unauthorized
    try:
        claims = id_token.verify_firebase_token(
            credentials.credentials, _certificate_request(), audience=project_id
        )
    except (exceptions.TransportError, requests.RequestException) as exc:
        raise HTTPException(503, "Sign-in verification is temporarily unavailable.") from exc
    except (ValueError, exceptions.GoogleAuthError) as exc:
        raise unauthorized from exc
    uid = claims.get("sub")
    if (
        claims.get("iss") != f"https://securetoken.google.com/{project_id}"
        or claims.get("aud") != project_id
        or not isinstance(uid, str)
        or not 1 <= len(uid) <= 128
        or claims.get("email_verified") is not True
        or claims.get("firebase", {}).get("sign_in_provider") != "google.com"
    ):
        raise unauthorized

    player_id = "player_" + sha256(f"{project_id}:{uid}".encode()).hexdigest()[:32]
    try:
        repo.get_public_user(player_id)
    except KeyNotFoundError:
        # Store only the public first name, never Google contact details or the raw UID.
        first_name = (claims.get("name") or "").strip().split(" ")[0]
        if not first_name or "@" in first_name:
            first_name = "Player"
        try:
            repo.create_user(UserCreateRequest(
                id=player_id, display_name=f"{first_name[:72]} · {player_id[-4:]}",
                home_area="Memphis",
            ))
        except DuplicateUserError:
            pass  # A concurrent first request already completed registration.
    return player_id


Actor = Annotated[str | None, Depends(current_player)]


def require_owner(actor: str | None, user_id: str) -> None:
    if actor is not None and actor != user_id:
        raise HTTPException(403, "This action is limited to your own profile.")
