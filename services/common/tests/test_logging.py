import json
import logging
import sys
import time

import pytest

from common.logging import JsonFormatter, is_sensitive_key, redact_text

JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl"


def format_record(message, *args, exc_info=None, **extra) -> dict:
    record = logging.makeLogRecord(
        {"name": "t", "msg": message, "args": args, "exc_info": exc_info, **extra}
    )
    return json.loads(JsonFormatter("svc").format(record))


@pytest.mark.parametrize(
    "key",
    [
        "password",
        "PassWd",
        "client_secret",
        "access_token",
        "Refresh-Token",
        "token",
        "Authorization",
        "set-cookie",
        "otp_code",
        "auth_code",
        "verificationCode",
        "API_KEY",
        "account_number",
        "accountNo",
    ],
)
def test_sensitive_keys(key):
    assert is_sensitive_key(key)


@pytest.mark.parametrize(
    "key", ["payment_token_id", "PaymentTokenId", "token_type", "account_id", "order_id", "code"]
)
def test_ordinary_keys(key):
    assert not is_sensitive_key(key)


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("password=hunter2", "hunter2"),
        ("비밀번호 확인 password: hunter2, 재시도", "hunter2"),
        ('body {"refresh_token": "r-abc123"}', "r-abc123"),
        ("{'passwd': 'two words'}", "two words"),
        ("error: password=hunter2", "hunter2"),
        ("account_number=11012345678901", "11012345678901"),
        ("Authorization: Basic dXNlcjpwYXNz", "dXNlcjpwYXNz"),
        ("Authorization: Bearer abcdef1234567890", "abcdef1234567890"),
        ("header Bearer abcdef1234567890 거절", "abcdef1234567890"),
        (f"토큰{JWT}만료", JWT),
        (f"jwt_{JWT}", JWT),  # 앞 글자에 붙은 JWT
        ("Cookie: sid=aaa111; refresh=bbb222", "bbb222"),
        ("postgresql+psycopg://app:p@ss!word@db:5432/app", "p@ss!word"),
        ("redis://:onlypass@cache:6379/0", "onlypass"),
        ("계좌110-123-456789로 지급", "110-123-456789"),
        ("account 1002-123-456789", "1002-123-456789"),
        ("[type=x, input_value='hunter2', input_type=str]", "hunter2"),
        ("{'token': {'access': 'a-111', 'refresh': 'r-222'}}", "r-222"),
        ('password: ["hunter2"]', "hunter2"),
        ("Authorization: ApiKey abc123xyz", "abc123xyz"),
    ],
)
def test_secret_values_in_text_are_masked(text, secret):
    masked = redact_text(text)
    assert secret not in masked
    assert "***" in masked


@pytest.mark.parametrize(
    "text",
    [
        "결제일 2026-12-30",
        "2026-12-30T12:34:56.789+00:00",
        "id 550e8400-e29b-41d4-a716-446655440000",
        "id 12345678-1234-1234-1234-123456789012",
        "금액 1250000원 (1,250,000)",
        "주문 ORD-20261230-000123",
        "주문 번호 20261230-000123",
        "payment_token_id=tok_123 token_type=bearer",
        "order_id: 1234567890123",
        "GET http://localhost:8000/health/live",
    ],
)
def test_ordinary_values_are_kept(text):
    assert redact_text(text) == text


@pytest.mark.parametrize("text", ["eyJ" * 21000, "input_value=" * 5000], ids=["jwt", "input_value"])
def test_long_input_is_masked_quickly(text):
    # 요청 경로가 로그에 남으므로 긴 입력이 이벤트 루프를 막으면 안 됨
    started_at = time.perf_counter()
    redact_text(text)
    assert time.perf_counter() - started_at < 0.5


def test_message_args_and_nested_extra_are_masked():
    data = format_record(
        "로그인 %s",
        "password=hunter2",
        request={"headers": [{"Authorization": "Bearer abcdef123456"}], "password": "pw-1"},
        items=({"token": {"access": "a-1"}}, "account 110-123-456789"),
        payment_token_id="tok_123",
        amount=15000,
    )
    dumped = json.dumps(data, ensure_ascii=False)
    for secret in ("hunter2", "abcdef123456", "pw-1", "a-1", "110-123-456789"):
        assert secret not in dumped
    assert data["extra"]["payment_token_id"] == "tok_123"
    assert data["extra"]["amount"] == 15000
    assert data["extra"]["request"]["password"] == "***"


def test_traceback_is_masked():
    try:
        try:
            raise KeyError(f"bad token {JWT}")
        except KeyError as cause:
            raise ValueError("password='hunter2'") from cause
    except ValueError:
        data = format_record("실패", exc_info=sys.exc_info())
    assert "ValueError" in data["exception"] and "KeyError" in data["exception"]
    assert "hunter2" not in data["exception"] and JWT not in data["exception"]


def test_broken_format_arguments_do_not_leak():
    data = format_record("%s %s", "password=hunter2")
    assert "hunter2" not in data["message"]


def test_output_fields():
    data = format_record("안녕")
    assert set(data) == {"time", "level", "service", "logger", "message", "request_id"}
    assert data["time"].endswith("+00:00")
    assert (data["service"], data["message"], data["request_id"]) == ("svc", "안녕", None)
