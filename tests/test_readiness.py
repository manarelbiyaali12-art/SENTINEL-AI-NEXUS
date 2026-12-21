from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from apps.api.app.main import app
from apps.api.app.database import engine

def test_database_failure_marks_service_unready(monkeypatch, lifespan_app):
    def unavailable():
        raise OperationalError("SELECT 1", {}, RuntimeError("private diagnostic"))
    monkeypatch.setattr(engine, "connect", unavailable)
    client = TestClient(app)
    result = client.get("/api/v1/ready")
    assert result.status_code == 503
    assert "private diagnostic" not in result.text
    assert client.get("/api/v1/health").status_code == 200
