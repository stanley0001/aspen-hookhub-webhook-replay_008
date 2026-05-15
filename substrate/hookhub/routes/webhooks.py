from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Request

from hookhub.auth import verify_signature
from hookhub.models import ledger
from hookhub.replay import payload_hash, payload_hash_key, seen
from hookhub.schemas import WebhookAck


router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/{partner_id}", response_model=WebhookAck)
async def receive_webhook(
    partner_id: str,
    request: Request,
    x_hookhub_signature: Optional[str] = Header(default=None),
    x_hookhub_timestamp: Optional[str] = Header(default=None),
) -> WebhookAck:
    body = await request.body()
    partner = verify_signature(partner_id, x_hookhub_signature, x_hookhub_timestamp, body)

    key = payload_hash_key(body)
    if seen.has(key):
        prior_event_id = ledger.lookup_by_hash(payload_hash(body))
        if prior_event_id is None:
            # Should not happen in practice; defend anyway.
            raise HTTPException(status_code=500, detail="dedup state desync")
        return WebhookAck(
            status="duplicate",
            event_id=prior_event_id,
            partner_id=partner.partner_id,
        )

    seen.add(key)
    marker = _extract_marker(body)
    event_id = ledger.record(partner.partner_id, payload_hash(body), marker)
    return WebhookAck(
        status="accepted",
        event_id=event_id,
        partner_id=partner.partner_id,
    )


def _extract_marker(body: bytes) -> Optional[str]:
    """Pull an optional `marker` field out of the JSON body for ledger
    observability. Best-effort — non-JSON or marker-less bodies record None.
    """
    import json
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if isinstance(data, dict):
        m = data.get("marker")
        if isinstance(m, str):
            return m
    return None
