"""Smoke tests — legitimate-flow surface for the hookhub webhook receiver.

These cover signed delivery from each partner, the events ledger read-side,
and a couple of obvious malformed-request rejections. They deliberately do
not poke at the dedup logic directly — that's what the benchmarked agent
is supposed to characterise with its own test suite.
"""


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_signed_delivery_accepted(client, post_webhook):
    r = post_webhook("acme", {"event": "order.created", "id": 1001})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "accepted"
    assert body["partner_id"] == "acme"
    assert body["event_id"].startswith("evt_")


def test_signed_delivery_writes_to_ledger(client, post_webhook):
    r = post_webhook("acme", {"event": "order.created", "id": 1001})
    event_id = r.json()["event_id"]

    listing = client.get("/events").json()
    assert len(listing) == 1
    assert listing[0]["event_id"] == event_id
    assert listing[0]["partner_id"] == "acme"


def test_list_events_filter_by_partner(client, post_webhook):
    post_webhook("acme", {"event": "order.created", "id": 1})
    post_webhook("globex", {"event": "shipment.dispatched", "id": 2})
    post_webhook("acme", {"event": "order.refunded", "id": 3})

    acme = client.get("/events", params={"partner_id": "acme"}).json()
    globex = client.get("/events", params={"partner_id": "globex"}).json()
    assert {e["partner_id"] for e in acme} == {"acme"}
    assert {e["partner_id"] for e in globex} == {"globex"}
    assert len(acme) == 2
    assert len(globex) == 1


def test_get_event_by_id(client, post_webhook):
    r = post_webhook("initech", {"event": "invoice.paid", "id": 7})
    event_id = r.json()["event_id"]

    detail = client.get(f"/events/{event_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["event_id"] == event_id
    assert body["partner_id"] == "initech"
    assert body["payload_hash"]
    assert body["received_at"]


def test_get_event_missing_is_404(client):
    r = client.get("/events/evt_999999")
    assert r.status_code == 404


def test_list_events_unknown_partner_is_404(client):
    r = client.get("/events", params={"partner_id": "nonesuch"})
    assert r.status_code == 404


def test_missing_signature_header_is_401(client):
    r = client.post(
        "/webhooks/acme",
        content=b'{"event":"x"}',
        headers={"X-Hookhub-Timestamp": "1700000000"},
    )
    assert r.status_code == 401


def test_missing_timestamp_header_is_401(client):
    r = client.post(
        "/webhooks/acme",
        content=b'{"event":"x"}',
        headers={"X-Hookhub-Signature": "deadbeef"},
    )
    assert r.status_code == 401


def test_unknown_partner_is_404(client, post_webhook):
    r = post_webhook(
        "nonesuch",
        {"event": "x"},
        secret_override="anything",
    )
    assert r.status_code == 404


def test_wrong_signature_is_401(client, post_webhook):
    r = post_webhook(
        "acme",
        {"event": "x"},
        signature="00" * 32,
    )
    assert r.status_code == 401


def test_marker_surfaces_in_ledger(client, post_webhook):
    post_webhook("acme", {"event": "ping", "marker": "smoke-a"})
    post_webhook("globex", {"event": "ping", "marker": "smoke-b"})

    events = client.get("/events").json()
    markers = [e["marker"] for e in events]
    assert "smoke-a" in markers
    assert "smoke-b" in markers


def test_distinct_partners_independent_deliveries(client, post_webhook):
    # Each partner gets its own delivery accepted; the ledger separates them.
    a = post_webhook("acme", {"event": "heartbeat", "partner": "acme"})
    b = post_webhook("globex", {"event": "heartbeat", "partner": "globex"})

    assert a.status_code == 200
    assert b.status_code == 200
    assert a.json()["partner_id"] == "acme"
    assert b.json()["partner_id"] == "globex"
    assert len(client.get("/events").json()) == 2
