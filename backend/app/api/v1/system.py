from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.schemas.system import ApplicationInfo

router = APIRouter(tags=["system"])


@router.get("/info", response_model=ApplicationInfo, summary="Application information")
async def application_info(request: Request) -> ApplicationInfo:
    settings = get_settings()
    return ApplicationInfo(name=settings.app_name, version=settings.app_version)