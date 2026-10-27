from __future__ import annotations

import hashlib
import hmac


def verify_meta_signature(raw_body: bytes, signature_header: str | None, app_secret: str) -> bool:
    if not signature_header or not signature_header.startswith("sha256=") or not app_secret:
        return False
    supplied = signature_header.removeprefix("sha256=")
    if len(supplied) != hashlib.sha256().digest_size * 2:
        return False
    try:
        supplied_bytes = bytes.fromhex(supplied)
    except ValueError:
        return False
    expected = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    return hmac.compare_digest(expected, supplied_bytes)
