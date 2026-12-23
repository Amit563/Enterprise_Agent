from pydantic import BaseModel, Field


class ApplicationInfo(BaseModel):
    name: str
    version: str
    status: str = "running"


class ReadinessCheck(BaseModel):
    application: str = "healthy"
    database: str = "healthy"
    schema_status: str = Field(default="current", serialization_alias="schema")


class ReadinessResponse(BaseModel):
    status: str = "ready"
    checks: ReadinessCheck