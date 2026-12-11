"""Migration 0001: cria as tabelas do modelo de dados (docs/modelo-de-dados.md).

Gerada com "alembic revision --autogenerate" e REVISADA manualmente (ADR-0005, regra 4):
conferidas as 7 tabelas, as chaves estrangeiras, as restrições UNIQUE e CHECK, os
índices, os valores padrão e os campos opcionais do cadastro (ADR-0014). Atenção: o
autogenerate NÃO detecta mudanças em restrições CHECK; se elas mudarem nos modelos,
escreva a migration correspondente à mão (o teste test_restricoes_do_banco.py aponta
a divergência).

Revision ID: 7d3876833b2a
Revises: 
Create Date: 2026-12-11 13:12:33.903088

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7d3876833b2a'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('colaborador',
    sa.Column('id_colaborador', sa.String(), nullable=False),
    sa.Column('nome', sa.String(), nullable=True),
    sa.Column('funcao', sa.String(), nullable=True),
    sa.Column('equipe', sa.String(), nullable=True),
    sa.Column('horario_inicio', sa.Time(), nullable=True),
    sa.Column('horario_fim', sa.Time(), nullable=True),
    sa.Column('inicio_almoco', sa.Time(), nullable=True),
    sa.Column('jornada_diaria_h', sa.Integer(), nullable=True),
    sa.Column('folga_semanal', sa.String(), nullable=True),
    sa.Column('data_inicio', sa.Date(), nullable=True),
    sa.CheckConstraint('(horario_inicio IS NULL AND horario_fim IS NULL AND inicio_almoco IS NULL) OR (horario_inicio IS NOT NULL AND horario_fim IS NOT NULL AND inicio_almoco IS NOT NULL AND horario_inicio < horario_fim AND inicio_almoco >= horario_inicio AND inicio_almoco < horario_fim)', name=op.f('ck_colaborador_expediente_coerente')),
    sa.CheckConstraint('jornada_diaria_h IS NULL OR jornada_diaria_h BETWEEN 1 AND 24', name=op.f('ck_colaborador_jornada_valida')),
    sa.PrimaryKeyConstraint('id_colaborador', name=op.f('pk_colaborador'))
    )
    op.create_table('ficha',
    sa.Column('id_ficha', sa.String(), nullable=False),
    sa.Column('prioridade', sa.String(), nullable=False),
    sa.PrimaryKeyConstraint('id_ficha', name=op.f('pk_ficha'))
    )
    op.create_table('importacao',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('realizada_em', sa.DateTime(timezone=True), nullable=False),
    sa.Column('origem', sa.String(), nullable=False),
    sa.Column('arquivos', sa.JSON(), nullable=False),
    sa.Column('periodo_inicio', sa.Date(), nullable=False),
    sa.Column('periodo_fim', sa.Date(), nullable=False),
    sa.Column('periodo_informado', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('avisos', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_importacao'))
    )
    op.create_table('tipo_atividade',
    sa.Column('codigo', sa.String(), nullable=False),
    sa.Column('descricao', sa.String(), nullable=True),
    sa.Column('responsavel', sa.String(), nullable=True),
    sa.Column('momento_do_registro', sa.String(), nullable=True),
    sa.Column('ordem_etapa', sa.Integer(), nullable=True),
    sa.PrimaryKeyConstraint('codigo', name=op.f('pk_tipo_atividade'))
    )
    op.create_table('ausencia',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('id_colaborador', sa.String(), nullable=False),
    sa.Column('data', sa.Date(), nullable=False),
    sa.Column('tipo', sa.String(), nullable=True),
    sa.ForeignKeyConstraint(['id_colaborador'], ['colaborador.id_colaborador'], name=op.f('fk_ausencia_id_colaborador_colaborador')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ausencia')),
    sa.UniqueConstraint('id_colaborador', 'data', name=op.f('uq_ausencia_id_colaborador_data'))
    )
    op.create_table('lancamento',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('id_importacao', sa.Integer(), nullable=False),
    sa.Column('linha_arquivo', sa.Integer(), nullable=True),
    sa.Column('valores_originais', sa.JSON(none_as_null=True), nullable=True),
    sa.Column('gerado_pelo_tratamento', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('id_lancamento_origem', sa.BigInteger(), nullable=True),
    sa.Column('data', sa.Date(), nullable=True),
    sa.Column('hora', sa.Time(), nullable=True),
    sa.Column('hora_imputada', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('id_ficha', sa.String(), nullable=True),
    sa.Column('codigo_atividade', sa.String(), nullable=True),
    sa.Column('id_responsavel_creditado', sa.String(), nullable=True),
    sa.Column('id_buscador_creditado', sa.String(), nullable=True),
    sa.Column('area', sa.String(), nullable=False),
    sa.Column('resultado_conferencia', sa.String(), nullable=True),
    sa.Column('observacao', sa.String(), nullable=False),
    sa.Column('descartado', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('sinalizado', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.CheckConstraint('(gerado_pelo_tratamento AND linha_arquivo IS NULL AND valores_originais IS NULL) OR (NOT gerado_pelo_tratamento AND linha_arquivo IS NOT NULL AND valores_originais IS NOT NULL)', name=op.f('ck_lancamento_origem_coerente')),
    sa.CheckConstraint('NOT (descartado AND sinalizado)', name=op.f('ck_lancamento_descartado_nao_sinalizado')),
    sa.CheckConstraint('NOT hora_imputada OR hora IS NOT NULL', name=op.f('ck_lancamento_hora_imputada_tem_hora')),
    sa.CheckConstraint('descartado OR (data IS NOT NULL AND id_ficha IS NOT NULL AND codigo_atividade IS NOT NULL)', name=op.f('ck_lancamento_valido_tem_campos_essenciais')),
    sa.ForeignKeyConstraint(['codigo_atividade'], ['tipo_atividade.codigo'], name=op.f('fk_lancamento_codigo_atividade_tipo_atividade')),
    sa.ForeignKeyConstraint(['id_buscador_creditado'], ['colaborador.id_colaborador'], name=op.f('fk_lancamento_id_buscador_creditado_colaborador')),
    sa.ForeignKeyConstraint(['id_ficha'], ['ficha.id_ficha'], name=op.f('fk_lancamento_id_ficha_ficha')),
    sa.ForeignKeyConstraint(['id_importacao'], ['importacao.id'], name=op.f('fk_lancamento_id_importacao_importacao')),
    sa.ForeignKeyConstraint(['id_responsavel_creditado'], ['colaborador.id_colaborador'], name=op.f('fk_lancamento_id_responsavel_creditado_colaborador')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_lancamento')),
    sa.UniqueConstraint('id_importacao', 'linha_arquivo', name=op.f('uq_lancamento_id_importacao_linha_arquivo'))
    )
    op.create_index('ix_lancamento_buscador_data', 'lancamento', ['id_buscador_creditado', 'data'], unique=False)
    op.create_index('ix_lancamento_data_codigo', 'lancamento', ['data', 'codigo_atividade'], unique=False)
    op.create_index('ix_lancamento_id_ficha', 'lancamento', ['id_ficha'], unique=False)
    op.create_index('ix_lancamento_responsavel_data', 'lancamento', ['id_responsavel_creditado', 'data'], unique=False)
    op.create_table('ocorrencia',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('id_lancamento', sa.Integer(), nullable=False),
    sa.Column('regra', sa.String(), nullable=False),
    sa.Column('acao', sa.String(), nullable=False),
    sa.Column('campo', sa.String(), nullable=True),
    sa.Column('valor_original', sa.String(), nullable=True),
    sa.Column('valor_usado', sa.String(), nullable=True),
    sa.Column('descricao', sa.String(), nullable=False),
    sa.CheckConstraint("acao IN ('corrigido', 'descartado', 'imputado', 'inferido', 'sinalizado', 'cobertura', 'inserido')", name=op.f('ck_ocorrencia_acao_valida')),
    sa.CheckConstraint("regra LIKE 'RN-___'", name=op.f('ck_ocorrencia_regra_no_formato')),
    sa.ForeignKeyConstraint(['id_lancamento'], ['lancamento.id'], name=op.f('fk_ocorrencia_id_lancamento_lancamento'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ocorrencia')),
    sa.UniqueConstraint('id_lancamento', 'regra', name=op.f('uq_ocorrencia_id_lancamento_regra'))
    )
    op.create_index('ix_ocorrencia_regra', 'ocorrencia', ['regra'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_ocorrencia_regra', table_name='ocorrencia')
    op.drop_table('ocorrencia')
    op.drop_index('ix_lancamento_responsavel_data', table_name='lancamento')
    op.drop_index('ix_lancamento_id_ficha', table_name='lancamento')
    op.drop_index('ix_lancamento_data_codigo', table_name='lancamento')
    op.drop_index('ix_lancamento_buscador_data', table_name='lancamento')
    op.drop_table('lancamento')
    op.drop_table('ausencia')
    op.drop_table('tipo_atividade')
    op.drop_table('importacao')
    op.drop_table('ficha')
    op.drop_table('colaborador')