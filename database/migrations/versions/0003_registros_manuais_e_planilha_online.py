"""Migration 0003: registros adicionados pela tela e planilha online (ADR-0026).

- registro_manual: colaboradores e registros de fichas adicionados pela tela, guardados com a
  impressão digital da base (não é apagada quando a base em uso muda);
- planilha_online: a planilha do Google Planilhas conectada (no máximo uma);
- importacao.conteudo: o texto dos 4 arquivos da base em uso, para tratá-la de novo quando um
  registro é adicionado.

Escrita à mão, no mesmo formato da 0001 e da 0002, e conferida com "alembic check".

Revision ID: a6c2d8f41e93
Revises: 3f1a9c2e7b40
Create Date: 2026-12-18 09:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a6c2d8f41e93'
down_revision: Union[str, Sequence[str], None] = '3f1a9c2e7b40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('registro_manual',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('base', sa.String(), nullable=False),
    sa.Column('arquivo', sa.String(), nullable=False),
    sa.Column('valores', sa.JSON(), nullable=False),
    sa.Column('adicionado_por', sa.String(), nullable=False),
    sa.Column('adicionado_em', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("arquivo IN ('colaboradores.csv', 'producao.csv')", name=op.f('ck_registro_manual_arquivo_valido')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_registro_manual'))
    )
    op.create_index('ix_registro_manual_base', 'registro_manual', ['base'], unique=False)
    op.create_table('planilha_online',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('id_planilha', sa.String(), nullable=False),
    sa.Column('conectada_por', sa.String(), nullable=False),
    sa.Column('conectada_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('verificada_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('atualizada_em', sa.DateTime(timezone=True), nullable=True),
    sa.Column('arquivos', sa.JSON(none_as_null=True), nullable=True),
    sa.Column('erro', sa.String(), nullable=True),
    sa.CheckConstraint('id = 1', name=op.f('ck_planilha_online_uma_so')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_planilha_online'))
    )
    op.add_column('importacao', sa.Column('conteudo', sa.JSON(none_as_null=True), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('importacao', 'conteudo')
    op.drop_table('planilha_online')
    op.drop_index('ix_registro_manual_base', table_name='registro_manual')
    op.drop_table('registro_manual')
