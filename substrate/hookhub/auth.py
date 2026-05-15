import hashlib
import hmac
from typing import Optional

from fastapi import HTTPException, status

from hookhub.models import Partner, partners


def compute_signature(secret: str, timestamp: str, body: bytes) -> str:
    """HMAC-SHA256 over `timestamp.body`, hex-encoded. Mirrors the pattern
    Stripe and GitHub use for webhook signature verification.
    """
    mac = hmac.new(secret.encode("utf-8"), digestmod=hashlib.sha256)
    mac.update(timestamp.encode("utf-8"))
    mac.update(b".")
    mac.update(body)
    return mac.hexdigest()


def verify_signature(
    partner_id: str,
    signature: Optional[str],
    timestamp: Optional[str],
    body: bytes,
) -> Partner:
    if not signature or not timestamp:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing signature or timestamp header",
        )
    partner = partners.get(partner_id)
    if partner is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="unknown partner",
        )
    expected = compute_signature(partner.secret, timestamp, body)
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid signature",
        )
    return partner
