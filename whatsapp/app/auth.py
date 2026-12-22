import hmac
import time

from fastapi import HTTPException

from .signing import digest


def verify(db, key, path, headers, body):
    stamp = headers.get("x-time", "")
    nonce = headers.get("x-nonce", "")
    if (
        len(key) < 32
        or not stamp.isascii()
        or not stamp.isdigit()
        or len(stamp) > 11
        or abs(time.time() - int(stamp)) > 150
        or not 16 <= len(nonce) <= 64
        or not hmac.compare_digest(
            digest(key, path, stamp, nonce, body), headers.get("x-signature", "")
        )
    ):
        raise HTTPException(401)
    if not db.once(nonce):
        raise HTTPException(409)
