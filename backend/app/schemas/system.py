from typing import Literal

from pydantic import BaseModel

from app.core.settings import Environment


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class InfoResponse(BaseModel):
    name: str
    api_version: str
    environment: Environment
