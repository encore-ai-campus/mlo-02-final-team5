import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    # 개발자의 .env와 환경 변수에 영향받지 않게 분리
    monkeypatch.chdir(tmp_path)
    for name in ("SERVICE_NAME", "ENVIRONMENT", "LOG_LEVEL", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    main = importlib.reload(importlib.import_module("risk_api.main"))
    with TestClient(main.app) as client:
        yield client


def test_risk_api_starts_with_template(client):
    assert client.app.title == "risk-api"
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200
    assert client.get("/nope").json()["error"]["code"] == "not_found"
