"""환경 변수와 .env에서 읽는 서비스 설정."""

from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    """서비스는 이 클래스를 상속해 항목을 추가한다."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        # 검증 오류 메시지에 비밀값이 실리지 않게 입력값 생략
        hide_input_in_errors=True,
    )

    service_name: str
    environment: Literal["local", "dev", "prod"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr | None = None
    db_pool_size: int = 5
    db_pool_timeout: float = 5.0
    db_connect_timeout: int = 3

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper(cls, value: str) -> str:
        return value.upper()
