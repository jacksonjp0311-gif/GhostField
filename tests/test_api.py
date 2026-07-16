from fastapi.testclient import TestClient

from ghostfield.api import create_app
from ghostfield.config import Settings


def test_health_and_empty_status(tmp_path):
    settings = Settings(home=tmp_path, source="synthetic", snapshot_events=False)
    app = create_app(settings, autostart=False)
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["ok"] is True
        status = client.get("/api/status")
        assert status.status_code == 200
        assert status.json()["running"] is False
