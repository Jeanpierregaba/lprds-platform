"""Thème saisonnier du site vitrine — SANS authentification.

Seconde route publique du projet après le blog, et pour la même raison : le
site vitrine s'adresse à des visiteurs sans compte. Elle n'expose qu'un code
de thème (`noel`, `paques`, …) pour un établissement désigné par son CODE,
jamais par son UUID.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.theming import service
from app.modules.theming.schemas import ThemeResponse

router = APIRouter(prefix="/public/theming", tags=["theming-public"])


@router.get("/{establishment_code}", response_model=ThemeResponse)
async def read_public_theme(
    establishment_code: str,
    db: AsyncSession = Depends(get_db),
) -> ThemeResponse:
    return await service.get_public_theme(establishment_code, db)
