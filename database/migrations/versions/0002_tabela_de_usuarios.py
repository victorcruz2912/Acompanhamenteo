"""Migration 0002: cria a tabela de usuários do controle de acesso (ADR-0018).

Escrita à mão, no mesmo formato da 0001, e conferida com "alembic check" (que compara
os modelos com o banco e não acusou diferença). A lista de perfis da restrição CHECK
vem de parametros.PERFIS: se ela mudar, é preciso uma migration nova
(o teste test_restricoes_do_banco.py aponta a divergência).

Revision ID: 3f1a9c2e7b40
Revises: 7d3876833b2a
Create Date: 2026-12-16 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f1a9c2e7b40'
down_revision: Union[str, Sequence[str], None] = '7d3876833b2a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('usuario',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('login', sa.String(), nullable=False),
    sa.Column('perfil', sa.String(), nullable=False),
    sa.Column('senha_hash', sa.String(), nullable=False),
    sa.Column('falhas_seguidas', sa.Integer(), server_default=sa.text('0'), nullable=False),
    sa.Column('bloqueado_ate', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("perfil IN ('gestor', 'consulta')", name=op.f('ck_usuario_perfil_valido')),
    sa.CheckConstraint('falhas_seguidas >= 0', name=op.f('ck_usuario_falhas_nao_negativas')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_usuario')),
    sa.UniqueConstraint('login', name=op.f('uq_usuario_login'))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('usuario')
