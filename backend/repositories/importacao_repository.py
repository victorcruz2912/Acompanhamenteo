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

Registros adicionados pela tela (ADR-0026): a tabela registro_manual NÃO está na lista de exclusão.
Ela guarda o que foi digitado em cada base (pela impressão digital) e sobrevive à troca de base.
"""
from datetime import datetime

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from backend.models import (
    Ausencia, Colaborador, Ficha, Importacao, Lancamento, Ocorrencia, RegistroManual, TipoAtividade,
)
from backend.services.importacao_service import BaseGuardada, BaseTratada
from backend.services.importacao_service import RegistroManual as Registro
from backend.services.tratamento import Periodo

# Ordem de exclusão: primeiro quem aponta para os outros (chaves estrangeiras).
TABELAS_NA_ORDEM_DE_EXCLUSAO = [Ocorrencia, Lancamento, Ficha, Ausencia, Importacao, Colaborador, TipoAtividade]


class ImportacaoRepository:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def registros_da_base(self, chave: str) -> list[Registro]:
        """As linhas adicionadas pela tela nesta base, na ordem em que foram adicionadas."""
        linhas = self._sessao.scalars(
            select(RegistroManual).where(RegistroManual.base == chave).order_by(RegistroManual.id)
        )
        return [Registro(r.arquivo, dict(r.valores), r.adicionado_por, r.adicionado_em) for r in linhas]

    def guardar_registro(self, chave: str, registro: Registro) -> None:
        self._sessao.add(RegistroManual(
            base=chave, arquivo=registro.arquivo, valores=registro.valores,
            adicionado_por=registro.adicionado_por,
            adicionado_em=registro.adicionado_em or datetime.now().astimezone(),
        ))
        self._sessao.flush()  # a importação que vem em seguida já encontra o registro

    def base_guardada(self) -> BaseGuardada | None:
        importacao = self._sessao.scalars(select(Importacao).order_by(Importacao.id.desc())).first()
        if importacao is None:
            return None
        return BaseGuardada(
            origem=importacao.origem,
            arquivos=dict(importacao.arquivos),
            periodo=Periodo(importacao.periodo_inicio, importacao.periodo_fim, importacao.periodo_informado),
            conteudo=dict(importacao.conteudo or {}),
        )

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
            conteudo=base.conteudo or None,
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