"""Video analytics – static sample of VA webhook alerts (no live video analytics in this edition)."""
from fastapi import APIRouter, Depends

from ..auth import current_user
from ..services import va_sample

router = APIRouter()


@router.get("/api/va/sample")
async def sample(user=Depends(current_user)):
    return va_sample.summary()
