"""Demandes d'emprunt posées par les parents

Un parent réserve un livre pour son enfant ; le prêt ne devient réel qu'à la
remise, confirmée par un membre du personnel.

⚠️ AUCUNE REPRISE DE DONNÉES, et c'est volontaire. Les quatre colonnes sont
nullables et laissées à NULL sur l'existant : `requested_at IS NULL` se lit
« prêt saisi directement par le personnel », c'est-à-dire exactement ce que
sont toutes les lignes déjà en base. Elles gardent donc leur statut
(`active` / `overdue` / `returned`) et continuent de recevoir leurs rappels.
Poser une valeur par défaut aurait transformé chaque prêt en cours en
« demande », donc l'aurait sorti des rappels du jour au lendemain — le défaut
silencieux que la reprise des exemptions et celle de `attendance:write`
avaient dû réparer après coup.

⚠️ `lent_by_id` devient NULLABLE : tant qu'une demande n'est pas confirmée,
personne n'a remis le livre. Y mettre le parent ferait dire à la colonne le
contraire de son nom.

Revision ID: 0745fae3c2cc
Revises: c93d7a41f6b2
Create Date: 2026-12-17 13:36:55.368723
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0745fae3c2cc'
down_revision: Union[str, None] = 'c93d7a41f6b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FK_REQUESTED_BY = 'fk_book_lendings_requested_by_id_users'


def upgrade() -> None:
    op.add_column('book_lendings', sa.Column('requested_at', sa.Date(), nullable=True))
    op.add_column('book_lendings', sa.Column('requested_by_id', sa.UUID(), nullable=True))
    op.add_column('book_lendings', sa.Column('confirmed_at', sa.Date(), nullable=True))
    op.add_column('book_lendings', sa.Column('cancelled_at', sa.Date(), nullable=True))
    op.alter_column('book_lendings', 'lent_by_id', existing_type=sa.UUID(), nullable=True)
    op.create_index(
        op.f('ix_book_lendings_requested_by_id'),
        'book_lendings', ['requested_by_id'], unique=False,
    )
    # Nommée explicitement : sans nom, l'autogenerate écrit
    # `op.drop_constraint(None, ...)` au downgrade, qui échoue.
    op.create_foreign_key(
        FK_REQUESTED_BY, 'book_lendings', 'users',
        ['requested_by_id'], ['id'], ondelete='RESTRICT',
    )


def downgrade() -> None:
    # ⚠️ Une demande en attente n'a PAS de `lent_by_id` : remettre la colonne
    # NOT NULL échouerait sur elle. Ces lignes n'existent que depuis cette
    # révision et ne décrivent aucun livre sorti — on les retire, plutôt que
    # de laisser le downgrade planter sur une base qui a servi.
    op.execute('DELETE FROM book_lendings WHERE lent_by_id IS NULL')
    op.drop_constraint(FK_REQUESTED_BY, 'book_lendings', type_='foreignkey')
    op.drop_index(op.f('ix_book_lendings_requested_by_id'), table_name='book_lendings')
    op.alter_column('book_lendings', 'lent_by_id', existing_type=sa.UUID(), nullable=False)
    op.drop_column('book_lendings', 'cancelled_at')
    op.drop_column('book_lendings', 'confirmed_at')
    op.drop_column('book_lendings', 'requested_by_id')
    op.drop_column('book_lendings', 'requested_at')
