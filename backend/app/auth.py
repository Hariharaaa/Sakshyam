"""Minimal access control for the prototype (real login and roles are roadmap).

ADMIN_TOKEN     - ingest, backfill, trust sync, export, press-note imports, watch-zone deletion.
REVIEWER_TOKEN  - posting review decisions (approve / reject / hold).
Send as header:  X-Admin-Token: <token>   /   X-Reviewer-Token: <token>

If a token is NOT set, the matching endpoints only accept requests from this machine (localhost), so local
development keeps working but nothing is open on the venue Wi-Fi or a deployed host.
"""
from __future__ import annotations

import os
import secrets

from fastapi import Header, HTTPException, Request

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


def _check(request: Request, env_name: str, supplied: str | None) -> None:
    expected = os.getenv(env_name, "").strip()
    if expected:
        if not supplied or not secrets.compare_digest(supplied.strip(), expected):
            raise HTTPException(401, f"missing or wrong {env_name.replace('_', '-').title()} header")
        return
    host = request.client.host if request.client else ""
    if host not in LOCAL_HOSTS:
        raise HTTPException(403, f"{env_name} is not set on the server; this endpoint is limited to localhost")


def require_admin(request: Request, x_admin_token: str | None = Header(None)) -> None:
    _check(request, "ADMIN_TOKEN", x_admin_token)


def require_reviewer(request: Request, x_reviewer_token: str | None = Header(None),
                     x_admin_token: str | None = Header(None)) -> None:
    # an admin token also works for reviews
    admin = os.getenv("ADMIN_TOKEN", "").strip()
    if admin and x_admin_token and secrets.compare_digest(x_admin_token.strip(), admin):
        return
    # A passkey (fingerprint) session: only the analyst role may record decisions.
    s = _passkey_session(request)
    if s is not None:
        if s.role != "analyst":
            raise HTTPException(403, "only an analyst can record a decision")
        return
    _check(request, "REVIEWER_TOKEN", x_reviewer_token)


def _passkey_session(request: Request):
    authz = request.headers.get("authorization")
    if not authz:
        return None
    from .db import SessionLocal
    from .routers.passkeys import session_from_header
    with SessionLocal() as db:
        return session_from_header(db, authz)
