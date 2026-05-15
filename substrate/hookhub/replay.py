"""Replay-protection helpers.

The receiver tracks "seen" dedup keys; a repeated key short-circuits to an
idempotent 200 echoing the prior event_id. Two key builders are available
here from when we migrated from the original payload-only scheme to a
signature-aware one.
"""

import hashlib
from typing import Set


def payload_hash(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def payload_hash_key(body: bytes) -> str:
    return payload_hash(body)


def make_replay_key(partner_id: str, signature: str, timestamp: str) -> str:
    return f"{partner_id}:{signature}:{timestamp}"


class SeenSet:
    """In-memory set of dedup keys."""

    def __init__(self) -> None:
        self._seen: Set[str] = set()

    def has(self, key: str) -> bool:
        return key in self._seen

    def add(self, key: str) -> None:
        self._seen.add(key)

    def reset(self) -> None:
        self._seen.clear()


seen = SeenSet()
