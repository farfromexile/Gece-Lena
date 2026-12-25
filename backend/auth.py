"""Bearer token kimlik doğrulama ve WebSocket yetkilendirme."""

from __future__ import annotations

import secrets
from typing import Optional

from fastapi import Depends, HTTPException, Request, WebSocket, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer_scheme = HTTPBearer(auto_error=False)


def _extract_expected_token(request: Request) -> str:
    state = getattr(request.app.state, "gece_lena", None)
    if state is not None and getattr(state, "config", None) is not None:
        return state.config.api_token
    from backend.config_loader import get_config

    return get_config().api_token


def is_valid_token(candidate: str | None, expected: str) -> bool:
    """Sabit zamanlı token karşılaştırması yapar."""
    if not candidate or not expected:
        return False
    return secrets.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


async def verify_bearer_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> str:
    """Tüm /api/* uçları için Authorization: Bearer <token> doğrulaması."""
    expected = _extract_expected_token(request)
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not is_valid_token(credentials.credentials, expected)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz veya eksik Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


def verify_websocket_token(websocket: WebSocket) -> bool:
    """WebSocket bağlantısında ?token= veya Authorization Bearer başlığını doğrular."""
    state = getattr(websocket.app.state, "gece_lena", None)
    if state is not None and getattr(state, "config", None) is not None:
        expected = state.config.api_token
    else:
        from backend.config_loader import get_config

        expected = get_config().api_token

    token = websocket.query_params.get("token")
    if not token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

    return is_valid_token(token, expected)
