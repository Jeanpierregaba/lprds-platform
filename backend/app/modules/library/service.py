"""
Logique métier du module Bibliothèque.

Décisions de conception (confirmées avec l'utilisateur avant implémentation) :
  - Les rappels sont best-effort (email) + injectés dans la conversation
    admin↔parent du parent concerné — par le chemin ADMIN (la messagerie est
    hors-RBAC, admin/parent uniquement). L'échec de l'un ne fait pas échouer
    l'autre ni la transaction.
  - Chaque prêt éligible est rappelé au plus une fois par jour
    (`last_reminded_on`), afin qu'un rappel manuel répété ou la tâche Celery
    quotidienne ne spamment pas les parents.
"""

import logging
import uuid
from datetime import date, timedelta
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.core import media, storage
from app.core.config import settings
from app.core.database import AsyncSession
from app.core.i18n import Locale, coerce_locale, current_locale, t
from app.core.people import display_name
from app.core.translation import (
    TranslationUnavailable,
    remember_correction,
    translate_texts,
)
from app.modules.auth.models import User, UserRole
from app.modules.children.models import Child
from app.modules.library import email as library_email
from app.modules.library.models import Book, BookLending, LibrarySettings
from app.modules.library.schemas import (
    BookCreateRequest,
    BookListResponse,
    BookResponse,
    BookUpdateRequest,
    LendingCreateRequest,
    LendingListResponse,
    LendingRequestCreate,
    LendingResponse,
    LendingStatus,
    LibrarySettingsResponse,
    LibrarySettingsUpdateRequest,
    ReminderResultResponse,
    SectionBrief,
)
from app.modules.organization.models import Group, Section
from app.modules.rbac.dependencies import user_permission_codes
from app.modules.rbac.models import PermissionCode

#: Les couvertures vivent dans leur propre dossier, comme `blog/covers` et
#: `children/photos` : un dossier par nature de média, jamais un fourre-tout.
_COVER_SUBFOLDER = "library/covers"

logger = logging.getLogger(__name__)


# ── Helpers ─────────────────────────────────────────────────────
def _child_full_name(child: Child) -> str:
    return f"{child.first_names} {child.last_name}".strip()


async def _first_active_admin(
    db: AsyncSession, establishment_id: uuid.UUID
) -> User | None:
    return await db.scalar(
        select(User).where(
            User.establishment_id == establishment_id,
            User.role == str(UserRole.ADMIN),
            User.is_active.is_(True),
        )
    )


def _holds_a_copy() -> tuple:
    """Lignes qui IMMOBILISENT un exemplaire.

    ⚠️ Une DEMANDE en attente en immobilise un, au même titre qu'un prêt en
    cours : sans cela, deux familles réserveraient le dernier exemplaire le
    même soir et l'une des deux s'entendrait dire non au comptoir, après
    avoir lu « demande enregistrée » sur son écran.

    ⚠️ Et `returned_at IS NULL` ne suffit PLUS : une demande annulée n'est
    pas « rendue » — elle n'a jamais été remise — donc sans le second filtre
    elle retiendrait son exemplaire pour toujours. Le défaut serait
    silencieux : un catalogue qui s'épuise tout seul, sans qu'aucun livre
    n'ait quitté l'étagère.

    Un seul endroit pour cette règle, employé par les DEUX compteurs : ils
    répondent à la même question, l'un pour une liste, l'autre pour un livre.
    """
    return (
        BookLending.returned_at.is_(None),
        BookLending.cancelled_at.is_(None),
    )


async def _open_lending_counts(
    db: AsyncSession, book_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """Nombre de prêts en cours par livre (évite un N+1 sur les listes)."""
    if not book_ids:
        return {}
    result = await db.execute(
        select(BookLending.book_id, func.count())
        .where(
            BookLending.book_id.in_(book_ids),
            *_holds_a_copy(),
        )
        .group_by(BookLending.book_id)
    )
    return {row[0]: row[1] for row in result.all()}


async def _open_lending_count(db: AsyncSession, book_id: uuid.UUID) -> int:
    count = await db.scalar(
        select(func.count())
        .select_from(BookLending)
        .where(BookLending.book_id == book_id, *_holds_a_copy())
    )
    return count or 0


async def translate_description(text: str, db: AsyncSession) -> str | None:
    """Version anglaise d'une description de livre — best-effort.

    Un échec rend `None` : la lecture retombe sur le français, et surtout
    ENREGISTRER un livre ne dépend pas d'un service de traduction. Même
    politique que le blog et les menus.

    Publique (et non préfixée d'un souligné) parce qu'elle a un second
    appelant : la tâche de reprise `library/tasks.py`, qui rattrape aussi bien
    un échec passager que les fiches antérieures à la colonne `description_en`.
    """
    try:
        [translated] = await translate_texts([text], db)
    except TranslationUnavailable as exc:
        logger.info("Description de livre non traduite : %s", exc)
        return None
    return translated[:1000] if translated and translated.strip() else None


async def _apply_description(
    book: Book, description: str | None, description_en: str | None, db: AsyncSession
) -> None:
    """Pose la description française et sa version anglaise.

    Une correction explicite (`description_en`) part en mémoire de traduction ;
    sinon on ne retraduit que si le FRANÇAIS a changé, ou s'il n'y a encore
    aucune version anglaise. C'est la règle des créneaux de menu : une
    correction vaut tant que sa source ne bouge pas.
    """
    changed = book.description != description
    book.description = description
    if description is None:
        book.description_en = None
        return
    # Vidé explicitement = « retire la correction et repasse à la machine »,
    # même contrat que l'écran de relecture des menus. Sans cette normalisation,
    # un formulaire qui poste toujours son champ graverait une chaîne vide dans
    # la mémoire de traduction.
    if description_en is not None and not description_en.strip():
        description_en = None
        book.description_en = None
        changed = True
    if description_en is not None:
        book.description_en = description_en
        await remember_correction(db, description, description_en)
    elif changed or book.description_en is None:
        book.description_en = await translate_description(description, db)


def _book_response(
    book: Book,
    open_counts: dict[uuid.UUID, int],
    *,
    localized: bool = False,
) -> BookResponse:
    """`localized=True` sert les PORTAILS (parent, éducateur) : la description
    part dans la langue du lecteur, avec repli français quand elle manque.

    La vue de GESTION garde le français — c'est ce que l'admin a écrit et ce
    que son formulaire réaffiche ; lui renvoyer l'anglais lui ferait écraser la
    source au premier enregistrement (même piège que les diffusions).
    """
    description = book.description
    if localized and current_locale() != Locale.FR:
        description = book.description_en or book.description

    return BookResponse(
        id=book.id,
        establishment_id=book.establishment_id,
        title=book.title,
        author=book.author,
        description=description,
        description_en=None if localized else book.description_en,
        total_quantity=book.total_quantity,
        available_quantity=max(book.total_quantity - open_counts.get(book.id, 0), 0),
        is_active=book.is_active,
        has_cover=book.has_cover,
        sections=[SectionBrief(id=s.id, name=s.name) for s in book.sections],
        created_at=book.created_at,
        updated_at=book.updated_at,
    )


async def _get_book_or_404(
    book_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> Book:
    book = await db.scalar(
        select(Book)
        .where(Book.id == book_id, Book.establishment_id == establishment_id)
        .options(selectinload(Book.sections))
    )
    if not book:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=t("errors.library.book_not_found")
        )
    return book


def _lending_status(lending: BookLending) -> tuple[LendingStatus, int | None]:
    """Le statut est DÉRIVÉ, jamais stocké — comme celui d'une présence.

    L'ordre des tests compte : `cancelled` et `returned` sont des états
    terminaux et priment sur tout calcul d'échéance ; une demande en attente
    n'a PAS d'échéance qui court, puisque son `due_date` est provisoire (cf.
    le modèle). La traiter comme un prêt la ferait apparaître « en retard »
    pour un livre que personne n'a remis.
    """
    if lending.cancelled_at is not None:
        return LendingStatus.cancelled, None
    if lending.returned_at is not None:
        return LendingStatus.returned, None
    if lending.is_pending_request:
        return LendingStatus.requested, None
    overdue_days = (date.today() - lending.due_date).days
    if overdue_days > 0:
        return LendingStatus.overdue, overdue_days
    return LendingStatus.active, None


async def _lending_response(lending: BookLending, db: AsyncSession) -> LendingResponse:
    status_enum, overdue_days = _lending_status(lending)
    child = lending.child
    return LendingResponse(
        id=lending.id,
        establishment_id=lending.establishment_id,
        book_id=lending.book_id,
        book_title=lending.book.title,
        author=lending.book.author,
        book_has_cover=lending.book.has_cover,
        child_id=child.id,
        child_name=_child_full_name(child),
        child_matricule=child.matricule,
        lent_by_id=lending.lent_by_id,
        lent_by_name=display_name(lending.lent_by) if lending.lent_by else None,
        borrowed_at=lending.borrowed_at,
        due_date=lending.due_date,
        returned_at=lending.returned_at,
        status=status_enum,
        overdue_days=overdue_days,
        requested_at=lending.requested_at,
        requested_by_name=(
            display_name(lending.requested_by) if lending.requested_by else None
        ),
        confirmed_at=lending.confirmed_at,
        cancelled_at=lending.cancelled_at,
    )


# ── Paramètres ──────────────────────────────────────────────────
async def get_or_create_library_settings(
    establishment_id: uuid.UUID, db: AsyncSession
) -> LibrarySettings:
    settings = await db.scalar(
        select(LibrarySettings).where(LibrarySettings.establishment_id == establishment_id)
    )
    if settings:
        return settings
    settings = LibrarySettings(establishment_id=establishment_id)
    db.add(settings)
    await db.flush()
    return settings


async def get_library_settings(
    establishment_id: uuid.UUID, db: AsyncSession
) -> LibrarySettingsResponse:
    settings = await get_or_create_library_settings(establishment_id, db)
    await db.refresh(settings)
    return LibrarySettingsResponse(
        reminders_enabled=settings.reminders_enabled,
        reminder_days_before=settings.reminder_days_before,
        default_loan_days=settings.default_loan_days,
    )


async def update_library_settings(
    establishment_id: uuid.UUID,
    payload: LibrarySettingsUpdateRequest,
    db: AsyncSession,
) -> LibrarySettingsResponse:
    settings = await get_or_create_library_settings(establishment_id, db)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(settings, field, value)
    await db.flush()
    await db.refresh(settings)
    return LibrarySettingsResponse(
        reminders_enabled=settings.reminders_enabled,
        reminder_days_before=settings.reminder_days_before,
        default_loan_days=settings.default_loan_days,
    )


# ── Catalogue ───────────────────────────────────────────────────
async def _resolve_sections(
    establishment_id: uuid.UUID, section_ids: list[uuid.UUID], db: AsyncSession
) -> list[Section]:
    if not section_ids:
        return []
    deduped = list(dict.fromkeys(section_ids))
    result = await db.execute(
        select(Section).where(
            Section.id.in_(deduped),
            Section.establishment_id == establishment_id,
        )
    )
    sections = list(result.scalars().all())
    if len(sections) != len(deduped):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.library.unknown_sections"),
        )
    return sections


async def create_book(
    establishment_id: uuid.UUID,
    payload: BookCreateRequest,
    db: AsyncSession,
) -> BookResponse:
    sections = await _resolve_sections(establishment_id, payload.section_ids, db)
    book = Book(
        establishment_id=establishment_id,
        title=payload.title.strip(),
        author=payload.author.strip(),
        total_quantity=payload.total_quantity,
        sections=sections,
    )
    await _apply_description(
        book,
        payload.description.strip() if payload.description else None,
        payload.description_en,
        db,
    )
    db.add(book)
    await db.flush()
    await db.refresh(book)
    return _book_response(book, {})


async def list_books(
    establishment_id: uuid.UUID,
    db: AsyncSession,
    *,
    section_id: uuid.UUID | None = None,
    include_inactive: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> BookListResponse:
    filters = [Book.establishment_id == establishment_id]
    if not include_inactive:
        filters.append(Book.is_active.is_(True))
    if section_id is not None:
        filters.append(Book.sections.any(Section.id == section_id))

    total = await db.scalar(select(func.count()).select_from(Book).where(*filters))
    result = await db.execute(
        select(Book)
        .where(*filters)
        .options(selectinload(Book.sections))
        .order_by(Book.title.asc())
        .offset(skip)
        .limit(limit)
    )
    books = list(result.scalars().all())
    open_counts = await _open_lending_counts(db, [b.id for b in books])
    items = [_book_response(b, open_counts) for b in books]
    return BookListResponse(total=total or 0, items=items)


async def get_book(
    book_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> BookResponse:
    book = await _get_book_or_404(book_id, establishment_id, db)
    open_count = await _open_lending_count(db, book.id)
    return _book_response(book, {book.id: open_count})


async def update_book(
    book_id: uuid.UUID,
    establishment_id: uuid.UUID,
    payload: BookUpdateRequest,
    db: AsyncSession,
) -> BookResponse:
    book = await _get_book_or_404(book_id, establishment_id, db)
    changes = payload.model_dump(exclude_unset=True)

    if changes.get("title") is not None:
        book.title = changes["title"].strip()
    if changes.get("author") is not None:
        book.author = changes["author"].strip()
    # "" efface la description ; None = inchangé
    if "description" in changes or "description_en" in changes:
        description = (
            (changes["description"].strip() or None)
            if changes.get("description")
            else (None if "description" in changes else book.description)
        )
        await _apply_description(book, description, changes.get("description_en"), db)
    if changes.get("total_quantity") is not None:
        book.total_quantity = changes["total_quantity"]
    if "section_ids" in changes and changes["section_ids"] is not None:
        book.sections = await _resolve_sections(
            establishment_id, changes["section_ids"], db
        )
        await db.flush()
        await db.refresh(book, attribute_names=["sections"])
    if changes.get("is_active") is not None:
        book.is_active = changes["is_active"]

    await db.flush()
    await db.refresh(book)
    open_count = await _open_lending_count(db, book.id)
    return _book_response(book, {book.id: open_count})


async def deactivate_book(
    book_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> BookResponse:
    """Soft delete — jamais de suppression physique (RGPD). Interdit si des
    prêts sont encore en cours : le catalogue et les retours resteraient
    déroutants."""
    book = await _get_book_or_404(book_id, establishment_id, db)
    if not book.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.already_deactivated"),
        )
    open_count = await _open_lending_count(db, book.id)
    if open_count > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.active_lendings"),
        )
    book.is_active = False
    await db.flush()
    await db.refresh(book)
    return _book_response(book, {book.id: 0})


# ── Couverture du livre ─────────────────────────────────────────
#
# ⚠️ La LECTURE ne passe PAS par `require_permission`, et c'est le même
# raisonnement que la photo de profil d'un enfant : l'audience est
# HÉTÉROGÈNE. Trois écrans affichent le catalogue — la gestion
# (`library:read`), le portail du parent (`/mine/books`) et celui de
# l'éducatrice (`/educator/books`), ces deux derniers étant hors RBAC et
# scopés par construction. Garder la couverture derrière `library:read`
# aurait donné, dans les deux portails, une grille de cases vides sans un
# mot d'explication.
#
# Un seul endpoint plutôt que trois (un par chemin de lecture) : l'écran n'a
# alors qu'UNE adresse à appeler, donc un seul composant d'affichage. La
# règle de portée vit ici, au même endroit pour tout le monde.
async def _parent_section_ids(parent: User, db: AsyncSession) -> list[uuid.UUID]:
    child_ids = [c.id for c in parent.assigned_children]
    if not child_ids:
        return []
    result = await db.execute(
        select(Child.section_id).where(
            Child.id.in_(child_ids), Child.section_id.is_not(None)
        )
    )
    return list(result.scalars().all())


async def _parent_has_borrowed(
    parent: User, book_id: uuid.UUID, db: AsyncSession
) -> bool:
    """Un de ses enfants a-t-il emprunté ce livre — rendu ou non ?"""
    child_ids = [c.id for c in parent.assigned_children]
    if not child_ids:
        return False
    return bool(await db.scalar(
        select(BookLending.id).where(
            BookLending.book_id == book_id,
            BookLending.child_id.in_(child_ids),
        ).limit(1)
    ))


async def _book_for_cover_read(
    book_id: uuid.UUID, user: User, db: AsyncSession
) -> Book:
    """Le livre, si cet utilisateur a le droit de VOIR sa couverture.

    404 partout plutôt que 403, comme dans tout le projet : on ne révèle pas
    l'existence d'un livre hors de portée. Le superadmin est exclu
    (`establishment_id is None`), comme ailleurs.
    """
    not_found = HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=t("errors.library.book_not_found"),
    )
    if user.establishment_id is None:
        raise not_found

    book = await db.scalar(
        select(Book)
        .where(Book.id == book_id, Book.establishment_id == user.establishment_id)
        .options(selectinload(Book.sections))
    )
    if book is None:
        raise not_found

    # Gestion : l'admin d'office, et le staff porteur d'une permission du
    # module — y compris `library:write`/`library:lend`, qui voient déjà la
    # fiche entière et dont l'écran affiche la même grille.
    if user.role == UserRole.ADMIN:
        return book
    if user.role == UserRole.STAFF:
        codes = user_permission_codes(user)
        if codes & {
            str(PermissionCode.LIBRARY_READ),
            str(PermissionCode.LIBRARY_WRITE),
            str(PermissionCode.LIBRARY_LEND),
        }:
            return book
        # Éducatrice sans permission : les livres empruntables dans la section
        # de ses groupes, exactement le périmètre de `/educator/books`.
        visible = await _educator_section_ids(user.id, db)
    elif user.role == UserRole.PARENT:
        # ⚠️ Un livre EMPRUNTÉ reste visible même s'il a quitté le périmètre —
        # désactivé du catalogue, ou l'enfant a changé de section depuis. Il est
        # dans le cartable, et sa ligne figure dans « Mes emprunts » tant que
        # l'historique existe. Sans cette branche, cette liste annoncerait une
        # couverture (`book_has_cover`) que le serveur refuserait : un trou
        # ouvert par l'ÉCRAN, pas par le modèle.
        if await _parent_has_borrowed(user, book.id, db):
            return book
        visible = await _parent_section_ids(user, db)
    else:
        raise not_found

    if not book.is_active or not visible:
        raise not_found
    if not {s.id for s in book.sections} & set(visible):
        raise not_found
    return book


async def set_book_cover(
    book_id: uuid.UUID,
    establishment_id: uuid.UUID,
    file: UploadFile,
    db: AsyncSession,
) -> BookResponse:
    """Dépose ou remplace la couverture (l'ancienne quitte le stockage)."""
    book = await _get_book_or_404(book_id, establishment_id, db)

    # Même porte que tous les téléversements du projet : le type est lu dans
    # les OCTETS, un HEIC d'iPhone est converti, une photo trop lourde est
    # recompressée au lieu d'être refusée. `images_only` : rien d'autre qu'une
    # image ne saurait illustrer une couverture.
    accepted = await media.accept_upload(
        file,
        await file.read(),
        max_image_mb=settings.library_max_cover_mb,
        max_video_mb=settings.library_max_cover_mb,
        allow_video=False,
        allow_pdf=False,
        images_only=True,
    )

    ancienne = book.cover_storage_key
    book.cover_storage_key = await storage.save_file(
        _COVER_SUBFOLDER, accepted.filename, accepted.content
    )
    book.cover_filename = accepted.filename
    book.cover_content_type = accepted.content_type
    book.cover_size_bytes = len(accepted.content)
    await db.flush()
    # Après le flush : si l'écriture échoue, l'ancienne couverture est encore là.
    if ancienne:
        await storage.delete_file(ancienne)
    await db.refresh(book)
    open_count = await _open_lending_count(db, book.id)
    return _book_response(book, {book.id: open_count})


async def get_book_cover(
    book_id: uuid.UUID, user: User, db: AsyncSession
) -> tuple[Book, Path]:
    book = await _book_for_cover_read(book_id, user, db)
    if not book.cover_storage_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.library.cover_not_found"),
        )
    return book, storage.resolve_path(book.cover_storage_key)


async def delete_book_cover(
    book_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> None:
    book = await _get_book_or_404(book_id, establishment_id, db)
    if not book.cover_storage_key:
        return  # idempotent : retirer une couverture absente n'est pas une erreur
    await storage.delete_file(book.cover_storage_key)
    book.cover_storage_key = None
    book.cover_filename = None
    book.cover_content_type = None
    book.cover_size_bytes = None
    await db.flush()


# ── Prêts ───────────────────────────────────────────────────────
async def create_lending(
    establishment_id: uuid.UUID,
    payload: LendingCreateRequest,
    lent_by: User,
    db: AsyncSession,
) -> LendingResponse:
    book = await _get_book_or_404(payload.book_id, establishment_id, db)
    if not book.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.book_deactivated"),
        )

    child = await db.scalar(
        select(Child).where(
            Child.id == payload.child_id,
            Child.establishment_id == establishment_id,
        )
    )
    if not child:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=t("errors.common.child_not_found")
        )

    today = date.today()
    borrowed_at = payload.borrowed_at or today
    if borrowed_at > today:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=t("errors.library.borrow_date_future"),
        )

    settings = await get_or_create_library_settings(establishment_id, db)
    if payload.due_date is None:
        due_date = borrowed_at + timedelta(days=settings.default_loan_days)
    else:
        due_date = payload.due_date
    if due_date < borrowed_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=t("errors.library.due_before_borrow"),
        )

    open_count = await _open_lending_count(db, book.id)
    if open_count >= book.total_quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.no_copy_available"),
        )

    lending = BookLending(
        establishment_id=establishment_id,
        book_id=book.id,
        child_id=child.id,
        lent_by_id=lent_by.id,
        borrowed_at=borrowed_at,
        due_date=due_date,
    )
    db.add(lending)
    await db.flush()
    await db.refresh(lending)
    return await _lending_response(lending, db)


async def list_lendings(
    establishment_id: uuid.UUID,
    db: AsyncSession,
    *,
    book_id: uuid.UUID | None = None,
    child_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> LendingListResponse:
    filters = [BookLending.establishment_id == establishment_id]
    if book_id is not None:
        filters.append(BookLending.book_id == book_id)
    if child_id is not None:
        filters.append(BookLending.child_id == child_id)
    # ⚠️ `active` et `overdue` doivent écarter les DEMANDES non confirmées et
    # les lignes annulées, sans quoi : une demande en attente (dont l'échéance
    # est PROVISOIRE, donc dans le futur) s'afficherait comme un prêt en
    # cours, et une demande refusée dont la date provisoire est passée
    # s'afficherait « en retard » — un retard sur un livre que personne n'a
    # jamais eu. Les deux filtres existaient avant les demandes ; les laisser
    # tels quels les aurait cassés en silence.
    confirmed = (
        BookLending.confirmed_at.is_not(None),
        BookLending.requested_at.is_(None),
    )
    if status_filter == "active":
        filters.append(BookLending.returned_at.is_(None))
        filters.append(BookLending.cancelled_at.is_(None))
        filters.append(or_(*confirmed))
        filters.append(BookLending.due_date >= date.today())
    elif status_filter == "overdue":
        filters.append(BookLending.returned_at.is_(None))
        filters.append(BookLending.cancelled_at.is_(None))
        filters.append(or_(*confirmed))
        filters.append(BookLending.due_date < date.today())
    elif status_filter == "returned":
        filters.append(BookLending.returned_at.is_not(None))
    elif status_filter == "requested":
        filters.append(BookLending.requested_at.is_not(None))
        filters.append(BookLending.confirmed_at.is_(None))
        filters.append(BookLending.cancelled_at.is_(None))
        filters.append(BookLending.returned_at.is_(None))
    elif status_filter == "cancelled":
        filters.append(BookLending.cancelled_at.is_not(None))

    total = await db.scalar(select(func.count()).select_from(BookLending).where(*filters))
    result = await db.execute(
        select(BookLending)
        .where(*filters)
        .options(
            selectinload(BookLending.book),
            selectinload(BookLending.child),
            selectinload(BookLending.lent_by),
            selectinload(BookLending.requested_by),
        )
        .order_by(BookLending.borrowed_at.desc())
        .offset(skip)
        .limit(limit)
    )
    lendings = list(result.scalars().all())
    items = [await _lending_response(lending, db) for lending in lendings]
    return LendingListResponse(total=total or 0, items=items)


async def return_lending(
    lending_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> LendingResponse:
    lending = await db.scalar(
        select(BookLending)
        .where(
            BookLending.id == lending_id,
            BookLending.establishment_id == establishment_id,
        )
        .options(
            selectinload(BookLending.book),
            selectinload(BookLending.child),
            selectinload(BookLending.lent_by),
            selectinload(BookLending.requested_by),
        )
    )
    if not lending:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=t("errors.library.lending_not_found")
        )
    if lending.returned_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.already_returned"),
        )
    lending.returned_at = date.today()
    await db.flush()
    await db.refresh(lending)
    return await _lending_response(lending, db)


# ── Demandes d'emprunt (parent) ─────────────────────────────────
async def _lending_or_404(
    lending_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> BookLending:
    lending = await db.scalar(
        select(BookLending)
        .where(
            BookLending.id == lending_id,
            BookLending.establishment_id == establishment_id,
        )
        .options(
            selectinload(BookLending.book),
            selectinload(BookLending.child),
            selectinload(BookLending.lent_by),
            selectinload(BookLending.requested_by),
        )
    )
    if not lending:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.library.lending_not_found"),
        )
    return lending


async def _child_has_open_lending(db: AsyncSession, child_id: uuid.UUID) -> bool:
    """Un enfant a-t-il déjà un livre en cours OU demandé ?

    ⚠️ La limite « un livre à la fois » porte sur l'ENFANT, pas sur le compte
    parent : c'est l'enfant qui porte le prêt dans le modèle, et une famille
    de deux enfants doit pouvoir en avoir deux — un chacun.

    ⚠️ Une demande en attente compte, sinon la limite ne tiendrait pas une
    seconde : il suffirait d'en poser trois d'affilée avant que la première
    ne soit confirmée.
    """
    count = await db.scalar(
        select(func.count())
        .select_from(BookLending)
        .where(BookLending.child_id == child_id, *_holds_a_copy())
    )
    return bool(count)


async def request_lending(
    parent: User,
    payload: LendingRequestCreate,
    db: AsyncSession,
) -> LendingResponse:
    """Un parent réserve un livre pour SON enfant.

    Le prêt n'est pas encore réel : il le devient quand un membre du
    personnel remet le livre et confirme (`confirm_lending`). C'est
    l'établissement qui a le livre en main — décision explicite de
    l'utilisateur, l'alternative « emprunt direct » ayant été écartée.
    """
    establishment_id = parent.establishment_id
    if establishment_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=t("errors.common.forbidden")
        )

    # ⚠️ Le lien de filiation, pas un droit délégué — et 404 jamais 403 :
    # un 403 confirmerait que cet enfant existe. Même règle que le portail
    # de la fiche enfant.
    if payload.child_id not in {c.id for c in parent.assigned_children}:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.common.child_not_found"),
        )

    book = await _get_book_or_404(payload.book_id, establishment_id, db)
    if not book.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.book_deactivated"),
        )

    # ⚠️ Le livre doit être d'une section de CET enfant, pas seulement d'une
    # section de la fratrie. Le catalogue du parent est déjà scopé ainsi
    # (`list_parent_books`), mais l'API accepte un `book_id` quelconque : sans
    # ce contrôle, un parent dont un enfant est en Grande Section pouvait
    # réserver un livre de GS POUR son cadet de Petite Section, et immobiliser
    # un exemplaire que l'établissement devrait refuser au comptoir. Le serveur
    # reste l'autorité ; l'écran ne fait que masquer.
    child = next(c for c in parent.assigned_children if c.id == payload.child_id)
    book_section_ids = {s.id for s in book.sections}
    if child.section_id is None or child.section_id not in book_section_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=t("errors.library.book_not_in_child_section"),
        )

    if await _child_has_open_lending(db, payload.child_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.child_already_borrowing"),
        )

    if await _open_lending_count(db, book.id) >= book.total_quantity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.no_copy_available"),
        )

    today = date.today()
    settings_row = await get_or_create_library_settings(establishment_id, db)
    lending = BookLending(
        establishment_id=establishment_id,
        book_id=book.id,
        child_id=payload.child_id,
        # Personne n'a remis le livre : la colonne reste vide jusqu'à la
        # confirmation, et l'écran des prêts n'affiche donc aucun nom.
        lent_by_id=None,
        requested_at=today,
        requested_by_id=parent.id,
        # Provisoires, recalculées à la remise (cf. le modèle).
        borrowed_at=today,
        due_date=today + timedelta(days=settings_row.default_loan_days),
    )
    db.add(lending)
    await db.flush()
    await db.refresh(lending)
    return await _lending_response(lending, db)


async def cancel_my_lending_request(
    parent: User, lending_id: uuid.UUID, db: AsyncSession
) -> None:
    """Le parent retire SA demande, tant qu'elle n'a pas été remise."""
    establishment_id = parent.establishment_id
    if establishment_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=t("errors.common.forbidden")
        )
    lending = await _lending_or_404(lending_id, establishment_id, db)
    # 404 et non 403 sur la demande d'un autre foyer — on ne révèle pas son
    # existence, comme partout ailleurs.
    if lending.requested_by_id != parent.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=t("errors.library.lending_not_found"),
        )
    if not lending.is_pending_request:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.request_not_pending"),
        )
    lending.cancelled_at = date.today()
    await db.flush()


async def confirm_lending(
    lending_id: uuid.UUID,
    establishment_id: uuid.UUID,
    confirmed_by: User,
    db: AsyncSession,
) -> LendingResponse:
    """Le livre change de mains : la demande devient un vrai prêt.

    ⚠️ Les dates sont RECALCULÉES ici, depuis le jour de la remise. Garder
    celles de la demande ferait courir l'échéance à partir du jour où le
    parent a cliqué — donc un livre remis une semaine plus tard serait déjà
    à moitié en retard, et les rappels partiraient sur cette base.
    """
    lending = await _lending_or_404(lending_id, establishment_id, db)
    if not lending.is_pending_request:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.request_not_pending"),
        )
    if not lending.book.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.book_deactivated"),
        )

    today = date.today()
    settings_row = await get_or_create_library_settings(establishment_id, db)
    lending.confirmed_at = today
    lending.lent_by_id = confirmed_by.id
    lending.borrowed_at = today
    lending.due_date = today + timedelta(days=settings_row.default_loan_days)
    await db.flush()
    await db.refresh(lending)
    return await _lending_response(lending, db)


async def decline_lending_request(
    lending_id: uuid.UUID, establishment_id: uuid.UUID, db: AsyncSession
) -> LendingResponse:
    """L'établissement refuse une demande — l'exemplaire est libéré."""
    lending = await _lending_or_404(lending_id, establishment_id, db)
    if not lending.is_pending_request:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=t("errors.library.request_not_pending"),
        )
    lending.cancelled_at = date.today()
    await db.flush()
    await db.refresh(lending)
    return await _lending_response(lending, db)


# ── Rappels ─────────────────────────────────────────────────────
async def _notify_parent(db: AsyncSession, parent: User, items: list[dict]) -> None:
    """Rappel au parent : email best-effort + message injecté dans sa conversation
    admin↔parent (via le chemin admin — la messagerie est hors-RBAC)."""
    locale = coerce_locale(parent.locale)
    try:
        await library_email.send_due_reminder_email(
            to=parent.email,
            parent_first_name=parent.first_name,
            items=items,
            locale=locale,
        )
    except Exception:  # noqa: BLE001 — best-effort (cf. docstring du module)
        logger.exception(
            "Échec d'envoi de l'email de rappel de bibliothèque vers %s", parent.email
        )

    if not parent.establishment_id:
        return
    admin = await _first_active_admin(db, parent.establishment_id)
    if admin is None:
        return
    try:
        from app.modules.messaging.service import (
            get_or_create_own_conversation,
            send_message,
        )

        conversation = await get_or_create_own_conversation(parent, db)
        lines = [t("conversations.library_reminder.intro", locale)]
        for item in items:
            overdue_part = ""
            if item["status"] == "overdue":
                days = item["overdue_days"]
                # Accord porté par deux clés distinctes plutôt que par un
                # « s » ajouté en Python : la règle de pluriel appartient à
                # la langue, pas au code appelant.
                suffix = "one" if days <= 1 else "many"
                overdue_part = t(
                    f"conversations.library_reminder.overdue_{suffix}",
                    locale,
                    days=days,
                )
            lines.append(
                t(
                    "conversations.library_reminder.line",
                    locale,
                    book=item["book_title"],
                    child=item["child_name"],
                    due_date=item["due_date"],
                    overdue=overdue_part,
                )
            )
        await send_message(
            conversation=conversation, sender=admin, body="\n".join(lines), db=db
        )
    except Exception:  # noqa: BLE001 — best-effort
        logger.exception("Échec d'injection du rappel de bibliothèque en messagerie")


async def send_due_reminders(
    establishment_id: uuid.UUID, db: AsyncSession
) -> ReminderResultResponse:
    """Rappelle (email + messagerie admin↔parent) tous les prêts en cours de
    l'établissement dont l'échéance approche ou est dépassée, sauf ceux déjà
    rappelés aujourd'hui."""
    settings = await get_or_create_library_settings(establishment_id, db)
    if not settings.reminders_enabled:
        return ReminderResultResponse(reminded_parents=0, reminded_lendings=0)

    cutoff = date.today() + timedelta(days=settings.reminder_days_before)
    result = await db.execute(
        select(BookLending)
        .where(
            BookLending.establishment_id == establishment_id,
            BookLending.returned_at.is_(None),
            # ⚠️ JAMAIS une demande non confirmée, ni une ligne annulée.
            # Leur `due_date` est PROVISOIRE (cf. le modèle) : sans ces deux
            # filtres, la plateforme réclamerait à une famille le retour d'un
            # livre qu'on ne lui a jamais remis — et qu'elle a peut-être vu
            # refuser. C'est le pire message que ce module puisse envoyer, et
            # il partirait par email ET dans la conversation privée.
            BookLending.cancelled_at.is_(None),
            or_(
                BookLending.confirmed_at.is_not(None),
                BookLending.requested_at.is_(None),
            ),
            BookLending.due_date <= cutoff,
            or_(
                BookLending.last_reminded_on.is_(None),
                BookLending.last_reminded_on < date.today(),
            ),
        )
        .options(
            selectinload(BookLending.book),
            selectinload(BookLending.child).selectinload(Child.parents),
        )
        .order_by(BookLending.due_date.asc())
    )
    lendings = list(result.scalars().all())
    if not lendings:
        return ReminderResultResponse(reminded_parents=0, reminded_lendings=0)

    by_parent: dict[uuid.UUID, User] = {}
    items_by_parent: dict[uuid.UUID, list[dict]] = {}
    for lending in lendings:
        status_enum, overdue_days = _lending_status(lending)
        for parent in lending.child.parents:
            if not parent.is_active:
                continue
            by_parent[parent.id] = parent
            items_by_parent.setdefault(parent.id, []).append(
                {
                    "child_name": _child_full_name(lending.child),
                    "book_title": lending.book.title,
                    "due_date": lending.due_date.isoformat(),
                    "status": status_enum,
                    "overdue_days": overdue_days if status_enum == LendingStatus.overdue else 0,
                }
            )

    for parent_id, parent in by_parent.items():
        await _notify_parent(db, parent, items_by_parent[parent_id])

    # Anti-doublon : un rappel par prêt et par jour (Celery quotidienne +
    # rappels manuels répétés ne spamment pas)
    today = date.today()
    for lending in lendings:
        lending.last_reminded_on = today
    await db.flush()

    return ReminderResultResponse(
        reminded_parents=len(by_parent), reminded_lendings=len(lendings)
    )


# ── Consultation parent ─────────────────────────────────────────
async def list_parent_books(
    parent: User, db: AsyncSession, *, skip: int = 0, limit: int = 50
) -> BookListResponse:
    child_ids = [c.id for c in parent.assigned_children]
    if not child_ids:
        return BookListResponse(total=0, items=[])
    sections_subq = (
        select(Section.id)
        .join(Child, Child.section_id == Section.id)
        .where(Child.id.in_(child_ids))
        .scalar_subquery()
    )
    base_filters = [
        Book.establishment_id == parent.establishment_id,
        Book.is_active.is_(True),
        Book.sections.any(Section.id.in_(sections_subq)),
    ]
    total = await db.scalar(select(func.count()).select_from(Book).where(*base_filters))
    result = await db.execute(
        select(Book)
        .where(*base_filters)
        .options(selectinload(Book.sections))
        .order_by(Book.title.asc())
        .offset(skip)
        .limit(limit)
    )
    books = list(result.scalars().all())
    open_counts = await _open_lending_counts(db, [b.id for b in books])
    items = [_book_response(b, open_counts, localized=True) for b in books]
    return BookListResponse(total=total or 0, items=items)


async def list_parent_lendings(
    parent: User, db: AsyncSession, *, skip: int = 0, limit: int = 50
) -> LendingListResponse:
    child_ids = [c.id for c in parent.assigned_children]
    if not child_ids:
        return LendingListResponse(total=0, items=[])
    base_filters = [
        BookLending.establishment_id == parent.establishment_id,
        BookLending.child_id.in_(child_ids),
    ]
    total = await db.scalar(
        select(func.count()).select_from(BookLending).where(*base_filters)
    )
    result = await db.execute(
        select(BookLending)
        .where(*base_filters)
        .options(
            selectinload(BookLending.book),
            selectinload(BookLending.child),
            selectinload(BookLending.lent_by),
            selectinload(BookLending.requested_by),
        )
        .order_by(BookLending.borrowed_at.desc())
        .offset(skip)
        .limit(limit)
    )
    lendings = list(result.scalars().all())
    items = [await _lending_response(lending, db) for lending in lendings]
    return LendingListResponse(total=total or 0, items=items)


# ── Consultation éducatrice (livres de la section de ses groupes) ──
async def _educator_section_ids(educator_id: uuid.UUID, db: AsyncSession) -> list[uuid.UUID]:
    result = await db.execute(
        select(Group.section_id).where(
            Group.educatrice_id == educator_id, Group.is_active.is_(True)
        )
    )
    return list(result.scalars().all())


async def list_educator_books(
    educator: User, db: AsyncSession, *, skip: int = 0, limit: int = 50
) -> BookListResponse:
    section_ids = await _educator_section_ids(educator.id, db)
    if not section_ids:
        return BookListResponse(total=0, items=[])
    base_filters = [
        Book.establishment_id == educator.establishment_id,
        Book.is_active.is_(True),
        Book.sections.any(Section.id.in_(section_ids)),
    ]
    total = await db.scalar(select(func.count()).select_from(Book).where(*base_filters))
    result = await db.execute(
        select(Book)
        .where(*base_filters)
        .options(selectinload(Book.sections))
        .order_by(Book.title.asc())
        .offset(skip)
        .limit(limit)
    )
    books = list(result.scalars().all())
    open_counts = await _open_lending_counts(db, [b.id for b in books])
    items = [_book_response(b, open_counts, localized=True) for b in books]
    return BookListResponse(total=total or 0, items=items)