from pydantic import BaseModel


class ApplicationInfo(BaseModel):
    name: str
    version: str
    status: str = "running"


class ReadinessCheck(BaseModel):
    application: str = "healthy"


class ReadinessResponse(BaseModel):
    status: str = "ready"
    checks: ReadinessCheck