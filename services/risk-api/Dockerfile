# 빌드 컨텍스트는 services/ : docker build -f services/risk-api/Dockerfile services
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# 공통 패키지 설치(dev 의존성 제외)
COPY pyproject.toml /build/
COPY common /build/common
RUN pip install --no-cache-dir /build && rm -rf /build

WORKDIR /app
COPY risk-api/risk_api ./risk_api

USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "risk_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
