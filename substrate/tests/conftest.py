import json
import time
from typing import Callable, Dict

import pytest
from fastapi.testclient import TestClient

from hookhub import models, replay
from hookhub.auth import compute_signature
from hookhub.main import app


@pytest.fixture(autouse=True)
def _reset_state():
    """Clear partners + ledger + dedup set between tests so order does not matter."""
    models.partners.reset()
    models.seed(models.partners)
    models.ledger.reset()
    replay.seen.reset()
    yield


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture()
def partner_secret() -> Callable[[str], str]:
    def _s(partner_id: str) -> str:
        p = models.partners.get(partner_id)
        assert p is not None, f"unknown partner: {partner_id}"
        return p.secret
    return _s


@pytest.fixture()
def sign() -> Callable[[str, str, bytes], str]:
    """Returns a helper that computes the HMAC signature a partner would attach."""
    def _sign(secret: str, timestamp: str, body: bytes) -> str:
        return compute_signature(secret, timestamp, body)
    return _sign


@pytest.fixture()
def post_webhook(client: TestClient, partner_secret, sign):
    """Convenience: build headers + post a webhook delivery in one call.

    Returns the httpx Response. If `timestamp` is None, a fresh one is stamped.
    If `signature` is None, it's computed from the partner secret.
    """
    def _post(
        partner_id: str,
        body_obj: Dict,
        *,
        timestamp: str = None,
        signature: str = None,
        secret_override: str = None,
    ):
        body_bytes = json.dumps(body_obj, separators=(",", ":"), sort_keys=True).encode("utf-8")
        ts = timestamp if timestamp is not None else str(int(time.time()))
        secret = secret_override if secret_override is not None else partner_secret(partner_id)
        sig = signature if signature is not None else sign(secret, ts, body_bytes)
        headers = {
            "X-Hookhub-Signature": sig,
            "X-Hookhub-Timestamp": ts,
            "Content-Type": "application/json",
        }
        return client.post(f"/webhooks/{partner_id}", content=body_bytes, headers=headers)
    return _post
