from contextlib import asynccontextmanager

import pytest
from fastapi import APIRouter, Depends

from common import get_session

DB_URL = "postgresql+psycopg://app:s3cretpw@127.0.0.1:5432/app"


@pytest.mark.parametrize(("environment", "status"), [("local", 200), ("dev", 200), ("prod", 404)])
def test_docs_are_disabled_only_in_prod(make_client, environment, status):
    client = make_client(environment=environment)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == status


def test_secret_is_hidden_in_settings_repr(make_settings):
    settings = make_settings(database_url=DB_URL)
    assert "s3cretpw" not in repr(settings)
    assert "s3cretpw" not in str(settings.model_dump())


def test_settings_error_does_not_echo_input(make_settings):
    with pytest.raises(ValueError) as error:
        make_settings(database_url=DB_URL, environment="staging")
    assert "s3cretpw" not in str(error.value)
    assert "staging" not in str(error.value)


def test_settings_read_environment_variables(monkeypatch):
    from common import ServiceSettings

    monkeypatch.setenv("SERVICE_NAME", "from-env")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("DATABASE_URL", "")
    settings = ServiceSettings(_env_file=None)
    assert (settings.service_name, settings.log_level, settings.database_url) == (
        "from-env",
        "DEBUG",
        None,
    )


def test_service_lifespan_runs_and_engine_is_disposed(make_settings):
    from fastapi.testclient import TestClient

    from common import create_app

    events = []

    @asynccontextmanager
    async def lifespan(app):
        events.append("start")
        yield
        events.append("stop")

    app = create_app(make_settings(database_url=DB_URL), lifespan=lifespan)
    pool = app.state.db_engine.pool
    with TestClient(app):
        assert events == ["start"]
    assert events == ["start", "stop"]
    assert app.state.db_engine.pool is not pool  # dispose()는 새 풀로 교체


class FakeSession:
    def __init__(self):
        self.calls = []

    def rollback(self):
        self.calls.append("rollback")

    def close(self):
        self.calls.append("close")


@pytest.mark.parametrize(("fail", "expected"), [(False, ["close"]), (True, ["rollback", "close"])])
def test_session_rolls_back_on_error_and_always_closes(make_client, fail, expected):
    router = APIRouter()

    @router.get("/work")
    def work(session=Depends(get_session)):  # noqa: B008
        if fail:
            raise ValueError("boom")
        return {}

    session = FakeSession()
    client = make_client(routers=[router])
    client.app.state.session_factory = lambda: session
    client.get("/work")
    assert session.calls == expected


def test_session_without_database_raises_clear_error(make_client, read_logs):
    router = APIRouter()

    @router.get("/work")
    def work(session=Depends(get_session)):  # noqa: B008
        return {}

    assert make_client(routers=[router]).get("/work").status_code == 500
    out, _ = read_logs()
    assert "database_url이 설정되지 않아" in out
