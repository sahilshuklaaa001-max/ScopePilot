"""Owner and review capability token helpers.

Tokens are returned to the holder once and only their SHA-256 digests are stored.
Random tokens have sufficient entropy to make offline guessing impractical.
"""

import hashlib
import hmac
import secrets


def new_capability() -> str:
    return secrets.token_urlsafe(32)


def capability_digest(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def verify_capability(token: str, expected_digest: str) -> bool:
    return hmac.compare_digest(capability_digest(token), expected_digest)
