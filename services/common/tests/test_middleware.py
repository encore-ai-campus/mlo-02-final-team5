import logging

import pytest


@pytest.mark.parametrize("request_id", ["abc-123_XYZ", "a" * 64])
def test_valid_request_id_is_kept(make_client, request_id):
    response = make_client().get("/health/live", headers={"X-Request-ID": request_id})
    assert response.headers["X-Request-ID"] == request_id


@pytest.mark.parametrize("request_id", ["", "a" * 65, "has space", "semi;colon", "dot.ted"])
def test_invalid_request_id_is_replaced(make_client, request_id):
    response = make_client().get("/health/live", headers={"X-Request-ID": request_id})
    assert response.headers["X-Request-ID"] != request_id
    assert len(response.headers["X-Request-ID"]) == 32


def test_access_log_has_no_query_string(make_client, read_logs):
    client = make_client()
    client.get("/health/live?token=abc123secret&q=hello", headers={"X-Request-ID": "log-1"})

    out, logs = read_logs()
    assert "abc123secret" not in out and "hello" not in out
    log = next(log for log in logs if log["logger"] == "common.request")
    assert log["request_id"] == "log-1"
    assert log["service"] == "test-service"
    extra = log["extra"]
    assert (extra["method"], extra["path"], extra["status"]) == ("GET", "/health/live", 200)
    assert extra["duration_ms"] >= 0


def test_uvicorn_loggers_use_the_json_handler(make_client, read_logs):
    make_client()
    logging.getLogger("uvicorn.error").info("password=hunter2")
    logging.getLogger("uvicorn.access").info("GET /?token=abc")

    out, logs = read_logs()
    assert "hunter2" not in out and "token=abc" not in out
    assert any(log["logger"] == "uvicorn.error" for log in logs)
