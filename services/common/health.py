"""프로세스 생존(live)과 요청 처리 준비(ready) 확인."""

import logging

from fastapi import APIRouter, Request
from sqlalchemy import text

from common.errors import error_response

router = APIRouter(prefix="/health", tags=["health"])
logger = logging.getLogger("common.health")


@router.get("/live")
async def live() -> dict[str, str]:
    # async: 스레드 풀이 DB 대기로 가득 차도 응답
    return {"status": "ok"}


@router.get("/ready", response_model=None)
def ready(request: Request):
    engine = request.app.state.db_engine
    if engine is not None:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as exc:
            # 예외 원문에는 접속 정보가 있어 종류만 기록
            logger.warning("DB 연결 확인 실패", extra={"error_type": type(exc).__name__})
            return error_response(503, "not_ready", "DB에 연결할 수 없습니다.")
    return {"status": "ok"}
