"""Thème saisonnier par établissement (Noël, Pâques, fin d'année, vacances)

Revision ID: c93d7a41f6b2
Revises: e422abd84d45
Create Date: 2026-12-15

⚠️ Colonne NULLABLE sans valeur par défaut, volontairement : NULL se lit
« apparence habituelle », et c'est l'état de tous les établissements
existants. Poser un défaut non nul aurait allumé un décor chez tout le monde
au redéploiement, sans que personne ne l'ait demandé — exactement le défaut
silencieux que la reprise des exemptions et celle de `attendance:write`
avaient dû réparer après coup.

⚠️ TEXTE et non enum PostgreSQL (cf. `SeasonalTheme`) : ajouter un thème ne
doit pas demander de migration, et l'autogenerate ne voit pas les changements
de valeurs d'un enum.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c93d7a41f6b2"
down_revision: Union[str, None] = "e422abd84d45"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "establishments",
        sa.Column("active_theme", sa.String(length=20), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("establishments", "active_theme")
