from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()

DASHBOARD_HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"


@router.get("/", include_in_schema=False)
@router.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD_HTML, media_type="text/html; charset=utf-8")
