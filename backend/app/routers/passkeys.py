"""Passkey sign-in (WebAuthn): Windows Hello fingerprint, face or PIN on this laptop.

Flow
  setup   : POST /auth/passkey/register/options  -> browser creates a passkey (fingerprint prompt)
            POST /auth/passkey/register/verify   -> public key stored for that officer role
            Setup is allowed only from this machine (localhost): nobody on the Wi-Fi can enrol themselves.
  sign in : POST /auth/passkey/login/options     -> browser signs the challenge (fingerprint prompt)
            POST /auth/passkey/login/verify      -> session token (12 h) for that officer role
  session : GET /auth/session, POST /auth/logout  (header: Authorization: Bearer <token>)

The officer roles are the console's fictional demo profiles. Reviews posted with an analyst session are
recorded under that role's label, checked on the server (see app/auth.py). Browsers allow passkeys only
on localhost or HTTPS, so this works at http://localhost:3000, not on the plain-HTTP Wi-Fi address.
"""
from __future__ import annotations

import hashlib
import json
import secrets
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from webauthn import (generate_authentication_options, generate_registration_options, options_to_json,
                      verify_authentication_response, verify_registration_response)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (AuthenticatorAttachment, AuthenticatorSelectionCriteria,
                                      PublicKeyCredentialDescriptor, ResidentKeyRequirement,
                                      UserVerificationRequirement)

from .. import changelog
from ..auth import LOCAL_HOSTS
from ..config import settings
from ..db import get_db
from ..models import AuthSession, Passkey, utcnow

router = APIRouter(prefix="/auth", tags=["passkey sign-in"])

# Same ids as frontend/src/lib/session.ts. Labels are roles, never personal names.
OFFICERS = {
    "sho-demo": {"role": "sho", "label": "Inspector, SHO Gachibowli PS (demo)"},
    "analyst-demo": {"role": "analyst", "label": "Crime Analyst, Cyberabad Command & Control Centre (demo)"},
    "cp-demo": {"role": "commissioner", "label": "Addl. Commissioner (Crimes), Commissionerate HQ (demo)"},
}
CHALLENGE_TTL = 300
_challenges: dict[str, dict] = {}  # flow_id -> {challenge, officer_id, kind, at}


def _new_flow(kind: str, officer_id: str, challenge: bytes) -> str:
    now = time.time()
    for k in [k for k, v in _challenges.items() if now - v["at"] > CHALLENGE_TTL]:
        _challenges.pop(k, None)
    flow = secrets.token_urlsafe(16)
    _challenges[flow] = {"challenge": challenge, "officer_id": officer_id, "kind": kind, "at": now}
    return flow


def _take_flow(flow_id: str, kind: str) -> dict:
    f = _challenges.pop(flow_id, None)
    if not f or f["kind"] != kind or time.time() - f["at"] > CHALLENGE_TTL:
        raise HTTPException(400, "sign-in request expired; try again")
    return f


def _officer(officer_id: str) -> dict:
    if officer_id not in OFFICERS:
        raise HTTPException(404, "unknown officer profile")
    return OFFICERS[officer_id]


def _local_only(request: Request) -> None:
    if (request.client.host if request.client else "") not in LOCAL_HOSTS:
        raise HTTPException(403, "passkey setup is only allowed on this laptop")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_from_header(db: Session, authorization: str | None) -> AuthSession | None:
    """Valid, unexpired session for 'Authorization: Bearer <token>', else None."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    s = db.scalars(select(AuthSession).where(AuthSession.token_hash == _hash(authorization[7:].strip()))).first()
    if s is None or s.revoked:
        return None
    exp = s.expires_at if s.expires_at.tzinfo else s.expires_at.replace(tzinfo=timezone.utc)
    return s if exp > datetime.now(timezone.utc) else None


class OfficerIn(BaseModel):
    officer_id: str


class VerifyIn(BaseModel):
    flow_id: str
    credential: dict


@router.get("/passkeys")
def passkey_status(db: Session = Depends(get_db)):
    """Which demo profiles have a passkey set up on this laptop (counts only)."""
    rows = db.scalars(select(Passkey)).all()
    return {oid: sum(1 for p in rows if p.officer_id == oid) for oid in OFFICERS}


@router.post("/passkey/register/options")
def register_options(body: OfficerIn, request: Request, db: Session = Depends(get_db)):
    _local_only(request)
    off = _officer(body.officer_id)
    existing = db.scalars(select(Passkey).where(Passkey.officer_id == body.officer_id)).all()
    opts = generate_registration_options(
        rp_id=settings.webauthn_rp_id, rp_name="Sakshyam police console",
        user_id=body.officer_id.encode(), user_name=body.officer_id, user_display_name=off["label"],
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,   # this laptop's Windows Hello
            resident_key=ResidentKeyRequirement.PREFERRED,
            user_verification=UserVerificationRequirement.REQUIRED),     # fingerprint / face / PIN required
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in existing],
    )
    return {"flow_id": _new_flow("register", body.officer_id, opts.challenge), "options": json.loads(options_to_json(opts))}


@router.post("/passkey/register/verify")
def register_verify(body: VerifyIn, request: Request, db: Session = Depends(get_db)):
    _local_only(request)
    f = _take_flow(body.flow_id, "register")
    try:
        v = verify_registration_response(credential=body.credential, expected_challenge=f["challenge"],
                                         expected_rp_id=settings.webauthn_rp_id,
                                         expected_origin=settings.webauthn_origins, require_user_verification=True)
    except Exception as e:
        raise HTTPException(400, f"passkey could not be verified: {e}")
    cred_id = bytes_to_base64url(v.credential_id)
    if db.scalars(select(Passkey).where(Passkey.credential_id == cred_id)).first():
        raise HTTPException(409, "this passkey is already set up")
    db.add(Passkey(officer_id=f["officer_id"], credential_id=cred_id,
                   public_key=bytes_to_base64url(v.credential_public_key), sign_count=v.sign_count))
    changelog.append(db, OFFICERS[f["officer_id"]]["label"], "passkey_registered", "officer", f["officer_id"], {})
    db.commit()
    return {"ok": True, "officer_id": f["officer_id"]}


@router.post("/passkey/login/options")
def login_options(body: OfficerIn, db: Session = Depends(get_db)):
    _officer(body.officer_id)
    keys = db.scalars(select(Passkey).where(Passkey.officer_id == body.officer_id)).all()
    if not keys:
        raise HTTPException(404, "no passkey set up for this profile on this laptop")
    opts = generate_authentication_options(
        rp_id=settings.webauthn_rp_id, user_verification=UserVerificationRequirement.REQUIRED,
        allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(k.credential_id)) for k in keys])
    return {"flow_id": _new_flow("login", body.officer_id, opts.challenge), "options": json.loads(options_to_json(opts))}


@router.post("/passkey/login/verify")
def login_verify(body: VerifyIn, db: Session = Depends(get_db)):
    f = _take_flow(body.flow_id, "login")
    cred_id = body.credential.get("id") or body.credential.get("rawId")
    key = db.scalars(select(Passkey).where(Passkey.credential_id == cred_id, Passkey.officer_id == f["officer_id"])).first()
    if key is None:
        raise HTTPException(401, "this passkey is not set up for this profile")
    try:
        v = verify_authentication_response(credential=body.credential, expected_challenge=f["challenge"],
                                           expected_rp_id=settings.webauthn_rp_id,
                                           expected_origin=settings.webauthn_origins,
                                           credential_public_key=base64url_to_bytes(key.public_key),
                                           credential_current_sign_count=key.sign_count,
                                           require_user_verification=True)
    except Exception as e:
        raise HTTPException(401, f"passkey check failed: {e}")
    key.sign_count, key.last_used_at = v.new_sign_count, utcnow()
    token = secrets.token_urlsafe(32)
    off = OFFICERS[f["officer_id"]]
    expires = utcnow() + timedelta(hours=settings.session_hours)
    db.add(AuthSession(token_hash=_hash(token), officer_id=f["officer_id"], role=off["role"], expires_at=expires))
    changelog.append(db, off["label"], "passkey_sign_in", "officer", f["officer_id"], {})
    db.commit()
    return {"token": token, "officer_id": f["officer_id"], "role": off["role"], "label": off["label"],
            "expires_at": expires.isoformat()}


@router.get("/session")
def current_session(authorization: str | None = Header(None), db: Session = Depends(get_db)):
    s = session_from_header(db, authorization)
    if s is None:
        raise HTTPException(401, "not signed in")
    return {"officer_id": s.officer_id, "role": s.role, "label": OFFICERS[s.officer_id]["label"],
            "expires_at": s.expires_at.isoformat()}


@router.post("/logout")
def logout(authorization: str | None = Header(None), db: Session = Depends(get_db)):
    s = session_from_header(db, authorization)
    if s is not None:
        s.revoked = True
        db.commit()
    return {"ok": True}
