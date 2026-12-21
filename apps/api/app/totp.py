"""RFC 6238 TOTP via cryptography's audited primitive (SHA-1, 6 digits, 30 s).
No custom OTP cryptographic implementation. Compatible with existing Base32 secrets.
"""
import base64
import hmac
import secrets
import time
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor.totp import TOTP


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode('ascii')


def primitive(secret: str) -> TOTP:
    key = base64.b32decode(secret.upper() + '=' * (-len(secret) % 8))
    return TOTP(key, 6, hashes.SHA1(), 30)


def provisioning_uri(secret: str, account: str) -> str:
    return primitive(secret).get_provisioning_uri(account, 'SENTINEL AI')


def match_step(secret: str, code: str, at: float | None = None) -> int | None:
    """Accept at most the immediately previous/current/next time step."""
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    step = int((time.time() if at is None else at) // 30)
    generator = primitive(secret)
    matches = [s for s in (step - 1, step, step + 1) if s >= 0 and hmac.compare_digest(generator.generate(s * 30), code.encode('ascii'))]
    return max(matches) if matches else None
