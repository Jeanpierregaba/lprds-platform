import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.modules.auth.schemas import StrongPassword


class ChildBrief(BaseModel):
    model_config = {"from_attributes": True}

    id:          uuid.UUID
    matricule:   str
    last_name:   str
    first_names: str
    # Le portail parent affiche la photo de son enfant — il faut donc savoir
    # s'il y en a une, sans quoi chaque carte demanderait une image absente.
    has_photo:   bool = False


class ParentCreateRequest(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name:  str = Field(min_length=1, max_length=100)
    nickname:   str = Field(min_length=1, max_length=100)
    phone:      str = Field(min_length=1, max_length=20)
    email:      EmailStr
    # Mot de passe temporaire saisi par le créateur, communiqué par email.
    password:   StrongPassword
    # Au moins un enfant à assigner.
    child_ids:  list[uuid.UUID] = Field(min_length=1)


class GuardianInviteRequest(BaseModel):
    """Inviter un TUTEUR déjà saisi sur une fiche enfant.

    Le tuteur porte déjà son état civil, son téléphone et son email : rien de
    tout cela n'est redemandé ici — le redemander serait une seconde saisie des
    mêmes informations, donc une occasion de les faire diverger de la fiche.

    Ne restent que les deux choses qu'une fiche de tuteur ne porte pas :
    - le **surnom**, qui est le nom AFFICHÉ partout sur la plateforme
      (cf. claude.md) et qu'aucune fiche de contact ne connaît ;
    - le **mot de passe** temporaire, saisi par l'admin comme sur tous les
      autres chemins de création, pour qu'il puisse faire COPIER le message
      d'accès (un mot de passe généré par la plateforme ne traverse jamais
      une réponse HTTP, donc personne ne pourrait le relire).
    """

    guardian_id: uuid.UUID
    nickname:    str = Field(min_length=1, max_length=100)
    password:    StrongPassword


class GuardianInviteResponse(BaseModel):
    """⚠️ `created` dit s'il y a eu un compte NEUF, et c'est l'essentiel.

    Le second enfant d'une famille arrive avec les mêmes parents : l'email est
    alors déjà celui d'un compte existant, qu'on RATTACHE au nouvel enfant au
    lieu de refuser. Dans ce cas rien n'a été créé, aucun email n'est parti, et
    le mot de passe saisi n'a servi à rien — l'écran doit donc le dire au lieu
    de proposer des accès à transmettre qui ne marcheraient pas.
    """

    created: bool
    parent:  "ParentResponse"


class ParentUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name:  str | None = Field(default=None, min_length=1, max_length=100)
    nickname:   str | None = Field(default=None, min_length=1, max_length=100)
    phone:      str | None = Field(default=None, min_length=1, max_length=20)
    email:      EmailStr | None = None
    is_active:  bool | None = None
    # None = inchangé ; une liste fournie REMPLACE l'assignation (min 1 enfant).
    child_ids:  list[uuid.UUID] | None = Field(default=None, min_length=1)


class ParentPasswordResetRequest(BaseModel):
    # L'admin/staff saisit le nouveau mot de passe ; il est envoyé au parent.
    new_password: StrongPassword


class InvitationResendRequest(BaseModel):
    """Corps OPTIONNEL de la relance d'invitation.

    ⚠️ `password` absent = comportement d'origine : un mot de passe est
    généré, il n'existe que dans l'email, et **rien ne le retourne** — la
    réponse reste vide, comme avant. Fourni, il permet à l'admin de
    TRANSMETTRE les accès autrement qu'en comptant sur l'email : il sait ce
    qu'il a saisi, donc son écran peut le lui faire copier. C'est le seul
    chemin possible sans renvoyer un secret dans une réponse HTTP, ce que ce
    module refuse (cf. le routeur).
    """

    password: StrongPassword | None = None


class ParentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id:               uuid.UUID
    email:            str
    first_name:       str
    last_name:        str
    nickname:         str | None
    phone:            str | None
    establishment_id: uuid.UUID | None
    is_active:        bool
    created_at:       datetime
    last_login_at:    datetime | None
    assigned_children: list[ChildBrief] = Field(
        default=[], validation_alias="assigned_children"
    )


class ParentListItem(BaseModel):
    model_config = {"from_attributes": True}

    id:          uuid.UUID
    email:       str
    first_name:  str
    last_name:   str
    nickname:    str | None
    phone:       str | None
    is_active:   bool
    children_count: int = 0


class ParentListResponse(BaseModel):
    total: int
    items: list[ParentListItem]


# `GuardianInviteResponse` nomme `ParentResponse` avant sa définition : la
# référence doit être résolue une fois le module chargé, sinon la première
# validation lève `PydanticUndefinedAnnotation` — à l'exécution, donc en
# production, pas au chargement.
GuardianInviteResponse.model_rebuild()
