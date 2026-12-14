"""Today screen, setup check and 'update everything'."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import today as td
from app.api.routes_fund import clean
from app.data import jobs
from app.data.db import get_session
from app.deps import _session_ctx

router = APIRouter()


@router.get("/today")
def get_today(db: Session = Depends(get_session)) -> dict:
    return clean(td.today(db))


@router.get("/setup/check")
def get_setup(db: Session = Depends(get_session)) -> dict:
    return td.setup_check(db)


@router.post("/today/refresh")
async def refresh(db: Session = Depends(get_session)) -> dict:
    """Prices, news and IPO data in one go, with a progress bar in the activity tray."""
    async with jobs.tracked(_session_ctx, "refresh_all") as progress:
        return clean(await td.refresh_all(db, progress))
