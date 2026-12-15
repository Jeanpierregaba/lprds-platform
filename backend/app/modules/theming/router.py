from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.i18n import t
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.models import User, UserRole
from app.modules.theming import service
from app.modules.theming.schemas import ThemeResponse, ThemeUpdateRequest

router = APIRouter(prefix="/theming", tags=["theming"])


@router.get("/current", response_model=ThemeResponse)
async def read_current_theme(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ThemeResponse:
    """Thème en vigueur pour l'établissement de l'appelant.

    ⚠️ Ouvert à **tout compte authentifié**, sans aucune permission RBAC, et
    c'est délibéré : le décor s'affiche pour les parents, les éducatrices et
    l'administration — le cacher derrière une permission rendrait l'interface
    différente selon les droits, ce qui n'a aucun sens pour une décoration.
    Elle ne révèle rien : un seul code, déjà visible à l'œil nu sur l'écran.
    """
    return await service.get_theme(current_user.establishment_id, db)


@router.put("/current", response_model=ThemeResponse)
async def update_current_theme(
    payload: ThemeUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> ThemeResponse:
    """Change (ou éteint) le thème de l'établissement — **ADMIN seulement**.

    ⚠️ `require_roles(ADMIN)` et pas une permission RBAC déléguable, au même
    titre que les paramètres de la bibliothèque : ce réglage change
    l'apparence de la plateforme POUR TOUT LE MONDE, personnel et parents, et
    jusque sur le site vitrine public. Ce n'est pas un geste quotidien qu'on
    confie avec un module, c'est une décision d'établissement.

    ⚠️ Le superadmin est exclu (403), comme partout ailleurs : il gère le
    SaaS, pas la décoration d'une crèche — et il n'a de toute façon pas
    d'établissement à décorer.
    """
    if current_user.establishment_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=t("errors.common.no_establishment"),
        )
    return await service.set_theme(current_user.establishment_id, payload.theme, db)
