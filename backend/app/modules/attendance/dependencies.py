from fastapi import Depends, HTTPException, status
from app.core.i18n import t

from app.modules.auth.dependencies import require_roles
from app.modules.auth.models import User, UserRole


async def get_staff(
    current_user: User = Depends(require_roles(UserRole.STAFF)),
) -> User:
    if current_user.establishment_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=t("errors.common.no_establishment"),
        )
    return current_user


async def get_parent(
    current_user: User = Depends(require_roles(UserRole.PARENT)),
) -> User:
    """Portail parent du module — hors RBAC, comme `/reports/mine/*`.

    Un parent ne porte aucune permission `attendance:*` et n'en recevra
    jamais : son périmètre n'est pas un droit délégué mais un lien de
    filiation, qui se lit dans `parent_children`. C'est la même décision que
    pour les rapports et la galerie, et c'est pourquoi la garde vit ici
    plutôt que dans `require_permission`.
    """
    if current_user.establishment_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=t("errors.common.no_establishment"),
        )
    return current_user
