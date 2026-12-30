# FastAPI 공통 템플릿 (`common`)

리스크 · 추천 서비스가 공통으로 사용하는 서비스 틀입니다. 설정, 로그, 요청 ID, 에러 응답, 헬스 체크, DB 세션을 제공합니다.

## 실행 · 테스트 (PowerShell, 저장소 루트)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e "services[dev]"
.\.venv\Scripts\ruff.exe check services
.\.venv\Scripts\ruff.exe format --check services
.\.venv\Scripts\pytest.exe services
```

`services/.env`를 읽도록 `services` 폴더에서 기동합니다.

```powershell
cd services
..\.venv\Scripts\uvicorn.exe risk_api.main:app --app-dir risk-api
```

Docker 이미지의 빌드 컨텍스트는 `services/`입니다.

```powershell
docker build -f services/risk-api/Dockerfile -t risk-api services
```

## 새 서비스 생성 순서

1. `services/<서비스>/<패키지>/`에 `__init__.py`, `main.py` 생성

   ```python
   from common import ServiceSettings, create_app


   class RecoApiSettings(ServiceSettings):
       service_name: str = "reco-api"


   app = create_app(RecoApiSettings(), routers=[])
   ```

2. `services/pyproject.toml`의 `pythonpath`, `known-first-party`에 추가
3. `services/risk-api/Dockerfile`을 복사해 경로 수정, `tests/` 추가

- 라우터는 `routers`, 시작 · 종료 작업은 `lifespan`으로 전달합니다.
- DB 엔드포인트는 `def`로 작성하고 `Depends(get_session)`으로 세션을 받습니다. 커밋은 직접 호출하며, 예외 시 롤백과 종료는 자동입니다.

## 설정 (환경 변수 · `.env`)

| 환경 변수 | 기본값 | 설명 |
|---|---|---|
| `SERVICE_NAME` | 서비스 코드에 지정 | 로그의 서비스 이름. 공용 `.env`에는 지정 금지 |
| `ENVIRONMENT` | `local` | `local`, `dev`, `prod`. `prod`는 API 문서 비공개 |
| `LOG_LEVEL` | `INFO` | `DEBUG` ~ `ERROR` |
| `DATABASE_URL` | 없음 | `postgresql+psycopg://...`. 없으면 DB 없이 기동 |
| `DB_POOL_SIZE` | `5` | 연결 풀 크기 |
| `DB_POOL_TIMEOUT` | `5` | 풀에서 연결을 기다리는 시간(초) |
| `DB_CONNECT_TIMEOUT` | `3` | DB 접속 제한 시간(초) |

## 응답과 헬스 체크

```json
{"error": {"code": "not_found", "message": "Not Found", "request_id": "..."}}
```

- 의도한 에러는 `raise ApiError(409, "order_conflict", "이미 처리된 주문입니다.")`로 알립니다.
- 422는 `details`에 필드 위치(`loc`)와 오류 종류(`type`)만 담습니다. 입력값은 응답과 로그에서 제외합니다.
- `X-Request-ID`는 영문 · 숫자 · `_` · `-` 1 ~ 64자면 유지하고, 아니면 새로 생성합니다.
- `GET /health/live`는 프로세스만, `GET /health/ready`는 DB 연결(`SELECT 1`)까지 확인하며 실패 시 503입니다.

## 로그 가림 범위

stdout에 한 줄 JSON으로 출력하며, 메시지, `extra`, 트레이스백에서 아래 값을 `***`로 가립니다.

- 키 이름: password, passwd, secret, token, authorization, cookie, otp, 추가 인증 코드(`auth_code` 등), api_key, account_number. `payment_token_id` 같은 ID와 `token_type`은 제외
- 문자열 안의 값: Bearer 토큰, JWT, `key=value` · JSON 꼴의 위 키, URL의 비밀번호, 하이픈으로 묶인 10 ~ 16자리 숫자(덩어리 3개 이상)

한계: 키 없이 값만 남기면(`logger.info("비밀번호 %s", value)`) 가릴 수 없습니다. 비밀값은 로그에 남기지 않는 것이 원칙입니다.
