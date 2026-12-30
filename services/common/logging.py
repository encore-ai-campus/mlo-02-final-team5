"""한 줄 JSON 로그와 민감정보 가림."""

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

MASK = "***"

# 키 이름은 소문자로 바꾸고 '-', '_'를 뺀 뒤 비교
_SENSITIVE_PARTS = (
    "password",
    "passwd",
    "secret",
    "authorization",
    "cookie",
    "apikey",
    "accountnumber",
    "authcode",
    "authenticationcode",
    "verificationcode",
    "mfacode",
    "stepupcode",
)

_TEXT_PATTERNS = tuple(
    (re.compile(pattern, re.ASCII | re.IGNORECASE), replacement)
    for pattern, replacement in (
        (r"\b(bearer\s+)[A-Za-z0-9._~+/=-]{8,}", rf"\1{MASK}"),
        # JWT. 첫 덩어리에 eyJ 재등장을 막아 긴 입력에서도 선형 시간
        (r"eyJ(?:(?!eyJ)[A-Za-z0-9_-])*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*", MASK),
        (r"""(://[^/\s:@'"]*:)[^/\s'"]*@""", rf"\1{MASK}@"),  # URL 안의 비밀번호
        (r"input_value=[^\n]*", f"input_value={MASK}"),  # pydantic 오류, 줄 끝까지
    )
)
_ACCOUNT = re.compile(r"(?<![A-Za-z0-9_-])\d+(?:-\d+){2,}(?![A-Za-z0-9_-])", re.ASCII)
# key=value, key: value, JSON · repr 꼴의 '키와 구분자'
_KEY = re.compile(r"""(?<![A-Za-z0-9_-])([A-Za-z0-9_-]+)\\?["']?[ \t]*[:=][ \t]*""")
_VALUE = re.compile(
    r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|(?:(?:bearer|basic|token)[ \t]+)?[^\s,;&}\])]+""",
    re.IGNORECASE,
)
_REST_OF_LINE = re.compile(r"[^\n]+")


def is_sensitive_key(key: str) -> bool:
    name = key.lower().replace("-", "").replace("_", "")
    if any(part in name for part in _SENSITIVE_PARTS):
        return True
    if name.startswith("otp") or name.endswith(("otp", "accountno")):
        return True
    # payment_token_id 같은 ID와 token_type은 제외
    return "token" in name and not name.endswith(("tokenid", "tokenids", "tokentype"))


def _mask_pairs(text: str) -> str:
    parts, done = [], 0
    for match in _KEY.finditer(text):
        if match.start() < done or not is_sensitive_key(match[1]):
            continue
        first = text[match.end() : match.end() + 1]
        quoted = first in ('"', "'")
        # 줄 끝까지 가리는 경우: 중첩 객체 · 목록(안쪽 키로는 판별 불가),
        # 따옴표 없는 Cookie(여러 쌍) · Authorization(방식 + 값) 헤더
        key = match[1].lower()
        header = not quoted and ("cookie" in key or "authorization" in key)
        pattern = _REST_OF_LINE if first in ("{", "[") or header else _VALUE
        value = pattern.match(text, match.end())
        if value is None:
            continue
        quote = value[0][0] if quoted else ""
        parts += [text[done : match.end()], quote, MASK, quote]
        done = value.end()
    return "".join(parts) + text[done:]


def redact_text(text: str) -> str:
    for pattern, replacement in _TEXT_PATTERNS:
        text = pattern.sub(replacement, text)
    # 계좌번호 형태: 하이픈으로 묶인 숫자 10 ~ 16자리 (날짜는 8자리라 제외)
    text = _ACCOUNT.sub(
        lambda m: MASK if 10 <= len(m[0].replace("-", "")) <= 16 else m[0],
        text,
    )
    return _mask_pairs(text)


def redact(value: object) -> object:
    if isinstance(value, dict):
        return {
            redact_text(str(k)): MASK if is_sensitive_key(str(k)) else redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list | tuple | set | frozenset):
        return [redact(v) for v in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    return redact_text(str(value))


# extra로 넘긴 항목만 골라내기 위한 LogRecord 기본 속성
_RESERVED = frozenset(vars(logging.makeLogRecord({}))) | {
    "message",
    "asctime",
    "taskName",
    "color_message",  # uvicorn이 붙이는 색상용 중복 메시지
}


class JsonFormatter(logging.Formatter):
    def __init__(self, service_name: str) -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        try:
            message = record.getMessage()
        except Exception:
            # 인자가 어긋난 로그를 logging이 원문으로 출력하지 않게 직접 처리
            message = f"{record.msg} {record.args}"
        data = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "message": redact_text(message),
            "request_id": request_id_var.get(),
        }
        extra = {k: v for k, v in vars(record).items() if k not in _RESERVED}
        if extra:
            data["extra"] = redact(extra)
        if record.exc_info:
            data["exception"] = redact_text(self.formatException(record.exc_info))
        if record.stack_info:
            data["stack"] = redact_text(record.stack_info)
        return json.dumps(data, ensure_ascii=False)


def configure_logging(service_name: str, level: str) -> None:
    # 콘솔 인코딩(cp949 등)에 없는 문자 때문에 출력이 실패하지 않게 설정
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service_name))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.setLevel(logging.NOTSET)
        # 기본 접근 로그는 쿼리 문자열이 남아 끔
        logger.propagate = name != "uvicorn.access"
