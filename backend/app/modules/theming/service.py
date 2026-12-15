import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.i18n import t
from app.modules.establishments.models import Establishment, SeasonalTheme
from app.modules.theming.schemas import ThemeResponse


async def _establishment_or_404(
    establishment_id: uuid.UUID, db: AsyncSession
) -> Establishment:
    etab = await db.get(Establishment, establishment_id)
    if etab is None or not etab.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.common.establishment_not_found"),
        )
    return etab


async def get_theme(
    establishment_id: uuid.UUID | None, db: AsyncSession
) -> ThemeResponse:
    """Thème de l'établissement de l'appelant.

    ⚠️ Un compte SANS établissement (le superadmin) reçoit `None`, pas une
    erreur : son tableau de bord appelle cette route comme les autres, et la
    faire échouer lui ferait afficher un message d'erreur pour une question
    purement décorative. Il n'y a rien à cacher ici.
    """
    if establishment_id is None:
        return ThemeResponse(theme=None)

    etab = await db.get(Establishment, establishment_id)
    if etab is None or etab.active_theme is None:
        return ThemeResponse(theme=None)
    return ThemeResponse(theme=_coerce(etab.active_theme))


async def set_theme(
    establishment_id: uuid.UUID,
    theme: SeasonalTheme | None,
    db: AsyncSession,
) -> ThemeResponse:
    etab = await _establishment_or_404(establishment_id, db)
    etab.active_theme = theme.value if theme is not None else None
    await db.flush()
    return ThemeResponse(theme=theme)


async def get_public_theme(establishment_code: str, db: AsyncSession) -> ThemeResponse:
    """Thème servi au site vitrine — sans aucune authentification.

    ⚠️ Scopé par le CODE de l'établissement, jamais par son UUID : c'est la
    règle déjà posée par le blog public, pour ne pas exposer d'identifiant
    interne dans une URL publique.

    ⚠️ Un établissement inconnu ou DÉSACTIVÉ renvoie `None`, pas une 404 : la
    seule conséquence serait un bandeau de Noël absent, et une page vitrine ne
    doit pas se casser — ni révéler quels codes existent — pour une décoration.
    """
    code = (establishment_code or "").strip().upper()
    if not code:
        return ThemeResponse(theme=None)

    theme = await db.scalar(
        select(Establishment.active_theme).where(
            func.upper(Establishment.code) == code,
            Establishment.is_active.is_(True),
        )
    )
    return ThemeResponse(theme=_coerce(theme))


def _coerce(valeur: str | None) -> SeasonalTheme | None:
    """Une valeur inconnue en base vaut « aucun thème ».

    La colonne est du TEXTE (cf. `SeasonalTheme`), donc elle peut porter le
    code d'un thème retiré du catalogue depuis. Lever ici ferait tomber le
    tableau de bord entier sur une donnée décorative ; on retombe sur
    l'apparence habituelle, qui est toujours correcte.
    """
    if valeur is None:
        return None
    try:
        return SeasonalTheme(valeur)
    except ValueError:
        return None
