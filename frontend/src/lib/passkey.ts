"use client";
// Passkey (WebAuthn) helpers: Windows Hello fingerprint, face or PIN on this laptop.
// The backend creates the challenge and checks the answer; the private key never leaves the laptop.
// Browsers allow passkeys only on localhost or HTTPS, so this works at http://localhost:3000.

const API = process.env.NEXT_PUBLIC_SAKSHYAM_API ?? "http://localhost:8000";

const b64urlToBuf = (s: string): ArrayBuffer => {
  const pad = "=".repeat((4 - (s.length % 4)) % 4);
  const bin = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out.buffer;
};
const bufToB64url = (b: ArrayBuffer): string => {
  const bytes = new Uint8Array(b);
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};

export const passkeysSupported = () =>
  typeof window !== "undefined" && window.isSecureContext && !!window.PublicKeyCredential;

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API}${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : `HTTP ${r.status}`);
  return data as T;
}

function friendly(e: unknown): Error {
  const name = (e as { name?: string })?.name;
  if (name === "NotAllowedError") return new Error("Cancelled or timed out. Try again and touch the fingerprint sensor.");
  if (name === "InvalidStateError") return new Error("A passkey for this profile already exists on this laptop.");
  if (name === "SecurityError") return new Error("Passkeys work only at http://localhost:3000 or over HTTPS.");
  return e instanceof Error ? e : new Error(String(e));
}

type Opts = { flow_id: string; options: Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any

/** Create a passkey for a demo officer profile (Windows Hello prompt). Only allowed on this laptop. */
export async function registerPasskey(officerId: string): Promise<void> {
  const { flow_id, options: o } = await post<Opts>("/auth/passkey/register/options", { officer_id: officerId });
  let cred: PublicKeyCredential;
  try {
    cred = (await navigator.credentials.create({
      publicKey: {
        ...o,
        challenge: b64urlToBuf(o.challenge),
        user: { ...o.user, id: b64urlToBuf(o.user.id) },
        excludeCredentials: (o.excludeCredentials ?? []).map((c: { id: string; type: "public-key" }) => ({ ...c, id: b64urlToBuf(c.id) })),
      } as PublicKeyCredentialCreationOptions, // rp, user, pubKeyCredParams etc. come from the server
    })) as PublicKeyCredential;
  } catch (e) {
    throw friendly(e);
  }
  const res = cred.response as AuthenticatorAttestationResponse;
  await post("/auth/passkey/register/verify", {
    flow_id,
    credential: {
      id: cred.id,
      rawId: bufToB64url(cred.rawId),
      type: cred.type,
      response: {
        clientDataJSON: bufToB64url(res.clientDataJSON),
        attestationObject: bufToB64url(res.attestationObject),
        transports: res.getTransports?.() ?? [],
      },
      authenticatorAttachment: cred.authenticatorAttachment ?? undefined,
      clientExtensionResults: cred.getClientExtensionResults(),
    },
  });
}

export interface PasskeySession { token: string; officer_id: string; role: string; label: string; expires_at: string }

/** Sign in with the profile's passkey (Windows Hello prompt). Returns a server session. */
export async function signInWithPasskey(officerId: string): Promise<PasskeySession> {
  const { flow_id, options: o } = await post<Opts>("/auth/passkey/login/options", { officer_id: officerId });
  let cred: PublicKeyCredential;
  try {
    cred = (await navigator.credentials.get({
      publicKey: {
        ...o,
        challenge: b64urlToBuf(o.challenge),
        allowCredentials: (o.allowCredentials ?? []).map((c: { id: string; type: "public-key" }) => ({ ...c, id: b64urlToBuf(c.id) })),
      } as PublicKeyCredentialRequestOptions,
    })) as PublicKeyCredential;
  } catch (e) {
    throw friendly(e);
  }
  const res = cred.response as AuthenticatorAssertionResponse;
  return post<PasskeySession>("/auth/passkey/login/verify", {
    flow_id,
    credential: {
      id: cred.id,
      rawId: bufToB64url(cred.rawId),
      type: cred.type,
      response: {
        clientDataJSON: bufToB64url(res.clientDataJSON),
        authenticatorData: bufToB64url(res.authenticatorData),
        signature: bufToB64url(res.signature),
        userHandle: res.userHandle ? bufToB64url(res.userHandle) : null,
      },
      authenticatorAttachment: cred.authenticatorAttachment ?? undefined,
      clientExtensionResults: cred.getClientExtensionResults(),
    },
  });
}

/** Which profiles have a passkey on this laptop (counts). */
export async function passkeyStatus(): Promise<Record<string, number>> {
  try {
    const r = await fetch(`${API}/auth/passkeys`);
    return r.ok ? r.json() : {};
  } catch {
    return {};
  }
}

export async function revokeSession(token: string) {
  try {
    await fetch(`${API}/auth/logout`, { method: "POST", headers: { Authorization: `Bearer ${token}` } });
  } catch {
    /* offline: the session simply expires */
  }
}
