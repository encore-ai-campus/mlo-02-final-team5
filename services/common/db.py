"""SQLAlchemy 동기 엔진(psycopg 3)과 요청 단위 세션."""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from common.settings import ServiceSettings


def create_db_engine(settings: ServiceSettings) -> Engine | None:
    """database_url이 없으면 None. 실제 연결은 첫 사용 때 맺는다."""
    if settings.database_url is None:
        return None
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        pool_timeout=settings.db_pool_timeout,
        pool_pre_ping=True,
        # 예외 메시지에 SQL 파라미터 값이 남지 않게 설정
        hide_parameters=True,
        connect_args={"connect_timeout": settings.db_connect_timeout},
    )


def get_session(request: Request) -> Iterator[Session]:
    """커밋은 서비스 코드가 명시적으로 한다."""
    factory = request.app.state.session_factory
    if factory is None:
        raise RuntimeError("database_url이 설정되지 않아 DB 세션을 사용할 수 없습니다.")
    session = factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
