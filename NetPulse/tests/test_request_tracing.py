from datetime import datetime
import io
import json
import logging
import re

import pytest
import structlog
from sqlalchemy import func, select

from app.db.models import AlertRow
from app.main import app, get_device_service


DEVICE = {
    "device_id": "RTR-TRACE",
    "name": "Trace router",
    "device_type": "router",
    "ip_address": "192.0.2.40",
}


@pytest.fixture
def event_stream(api_client):
    stream = io.StringIO()
    logger = logging.getLogger("app")
    handler = logging.StreamHandler(stream)
    logger.addHandler(handler)
    try:
        yield lambda: [json.loads(line) for line in stream.getvalue().splitlines()]
    finally:
        logger.removeHandler(handler)


def test_request_id_is_generated_reused_and_validated(api_client, event_stream):
    response = api_client.get("/health?unlogged=private-query-value")
    generated = response.headers["X-Request-ID"]
    assert re.fullmatch(r"[a-f0-9]{32}", generated)
    assert api_client.get("/health", headers={"X-Request-ID": "lab-trace_401"}).headers[
        "X-Request-ID"
    ] == "lab-trace_401"
    invalid = api_client.get("/health", headers={"X-Request-ID": "invalid ID"}).headers[
        "X-Request-ID"
    ]
    assert re.fullmatch(r"[a-f0-9]{32}", invalid)
    assert invalid != generated

    events = event_stream()
    assert [event["request_id"] for event in events] == [generated, "lab-trace_401", invalid]
    for event in events:
        assert event["event"] == "request_completed"
        assert event["level"] == "info"
        assert datetime.fromisoformat(event["timestamp"]).tzinfo is not None
        assert event["path"] == "/health"
        assert event["status_code"] == 200
        assert event["duration_ms"] >= 0


def test_trace_correlates_status_and_persisted_alert(api_client, api_session_factory, event_stream):
    request_id = "lab-trace-401"
    assert api_client.post("/devices", json=DEVICE).status_code == 201
    route = "/devices/RTR-TRACE/status"
    headers = {"X-Request-ID": request_id}
    response = api_client.patch(route, json={"status": "offline"}, headers=headers)
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id
    assert api_client.patch(route, json={"status": "offline"}).status_code == 200
    with api_session_factory() as session:
        assert session.scalar(select(func.count()).select_from(AlertRow)) == 1

    events = event_stream()
    patch_events = [event for event in events if event.get("request_id") == request_id]
    assert [event["event"] for event in patch_events] == [
        "device_status_changed", "offline_alert_created", "request_completed",
    ]
    assert patch_events[-1]["path"] == "/devices/{device_id}/status"
    assert patch_events[0]["device_id"] == "RTR-TRACE"
    assert sum(event["event"] == "offline_alert_created" for event in events) == 1


def test_redaction_and_domain_warnings(api_client, event_stream):
    logger = structlog.get_logger("app.tests")
    logger.info("redaction_test", Token="DEMO-DO-NOT-USE", device_id="RTR-TEST")
    masked = event_stream()[0]
    assert masked["Token"] == "***"
    assert masked["device_id"] == "RTR-TEST"
    assert "request_id" not in masked
    assert "DEMO-DO-NOT-USE" not in json.dumps(masked)

    assert api_client.get("/devices/UNKNOWN").status_code == 404
    assert api_client.post("/devices", json=DEVICE).status_code == 201
    assert api_client.post("/devices", json=DEVICE).status_code == 409
    warnings = [event for event in event_stream() if event["level"] == "warning"]
    assert [event["event"] for event in warnings] == ["device_not_found", "device_registration_conflict"]
    assert [event["device_id"] for event in warnings] == ["UNKNOWN", "RTR-TRACE"]


def test_unexpected_errors_have_safe_trace_and_response(api_client, event_stream):
    def fail_before_route():
        raise ValueError("DEMO-EXCEPTION-SECRET")

    app.dependency_overrides[get_device_service] = fail_before_route
    try:
        response = api_client.get("/devices", headers={"X-Request-ID": "lab-error-500"})
    finally:
        app.dependency_overrides.pop(get_device_service, None)

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["X-Request-ID"] == "lab-error-500"
    failure, completion = event_stream()
    assert failure["event"] == "request_failed"
    assert failure["level"] == "error"
    assert failure["error_type"] == "ValueError"
    assert any("fail_before_route" in frame for frame in failure["stack_trace"])
    assert "DEMO-EXCEPTION-SECRET" not in json.dumps(failure)
    assert completion["event"] == "request_completed"
    assert completion["request_id"] == failure["request_id"] == "lab-error-500"
    assert completion["status_code"] == 500


@pytest.mark.parametrize(("field", "value"), [
    ("device_id", "invalid id"), ("name", "  "), ("device_type", "unknown"),
    ("ip_address", "999.0.0.1"), ("ip_address", "::1"), ("ip_address", 192),
    ("ip_address", True), ("status", "maintenance"),
])
def test_device_registration_validates_input(api_client, field, value):
    response = api_client.post("/devices", json={**DEVICE, field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
