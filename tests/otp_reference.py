"""Independent test oracle only; RFC 4226 dynamic truncation."""
import base64, hashlib, hmac, struct, time


def code_at(secret, at=None):
    step = int((time.time() if at is None else at) // 30)
    key = base64.b32decode(secret + '=' * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack('>Q', step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f'{(int.from_bytes(digest[offset:offset + 4], "big") & 0x7fffffff) % 1000000:06d}'
