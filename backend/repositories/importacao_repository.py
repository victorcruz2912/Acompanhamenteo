"""
importacao_repository.py: etapa CARREGAR do ETL. Grava a base tratada no banco.

Uma importação SUBSTITUI a base anterior (premissa documentada): primeiro apaga
tudo, depois insere. Como tudo acontece na MESMA sessão (transação), ou a nova
base entra inteira, ou nada muda: nunca fica uma base "pela metade".

Duas importações ao mesmo tempo se atrapalhariam: testado com o banco vazio, a segunda
falhava com erro de chave duplicada (as chaves primárias impedem a duplicação, mas o
usuário recebe um erro). Por isso a importação começa travando a tabela importacao:
uma segunda importação ESPERA a primeira terminar e então conclui normalmente.
A trava é liberada sozinha no fim da transação.
"""
from datetime import datetime

from sqlalchemy import delete, text
from sqlalchemy.orm import Session

from backend.models import (
    Ausencia, Colaborador, Ficha, Importacao, Lancamento, Ocorrencia, TipoAtividade,
)
from backend.services.importacao_service import BaseTratada

# Ordem de exclusão: primeiro quem aponta para os outros (chaves estrangeiras).
TABELAS_NA_ORDEM_DE_EXCLUSAO = [Ocorrencia, Lancamento, Ficha, Ausencia, Importacao, Colaborador, TipoAtividade]


class ImportacaoRepository:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def substituir_base(self, base: BaseTratada) -> int:
        self._sessao.execute(text("LOCK TABLE importacao IN EXCLUSIVE MODE"))
        for tabela in TABELAS_NA_ORDEM_DE_EXCLUSAO:
            self._sessao.execute(delete(tabela))

        # Grava em etapas, na ordem das dependências: primeiro as tabelas que são
        # apontadas pelas outras. O flush() envia cada etapa ao banco antes da seguinte;
        # sem isso, o banco recusa uma ausência de alguém que "ainda não existe".
        cad = base.cadastro
        self._sessao.add_all(Colaborador(**c.model_dump()) for c in cad.colaboradores.values())
        self._sessao.add_all(TipoAtividade(**t.model_dump()) for t in cad.tipos.values())
        self._sessao.add_all(Ficha(id_ficha=f, prioridade=p) for f, p in base.tratamento.prioridades.items())
        self._sessao.flush()
        self._sessao.add_all(Ausencia(**a.model_dump()) for a in cad.ausencias.values())

        importacao = Importacao(
            realizada_em=datetime.now().astimezone(),  # com o fuso horário do computador
            origem=base.origem,
            arquivos=base.arquivos,
            periodo_inicio=base.periodo.inicio,
            periodo_fim=base.periodo.fim,
            periodo_informado=base.periodo.informado,
            avisos=cad.avisos,
        )
        self._sessao.add(importacao)
        self._sessao.flush()  # gera o id da importação, usado pelos lançamentos

        for l in base.tratamento.lancamentos:
            self._sessao.add(Lancamento(
                id_importacao=importacao.id,
                linha_arquivo=l.linha,
                valores_originais=l.entrada.valores_originais() if l.entrada else None,
                gerado_pelo_tratamento=l.gerado,
                id_lancamento_origem=l.id_lancamento,
                data=l.data,
                hora=l.hora,
                hora_imputada=l.hora_imputada,
                id_ficha=l.id_ficha or None,
                codigo_atividade=l.codigo if l.codigo in cad.tipos else None,
                id_responsavel_creditado=l.responsavel_creditado,
                id_buscador_creditado=l.buscador_creditado,
                area=l.area,
                resultado_conferencia=l.resultado or None,
                observacao=l.observacao,
                descartado=l.descartado,
                sinalizado=l.sinalizado,
                ocorrencias=[Ocorrencia(regra=o.regra, acao=o.acao, campo=o.campo,
                                        valor_original=o.valor_original, valor_usado=o.valor_usado,
                                        descricao=o.descricao) for o in l.ocorrencias],
            ))
        self._sessao.flush()
        return importacao.id