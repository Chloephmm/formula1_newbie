import hashlib
import hmac
import time
import uuid


def signed(key, path, body):
    stamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    return {
        "X-Time": stamp,
        "X-Nonce": nonce,
        "X-Signature": digest(key, path, stamp, nonce, body),
        "Content-Type": "application/json",
    }


def digest(key, path, stamp, nonce, body):
    return hmac.new(
        key.encode(), f"{path}.{stamp}.{nonce}.".encode() + body, hashlib.sha256
    ).hexdigest()
