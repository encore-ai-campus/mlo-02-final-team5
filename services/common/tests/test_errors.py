import pytest
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from common import ApiError

router = APIRouter()


class Login(BaseModel):
    user_id: int
    password: str


@router.post("/login")
def login(body: Login):
    return {}


@router.get("/api-error")
def api_error():
    raise ApiError(409, "order_conflict", "이미 처리된 주문입니다.")


@router.get("/unauthorized")
def unauthorized():
    raise HTTPException(401, "로그인이 필요합니다.", headers={"WWW-Authenticate": "Bearer"})


@router.get("/crash")
def crash():
    raise RuntimeError("internal detail: password=hunter2")


@pytest.fixture
def open_client(make_client):
    # 로그를 잡으려면 테스트 본문에서 앱을 생성해야 함
    return lambda: make_client(routers=[router])


def error_of(response, status):
    assert response.status_code == status
    error = response.json()["error"]
    assert error["request_id"] == response.headers["X-Request-ID"]
    return error


def test_api_error(open_client):
    client = open_client()
    error = error_of(client.get("/api-error"), 409)
    assert (error["code"], error["message"]) == ("order_conflict", "이미 처리된 주문입니다.")


def test_http_exception_keeps_headers(open_client):
    client = open_client()
    response = client.get("/unauthorized")
    assert error_of(response, 401)["code"] == "unauthorized"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_not_found_and_method_not_allowed(open_client):
    client = open_client()
    assert error_of(client.get("/nope"), 404)["code"] == "not_found"
    response = client.delete("/login")
    assert error_of(response, 405)["code"] == "method_not_allowed"
    assert response.headers["Allow"] == "POST"


@pytest.mark.parametrize(
    "request_args",
    [
        {"json": {"user_id": "not-a-number-7731", "password": 99887766}},
        {"json": {"password": "hunter2-secret"}},  # 누락 오류의 input은 본문 전체
        {"content": '{"password": "hunter2-secret"', "headers": {"content-type": "text/json"}},
        {"content": '{"password": hunter2-secret', "headers": {"content-type": "application/json"}},
    ],
)
def test_validation_error_never_echoes_input(open_client, read_logs, request_args):
    client = open_client()
    response = client.post("/login", **request_args)
    error = error_of(response, 422)

    assert error["code"] == "validation_error"
    assert error["details"]
    assert all(set(detail) == {"loc", "type"} for detail in error["details"])
    out, _ = read_logs()
    for text in (response.text, out):
        for value in ("hunter2-secret", "not-a-number-7731", "99887766"):
            assert value not in text


def test_unexpected_error_hides_message_and_keeps_request_id(open_client, read_logs):
    client = open_client()
    response = client.get("/crash", headers={"X-Request-ID": "crash-1"})
    error = error_of(response, 500)

    assert response.headers["X-Request-ID"] == "crash-1"
    assert error["code"] == "internal_error"
    assert "internal detail" not in response.text
    out, logs = read_logs()
    assert "hunter2" not in out
    crash = next(log for log in logs if "exception" in log)
    assert "RuntimeError" in crash["exception"]
    assert crash["request_id"] == "crash-1"
    assert any(log.get("extra", {}).get("status") == 500 for log in logs)
