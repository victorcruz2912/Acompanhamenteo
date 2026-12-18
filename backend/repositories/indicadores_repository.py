"""
indicadores_repository.py: lê do banco a base importada, para o cálculo dos indicadores.

O repository devolve a base no MESMO formato que a importação produz (BaseTratada).
Assim, os cálculos de backend/services/indicadores.py funcionam igual com a base lida
do banco ou com a base acabada de tratar a partir dos CSVs. Um teste de integração
prova que os indicadores dão exatamente o mesmo resultado pelos dois caminhos
(tests/integracao/test_indicadores_banco.py).

Como o banco guarda o resultado do tratamento (ADR-0011):
- os valores USADOS vêm das colunas do lançamento (data, hora, créditos, área...);
- os valores INFORMADOS no arquivo vêm de valores_originais (a linha como veio);
- os motivos vêm da tabela ocorrencia;
- a prioridade consolidada da ficha vem da tabela ficha (RN-014).

Só lê: quem escreve no banco é a importação.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.models import Ausencia, Colaborador, Ficha, Importacao, Lancamento, TipoAtividade
from backend.services.importacao_service import BaseTratada
from backend.services.leitura_csv import Cadastro
from backend.services.tratamento import LancamentoTratado, Periodo, ResultadoTratamento
from backend.services.tratamento import Ocorrencia as OcorrenciaDoTratamento
from backend.validators.csv_schemas import (
    AusenciaEntrada, ColaboradorEntrada, LancamentoEntrada, TipoAtividadeEntrada,
)


def _campos(registro, schema) -> dict:
    """Os campos do schema de entrada, lidos do registro do banco (as colunas têm os mesmos nomes)."""
    return {campo: getattr(registro, campo) for campo in schema.model_fields}


def _lancamento(registro: Lancamento, prioridades: dict[str, str]) -> LancamentoTratado:
    """Remonta o lançamento tratado a partir das duas camadas gravadas no banco."""
    entrada = (LancamentoEntrada(linha=registro.linha_arquivo, **registro.valores_originais)
               if registro.valores_originais is not None else None)  # None = gerado pelo tratamento

    def informado(campo: str, se_gerado: str | None) -> str:
        return getattr(entrada, campo).strip().upper() if entrada else (se_gerado or "")

    return LancamentoTratado(
        entrada=entrada,
        id_lancamento=registro.id_lancamento_origem,
        data=registro.data,
        hora=registro.hora,
        id_ficha=registro.id_ficha or "",
        prioridade=informado("prioridade", prioridades.get(registro.id_ficha)),
        codigo=registro.codigo_atividade or informado("codigo_atividade", None),
        responsavel=informado("id_responsavel", registro.id_responsavel_creditado),
        buscador=informado("id_buscador", registro.id_buscador_creditado),
        area=registro.area,
        resultado=registro.resultado_conferencia or "",
        observacao=registro.observacao,
        hora_imputada=registro.hora_imputada,
        buscador_creditado=registro.id_buscador_creditado,
        responsavel_creditado=registro.id_responsavel_creditado,
        descartado=registro.descartado,
        ocorrencias=[OcorrenciaDoTratamento(o.regra, o.acao, o.descricao, o.campo, o.valor_original, o.valor_usado)
                     for o in sorted(registro.ocorrencias, key=lambda o: o.id)],
    )


class IndicadoresRepository:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def carregar_base(self) -> BaseTratada | None:
        """A base importada, ou None se nenhuma importação foi feita."""
        importacao = self._sessao.scalars(select(Importacao).order_by(Importacao.id.desc())).first()
        if importacao is None:
            return None

        cadastro = Cadastro(
            colaboradores={c.id_colaborador: ColaboradorEntrada(**_campos(c, ColaboradorEntrada))
                           for c in self._sessao.scalars(select(Colaborador))},
            tipos={t.codigo: TipoAtividadeEntrada(**_campos(t, TipoAtividadeEntrada))
                   for t in self._sessao.scalars(select(TipoAtividade))},
            ausencias={(a.id_colaborador, a.data): AusenciaEntrada(**_campos(a, AusenciaEntrada))
                       for a in self._sessao.scalars(select(Ausencia))},
            avisos=list(importacao.avisos or []),
        )
        prioridades = {f: p for f, p in self._sessao.execute(select(Ficha.id_ficha, Ficha.prioridade))}
        # selectinload: busca as ocorrências de todos os lançamentos numa consulta só, e não uma por lançamento.
        registros = self._sessao.scalars(
            select(Lancamento)
            .where(Lancamento.id_importacao == importacao.id)
            .options(selectinload(Lancamento.ocorrencias))
            .order_by(Lancamento.id)
        ).all()
        return BaseTratada(
            origem=importacao.origem,
            arquivos=dict(importacao.arquivos),
            periodo=Periodo(importacao.periodo_inicio, importacao.periodo_fim, importacao.periodo_informado),
            cadastro=cadastro,
            tratamento=ResultadoTratamento([_lancamento(r, prioridades) for r in registros], prioridades),
            realizada_em=importacao.realizada_em,
        )