"""
consulta_de_fichas.py: os números da tela Fichas (ADR-0021). Sem Flask e sem banco.

Para cada ficha: a identificação, se foi encontrada, quando e por quem. A situação é a do fim
do período importado, com as regras de fichas.py (as mesmas do relatório):
- encontrada: tem REC conforme (regra 7); a data e a hora são as desse REC;
- quem encontrou: o buscador creditado nesse REC (RN-019). Se ele não foi identificado, a tela
  diz isso, em vez de adivinhar;
- não encontrada: ainda em busca (em aberto, ADR-0010) ou dada como não localizada (PER).
Entram as fichas com pelo menos um lançamento válido até o fim do período.
"""
from dataclasses import dataclass
from datetime import date, time

from backend.config import parametros as P
from backend.services.fichas import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA, resumir_fichas
from backend.services.importacao_service import BaseTratada

ENCONTRADAS, NAO_ENCONTRADAS = "encontradas", "nao_encontradas"  # filtros da tela


@dataclass(frozen=True)
class FichaNaTela:
    id_ficha: str
    urgente: bool
    situacao: str                       # ENCONTRADA, NAO_LOCALIZADA ou EM_ABERTO (fichas.py)
    data_achado: date | None
    hora_achado: time | None            # None: o REC conforme não tem hora (RN-020)
    quem_encontrou: str | None          # id do buscador; None: não encontrada ou buscador não identificado
    nome_de_quem_encontrou: str | None

    @property
    def encontrada(self) -> bool:
        return self.situacao == ENCONTRADA

    @property
    def em_busca(self) -> bool:
        return self.situacao == EM_ABERTO

    @property
    def nao_localizada(self) -> bool:
        return self.situacao == NAO_LOCALIZADA


def consultar_fichas(base: BaseTratada) -> list[FichaNaTela]:
    fim = base.periodo
    lancamentos = [l for l in base.tratamento.lancamentos if l.data is not None and l.data <= fim.fim]
    existentes = {l.id_ficha for l in lancamentos if not l.descartado}
    resumos = resumir_fichas(lancamentos, {f: base.tratamento.prioridades[f] for f in existentes}, fim)
    pessoas = base.cadastro.colaboradores
    fichas = []
    for r in resumos.values():
        quem = r.quem_encontrou
        fichas.append(FichaNaTela(
            id_ficha=r.id_ficha, urgente=r.prioridade == P.PRIORIDADE_URGENTE, situacao=r.situacao,
            data_achado=r.data_achado, hora_achado=r.hora_achado if r.data_achado else None,
            quem_encontrou=quem, nome_de_quem_encontrou=pessoas[quem].nome if quem in pessoas else None,
        ))
    return sorted(fichas, key=lambda f: f.id_ficha)


def filtrar(fichas: list[FichaNaTela], situacao: str | None, busca: str | None) -> list[FichaNaTela]:
    """situacao: ENCONTRADAS, NAO_ENCONTRADAS ou None (todas); busca: parte do número, sem diferença de maiúsculas."""
    if busca:
        trecho = busca.strip().upper()
        fichas = [f for f in fichas if trecho in f.id_ficha.upper()]
    if situacao == ENCONTRADAS:
        return [f for f in fichas if f.encontrada]
    if situacao == NAO_ENCONTRADAS:
        return [f for f in fichas if not f.encontrada]
    return fichas
