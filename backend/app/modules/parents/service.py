import logging
from app.core.i18n import coerce_locale, t
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.email import (
    EmailDeliveryError,
    send_credentials_reset_email,
    send_welcome_email,
)
from app.modules.auth.models import User, UserRole
from app.modules.auth import service as auth_service
from app.modules.auth.security import hash_password
from app.modules.children.models import Child, Guardian
# ⚠️ Import de module, pas de symboles : `children/service.py` n'importe rien
# de `parents`, donc aucun cycle — vérifié avant d'écrire ces deux routes.
from app.modules.children import service as children_service
from app.modules.children.schemas import ChildResponse
from app.modules.parents.schemas import (
    GuardianInviteRequest,
    GuardianInviteResponse,
    ParentCreateRequest,
    ParentListItem,
    ParentListResponse,
    ParentResponse,
    ParentUpdateRequest,
)

logger = logging.getLogger(__name__)


# ── Création ────────────────────────────────────────────────────
async def create_parent(
    payload: ParentCreateRequest,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> ParentResponse:
    await _ensure_email_available(payload.email, db)
    children = await _resolve_children(payload.child_ids, establishment_id, db)

    parent = await _create_parent_account(
        email=payload.email,
        password=payload.password,
        first_name=payload.first_name,
        last_name=payload.last_name,
        nickname=payload.nickname,
        phone=payload.phone,
        children=children,
        establishment_id=establishment_id,
        db=db,
    )
    await db.refresh(parent)
    return ParentResponse.model_validate(parent)


# ── Invitation d'un tuteur déjà saisi sur une fiche enfant ──────
async def invite_guardian(
    payload: GuardianInviteRequest,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> GuardianInviteResponse:
    """Donne un compte de connexion au TUTEUR d'une fiche enfant.

    Demandé par l'établissement : à l'inscription d'un enfant, on saisit déjà
    ses parents en fiches de contact — il fallait ensuite rouvrir l'écran des
    parents et tout retaper pour leur ouvrir un compte, en risquant de ne pas
    écrire la même chose deux fois. Le tuteur est donc la SOURCE : on ne
    redemande que ce qu'il ne porte pas (surnom, mot de passe).

    ⚠️ **Le rattachement est mémorisé** (`guardians.user_id`), et c'est lui qui
    rend le geste sûr : sans cette trace, rien à l'écran ne distingue un tuteur
    déjà invité d'un tuteur qui ne l'a jamais été, et on lui refabriquerait un
    second compte à la visite suivante.

    ⚠️ **Le second enfant d'une famille n'est pas un conflit.** C'est le cas le
    plus courant d'une crèche : les mêmes parents reviennent, donc l'email est
    déjà celui d'un compte. Refuser en « email déjà utilisé » serait exact et
    inutilisable — l'admin n'aurait plus qu'à aller rattacher l'enfant à la
    main sur un autre écran, sans que rien ne le lui dise. Le compte existant
    est donc RATTACHÉ au nouvel enfant, sans email ni changement de mot de
    passe : il fonctionne déjà, et lui en renvoyer un périmerait celui que le
    parent utilise.
    """
    guardian, child = await _guardian_or_404(payload.guardian_id, establishment_id, db)

    if guardian.user_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.parents.guardian_already_invited"),
        )
    if not guardian.email:
        # Un compte s'identifie par son email : sans lui il n'y a rien à
        # inviter. L'écran le dit AVANT de proposer le geste, mais la garde
        # reste ici — c'est l'API qui décide, pas le formulaire.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=t("errors.parents.guardian_no_email"),
        )

    # ⚠️ Comparaison insensible à la CASSE. Un tuteur saisi « Papa@ex.fr » et
    # un compte créé « papa@ex.fr » sont la même boîte : en comparant
    # strictement, la branche « rattacher » serait manquée et la création
    # buterait ensuite sur l'unicité de l'email — un 409 pour un cas qui
    # devait justement en être dispensé.
    existing = await db.scalar(
        select(User).where(func.lower(User.email) == guardian.email.lower())
    )

    if existing is not None:
        if (
            existing.role != UserRole.PARENT
            or existing.establishment_id != establishment_id
            or not existing.is_active
        ):
            # Compte du personnel, d'un autre établissement, ou désactivé : on
            # ne le détourne pas, et on ne le réactive pas en passant — une
            # désactivation est une décision, elle ne se défait pas par un
            # geste sans rapport.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=t("errors.common.email_exists"),
            )
        if child not in existing.assigned_children:
            existing.assigned_children.append(child)
        guardian.user_id = existing.id
        await db.flush()
        await db.refresh(existing)
        return GuardianInviteResponse(
            created=False, parent=ParentResponse.model_validate(existing)
        )

    parent = await _create_parent_account(
        email=guardian.email,
        password=payload.password,
        # ⚠️ `first_names` d'un tuteur est au PLURIEL (« Marie Claire ») et
        # `first_name` d'un compte au singulier : c'est bien la même donnée,
        # la fiche enfant en autorise seulement plusieurs.
        first_name=guardian.first_names,
        last_name=guardian.last_name,
        nickname=payload.nickname,
        phone=guardian.phone,
        children=[child],
        establishment_id=establishment_id,
        db=db,
    )
    guardian.user_id = parent.id
    await db.flush()
    await db.refresh(parent)
    return GuardianInviteResponse(
        created=True, parent=ParentResponse.model_validate(parent)
    )


# ── Lecture ─────────────────────────────────────────────────────
async def get_my_child(
    parent: User,
    child_id: uuid.UUID,
    db: AsyncSession,
) -> ChildResponse:
    """La fiche COMPLÈTE d'un de ses enfants, en lecture seule.

    ⚠️ C'est `ChildResponse`, la même que celle servie à l'établissement, et
    pas une vue réduite : décision explicite de l'utilisateur, le parent voit
    tout — médical, notes comportementales, préférences, tuteurs, personnes
    autorisées, documents. Un second schéma « vue parent » serait un miroir
    libre de diverger, et la divergence serait invisible : elle ne se
    verrait qu'à la colonne qu'on aurait oublié d'y reporter.

    ⚠️ Un enfant qui n'est pas le sien renvoie **404, jamais 403** — lui
    répondre « interdit » confirmerait l'existence de la fiche. Même
    discipline que l'isolation inter-établissement.
    """
    if child_id not in {c.id for c in parent.assigned_children}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.common.child_not_found"),
        )
    # L'établissement est reborné malgré le lien de filiation : les deux
    # gardes sont redondantes, et c'est assumé — un rattachement incohérent
    # ne doit pas ouvrir la fiche d'un autre établissement.
    return await children_service.get_child(child_id, parent.establishment_id, db)


async def get_my_child_document(
    parent: User,
    child_id: uuid.UUID,
    document_id: uuid.UUID,
    db: AsyncSession,
):
    """Une pièce du dossier d'inscription de SON enfant.

    ⚠️ Cette route existe parce que la fiche EXPOSE `documents` : sans elle,
    l'écran listerait des pièces jointes qu'un clic ne peut pas ouvrir —
    le défaut « bouton visible qui échoue » que le projet s'interdit
    ailleurs (carte des médias d'un rapport, réglages de bibliothèque).
    """
    if child_id not in {c.id for c in parent.assigned_children}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.common.child_not_found"),
        )
    return await children_service.get_child_document(
        child_id, document_id, parent.establishment_id, db
    )


async def list_parents(
    establishment_id: uuid.UUID,
    db: AsyncSession,
    *,
    search: str | None = None,
    include_inactive: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> ParentListResponse:
    filters = [
        User.role == UserRole.PARENT,
        User.establishment_id == establishment_id,
    ]
    if not include_inactive:
        filters.append(User.is_active.is_(True))
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                User.last_name.ilike(pattern),
                User.first_name.ilike(pattern),
                User.nickname.ilike(pattern),
                User.email.ilike(pattern),
            )
        )

    total = await db.scalar(
        select(func.count()).select_from(User).where(*filters)
    )
    result = await db.execute(
        select(User)
        .where(*filters)
        .order_by(User.last_name, User.first_name)
        .offset(skip)
        .limit(limit)
    )
    parents = result.scalars().all()
    return ParentListResponse(
        total=total or 0,
        items=[
            ParentListItem(
                id=p.id,
                email=p.email,
                first_name=p.first_name,
                last_name=p.last_name,
                nickname=p.nickname,
                phone=p.phone,
                is_active=p.is_active,
                children_count=len(p.assigned_children),
            )
            for p in parents
        ],
    )


async def get_parent(
    parent_id: uuid.UUID,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> ParentResponse:
    return ParentResponse.model_validate(
        await _get_or_404(parent_id, establishment_id, db)
    )


# ── Modification ────────────────────────────────────────────────
async def update_parent(
    parent_id: uuid.UUID,
    payload: ParentUpdateRequest,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> ParentResponse:
    parent = await _get_or_404(parent_id, establishment_id, db)
    changes = payload.model_dump(exclude_unset=True)

    if "email" in changes and changes["email"] != parent.email:
        await _ensure_email_available(changes["email"], db)

    if "child_ids" in changes:
        parent.assigned_children = await _resolve_children(
            payload.child_ids or [], establishment_id, db
        )
        changes.pop("child_ids")

    for field, value in changes.items():
        setattr(parent, field, value)

    await db.flush()
    await db.refresh(parent)
    return ParentResponse.model_validate(parent)


async def reset_parent_password(
    parent_id: uuid.UUID,
    new_password: str,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Reset administré : le nouveau mot de passe est fourni par l'admin/staff et
    communiqué au parent par email. Le parent s'en sert tel quel — la
    plateforme n'impose aucune redéfinition à la connexion suivante.
    """
    parent = await _get_or_404(parent_id, establishment_id, db)
    parent.hashed_password = hash_password(new_password)
    await db.flush()

    try:
        await send_credentials_reset_email(
            email=parent.email,
            first_name=parent.first_name,
            locale=coerce_locale(parent.locale),
            new_password=new_password,
        )
    except EmailDeliveryError as exc:
        # Rollback (via get_db) : sans email délivré, le parent ignorerait son
        # nouveau mot de passe. On n'applique pas un reset silencieux.
        logger.exception("Échec d'envoi du mail de reset à %s", parent.email)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=t("errors.common.email_unavailable_password"),
        ) from exc


async def resend_parent_invitation(
    parent_id: uuid.UUID,
    establishment_id: uuid.UUID,
    db: AsyncSession,
    *,
    password: str | None = None,
) -> None:
    """Renvoie l'email de bienvenue avec un mot de passe neuf.

    Pour un parent qui ne retrouve pas l'email reçu à la création. Le mot de
    passe d'ORIGINE est irrécupérable (bcrypt) : cf. `auth_service.resend_invitation`,
    qui porte le geste et la politique d'échec pour les deux modules.

    ⚠️ Un compte qui s'est DÉJÀ connecté a probablement choisi son propre mot de
    passe : une relance le lui retire. Le refuser ici serait pourtant faux —
    perdre son mot de passe après s'être connecté une fois est le cas le plus
    banal qui soit. C'est donc l'écran qui AVERTIT, en lisant `last_login_at`,
    déjà exposé par la réponse.
    """
    user = await _get_or_404(parent_id, establishment_id, db)
    await auth_service.resend_invitation(user, db, password=password)


# ── Helpers privés ──────────────────────────────────────────────
async def _create_parent_account(
    *,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    nickname: str,
    phone: str,
    children: list[Child],
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> User:
    """Crée le compte parent et lui envoie ses identifiants.

    Point UNIQUE des deux chemins de création (`POST /parents` et l'invitation
    d'un tuteur) : la politique d'échec de l'email en est la partie délicate,
    et deux copies, c'est deux occasions de ne la corriger qu'à moitié.

    ⚠️ **Un échec SMTP annule le compte** (503 + rollback via `get_db`), comme
    partout où un mot de passe temporaire n'existe que dans son email : mieux
    vaut aucun compte qu'un compte dont personne ne connaît les accès. C'est
    l'opposé du best-effort des notifications, et c'est volontaire.
    """
    parent = User(
        email=email,
        hashed_password=hash_password(password),
        role=UserRole.PARENT,
        first_name=first_name,
        last_name=last_name,
        nickname=nickname,
        phone=phone,
        establishment_id=establishment_id,
    )
    parent.assigned_children = children
    db.add(parent)
    await db.flush()

    estab_name = parent.establishment.name if parent.establishment else ""
    try:
        await send_welcome_email(
            email=parent.email,
            first_name=parent.first_name,
            nickname=parent.nickname,
            role=UserRole.PARENT,
            locale=coerce_locale(parent.locale),
            temp_password=password,
            establishment_name=estab_name,
        )
    except EmailDeliveryError as exc:
        logger.exception("Échec d'envoi du mail de bienvenue à %s", parent.email)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=t("errors.common.email_unavailable_account"),
        ) from exc

    return parent


async def _guardian_or_404(
    guardian_id: uuid.UUID,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[Guardian, Child]:
    """Le tuteur ET son enfant, bornés à l'établissement.

    ⚠️ L'enfant est ramené par la même requête, pas lu via `guardian.child` :
    cette relation est en chargement paresseux (défaut `select`), donc y
    toucher hors d'un chargement explicite part en 500 (`MissingGreenlet`) —
    le piège documenté au § Performance de claude.md.

    404 et jamais 403 pour un tuteur d'un autre établissement, comme partout :
    on ne révèle pas son existence.
    """
    result = await db.execute(
        select(Guardian, Child)
        .join(Child, Child.id == Guardian.child_id)
        .where(
            Guardian.id == guardian_id,
            Child.establishment_id == establishment_id,
        )
    )
    row = result.one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.parents.guardian_not_found"),
        )
    return row[0], row[1]


async def _resolve_children(
    child_ids: list[uuid.UUID],
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> list[Child]:
    """Charge les enfants en vérifiant qu'ils appartiennent à l'établissement."""
    if not child_ids:
        return []
    unique_ids = set(child_ids)
    result = await db.execute(
        select(Child).where(
            Child.id.in_(unique_ids),
            Child.establishment_id == establishment_id,
        )
    )
    children = list(result.scalars().all())

    if len(children) != len(unique_ids):
        found = {c.id for c in children}
        missing = unique_ids - found
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.parents.children_not_found",
                     ids=", ".join(str(m) for m in missing)),
        )
    return children


async def _get_or_404(
    parent_id: uuid.UUID,
    establishment_id: uuid.UUID,
    db: AsyncSession,
) -> User:
    result = await db.execute(
        select(User).where(
            User.id == parent_id,
            User.role == UserRole.PARENT,
            # Isolation : un parent d'un autre établissement est un 404
            User.establishment_id == establishment_id,
        )
    )
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.common.parent_not_found"),
        )
    return parent


async def _ensure_email_available(email: str, db: AsyncSession) -> None:
    existing = await db.scalar(select(User.id).where(User.email == email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.common.email_exists"),
        )
