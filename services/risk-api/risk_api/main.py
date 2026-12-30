"""risk-api 진입점: uvicorn risk_api.main:app"""

from common import ServiceSettings, create_app


class RiskApiSettings(ServiceSettings):
    service_name: str = "risk-api"


app = create_app(RiskApiSettings())
