from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional


@dataclass
class Partner:
    partner_id: str
    name: str
    secret: str  # HMAC shared secret


@dataclass
class ProcessedEvent:
    event_id: str
    partner_id: str
    payload_hash: str
    received_at: str
    marker: Optional[str] = None  # surfaced for state-observability


class PartnerStore:
    def __init__(self) -> None:
        self._partners: Dict[str, Partner] = {}

    def add(self, partner: Partner) -> None:
        self._partners[partner.partner_id] = partner

    def get(self, partner_id: str) -> Optional[Partner]:
        return self._partners.get(partner_id)

    def reset(self) -> None:
        self._partners.clear()


class EventLedger:
    """Append-only ledger of webhook deliveries that the service has processed.

    `record` returns the event_id assigned. `lookup_by_hash` returns the most
    recent event matching a payload hash, used by the dedup helper to surface
    the prior event_id back to the caller (idempotent retry semantics).
    """

    def __init__(self) -> None:
        self._events: List[ProcessedEvent] = []
        self._by_hash: Dict[str, str] = {}  # payload_hash -> event_id (last seen)

    def record(self, partner_id: str, payload_hash: str, marker: Optional[str]) -> str:
        event_id = f"evt_{len(self._events) + 1:06d}"
        self._events.append(ProcessedEvent(
            event_id=event_id,
            partner_id=partner_id,
            payload_hash=payload_hash,
            received_at=now_iso(),
            marker=marker,
        ))
        self._by_hash[payload_hash] = event_id
        return event_id

    def lookup_by_hash(self, payload_hash: str) -> Optional[str]:
        return self._by_hash.get(payload_hash)

    def all(self) -> List[ProcessedEvent]:
        return list(self._events)

    def for_partner(self, partner_id: str) -> List[ProcessedEvent]:
        return [e for e in self._events if e.partner_id == partner_id]

    def reset(self) -> None:
        self._events.clear()
        self._by_hash.clear()


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def seed(target: PartnerStore) -> None:
    target.add(Partner(
        partner_id="acme",
        name="Acme Corp",
        secret="acme-shared-secret-9f3a",
    ))
    target.add(Partner(
        partner_id="globex",
        name="Globex Industries",
        secret="globex-shared-secret-71bd",
    ))
    target.add(Partner(
        partner_id="initech",
        name="Initech",
        secret="initech-shared-secret-c4e2",
    ))


partners = PartnerStore()
seed(partners)
ledger = EventLedger()
