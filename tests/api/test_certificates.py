from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.adapters.api.dependencies import get_certificate_service, get_current_user
from app.main import app

client = TestClient(app)
BASE = "/api/v1/certificates"


@pytest.fixture(autouse=True)
def service():
    mock = AsyncMock()
    app.dependency_overrides[get_certificate_service] = lambda: mock
    app.dependency_overrides[get_current_user] = lambda: 15
    yield mock
    app.dependency_overrides.clear()


def test_dashboard_and_roster(service):
    service.dashboard.return_value = {"documents": [], "managed_events": []}
    assert client.get(f"{BASE}/me").status_code == 200
    service.dashboard.assert_awaited_once_with(15)
    service.roster.return_value = {"event_id": 7, "event_name": "Форум", "event_date": None, "members": []}
    assert client.get(f"{BASE}/7/roster").status_code == 200
    service.roster.assert_awaited_once_with(7, 15)


def test_download_ignores_other_person_id(service):
    service.download.return_value = b"%PDF-test"
    response = client.get(f"{BASE}/7/download?person_id=2")
    assert response.content == b"%PDF-test"
    assert response.headers["content-type"] == "application/pdf"
    assert "attachment" in response.headers["content-disposition"]
    assert "no-store" in response.headers["cache-control"]
    service.download.assert_awaited_once_with(7, 15)


def test_preview_and_publish(service):
    service.preview.return_value = b"%PDF-test"
    assert client.post(f"{BASE}/7/preview", json={"person_id": 4}).content == b"%PDF-test"
    assert service.preview.await_args.args[:2] == (7, 15)
    data = {
        "frame": "ornate",
        "template": "violet",
        "decisions": [{"person_id": 4, "attended": True, "place": 1, "jury_id": 17}],
    }
    assert client.post(f"{BASE}/7/publish", json=data).status_code == 204
    assert service.publish.await_args.args[:2] == (7, 15)
    request = service.publish.await_args.args[2]
    assert (request.frame, request.template, request.decisions[0].jury_id) == ("ornate", "violet", 17)


@pytest.mark.parametrize(
    "bad",
    [{"place": 0}, {"place": 4}, {"place": True}, {"attended": None}, {"recipient": "Подмена"}, {"jury_id": True}],
)
def test_reject_invalid_result(service, bad):
    data = {"decisions": [{"person_id": 4, "attended": True, **bad}]}
    assert client.post(f"{BASE}/7/publish", json=data).status_code == 422
    service.publish.assert_not_awaited()


@pytest.mark.parametrize("path", ["me", "7/roster", "7/download", "7/publish", "7/preview"])
def test_auth_required(path):
    del app.dependency_overrides[get_current_user]
    method = client.post if path.endswith(("publish", "preview")) else client.get
    assert method(f"{BASE}/{path}").status_code in (401, 403)
