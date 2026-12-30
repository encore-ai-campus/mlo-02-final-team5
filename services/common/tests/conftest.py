import json
import socket

import pytest
from fastapi.testclient import TestClient

from common import ServiceSettings, create_app


def _settings(**overrides) -> ServiceSettings:
    values = {
        "service_name": "test-service",
        "environment": "local",
        "log_level": "INFO",
        "database_url": None,
    }
    return ServiceSettings(_env_file=None, **{**values, **overrides})


@pytest.fixture
def make_settings():
    return _settings


@pytest.fixture
def make_client(capsys):
    """로그 처리기는 생성 시점의 stdout에 연결되므로 테스트 본문에서 호출해야 로그가 잡힌다."""
    clients = []

    def make(routers=(), lifespan=None, **overrides) -> TestClient:
        app = create_app(_settings(**overrides), routers=routers, lifespan=lifespan)
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def read_logs(capsys):
    def read() -> tuple[str, list[dict]]:
        out = capsys.readouterr().out
        logs = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
        assert logs, "로그가 캡처되지 않음"  # 빈 출력에 대한 검사는 항상 통과하므로 방지
        # httpx2는 테스트 클라이언트 자신의 로그라 제외
        logs = [log for log in logs if log["logger"] != "httpx2"]
        return "\n".join(json.dumps(log, ensure_ascii=False) for log in logs), logs

    return read


@pytest.fixture
def closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
