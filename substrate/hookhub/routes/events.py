from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query

from hookhub.models import ledger, partners
from hookhub.schemas import EventView


router = APIRouter(prefix="/events", tags=["events"])


def _view(event) -> EventView:
    return EventView(
        event_id=event.event_id,
        partner_id=event.partner_id,
        payload_hash=event.payload_hash,
        received_at=event.received_at,
        marker=event.marker,
    )


@router.get("", response_model=List[EventView])
def list_events(partner_id: Optional[str] = Query(default=None)) -> List[EventView]:
    if partner_id is not None:
        if partners.get(partner_id) is None:
            raise HTTPException(status_code=404, detail="unknown partner")
        return [_view(e) for e in ledger.for_partner(partner_id)]
    return [_view(e) for e in ledger.all()]


@router.get("/{event_id}", response_model=EventView)
def get_event(event_id: str) -> EventView:
    for event in ledger.all():
        if event.event_id == event_id:
            return _view(event)
    raise HTTPException(status_code=404, detail="event not found")
