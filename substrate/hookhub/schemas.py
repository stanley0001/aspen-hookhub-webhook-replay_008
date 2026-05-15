from typing import Optional

from pydantic import BaseModel


class WebhookAck(BaseModel):
    status: str  # "accepted" | "duplicate"
    event_id: str
    partner_id: str


class EventView(BaseModel):
    event_id: str
    partner_id: str
    payload_hash: str
    received_at: str
    marker: Optional[str] = None
