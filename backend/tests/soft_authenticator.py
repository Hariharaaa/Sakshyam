"""A software WebAuthn authenticator for tests: behaves like Windows Hello (platform authenticator, user verified,
attestation "none") with a real P-256 key pair, and produces the same JSON the frontend sends (base64url)."""
from __future__ import annotations

import hashlib
import json
import os
import struct

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url

UP, UV, AT = 0x01, 0x04, 0x40


class SoftAuthenticator:
    def __init__(self, origin: str = "http://localhost:3000"):
        self.origin = origin
        self.keys: dict[bytes, tuple[ec.EllipticCurvePrivateKey, str, int]] = {}  # cred_id -> (key, rp_id, count)

    def _client_data(self, typ: str, challenge_b64: str, origin: str | None = None) -> bytes:
        return json.dumps({"type": typ, "challenge": challenge_b64, "origin": origin or self.origin,
                           "crossOrigin": False}).encode()

    def create(self, options: dict, origin: str | None = None) -> dict:
        rp_id = options["rp"]["id"]
        key = ec.generate_private_key(ec.SECP256R1())
        cred_id = os.urandom(32)
        nums = key.public_key().public_numbers()
        cose = cbor2.dumps({1: 2, 3: -7, -1: 1, -2: nums.x.to_bytes(32, "big"), -3: nums.y.to_bytes(32, "big")})
        auth_data = (hashlib.sha256(rp_id.encode()).digest() + bytes([UP | UV | AT]) + struct.pack(">I", 0)
                     + b"\x00" * 16 + struct.pack(">H", len(cred_id)) + cred_id + cose)
        self.keys[cred_id] = (key, rp_id, 0)
        cdj = self._client_data("webauthn.create", options["challenge"], origin)
        att = cbor2.dumps({"fmt": "none", "attStmt": {}, "authData": auth_data})
        cid = bytes_to_base64url(cred_id)
        return {"id": cid, "rawId": cid, "type": "public-key",
                "response": {"clientDataJSON": bytes_to_base64url(cdj), "attestationObject": bytes_to_base64url(att),
                             "transports": ["internal"]},
                "authenticatorAttachment": "platform", "clientExtensionResults": {}}

    def get(self, options: dict, origin: str | None = None, cred_id: bytes | None = None) -> dict:
        allowed = [base64url_to_bytes(c["id"]) for c in options.get("allowCredentials", [])]
        cid = cred_id or next(c for c in allowed if c in self.keys)
        key, rp_id, count = self.keys[cid]
        count += 1
        self.keys[cid] = (key, rp_id, count)
        auth_data = hashlib.sha256(options.get("rpId", rp_id).encode()).digest() + bytes([UP | UV]) + struct.pack(">I", count)
        cdj = self._client_data("webauthn.get", options["challenge"], origin)
        sig = key.sign(auth_data + hashlib.sha256(cdj).digest(), ec.ECDSA(hashes.SHA256()))
        c64 = bytes_to_base64url(cid)
        return {"id": c64, "rawId": c64, "type": "public-key",
                "response": {"clientDataJSON": bytes_to_base64url(cdj), "authenticatorData": bytes_to_base64url(auth_data),
                             "signature": bytes_to_base64url(sig), "userHandle": None},
                "authenticatorAttachment": "platform", "clientExtensionResults": {}}
