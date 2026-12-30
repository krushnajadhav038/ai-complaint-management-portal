from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.services.complaints import get_distinct_products

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("", response_model=list[str])
async def list_products(db: AsyncSession = Depends(get_db)) -> list[str]:
    return await get_distinct_products(db)
