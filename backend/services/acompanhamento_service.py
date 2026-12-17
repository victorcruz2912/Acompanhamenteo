"""
acompanhamento_service.py: monta as telas de acompanhamento (ADR-0021).

    filtros da tela -> IndicadoresService (confere e carrega a base) -> acompanhamento.py
                    e consulta_de_fichas.py (calculam) -> telas.py (apresenta)

- atalhos(): os períodos prontos (período todo, última semana, último dia);
- produtividade(): Acompanhar produtividade, a página inicial;
- operadores() e operador(): a lista de nomes e a tela de uma pessoa;
- fichas(): a situação de cada ficha, com filtro e busca pelo número;
- sino(): os alertas do topo, quem está abaixo do padrão dos colegas (ADR-0022).

As permissões vêm em `pode` (ADR-0018): sem VER_DISPARIDADE, a comparação com os colegas
não é nem calculada, e não há sino.
"""
from dataclasses import dataclass
from datetime import date
from typing import Callable

from backend.services import telas as T
from backend.services.acesso import VER_DISPARIDADE
from backend.services.acompanhamento import operador, produtividade, ultimo_dia_com_registro
from backend.services.consulta_de_fichas import ENCONTRADAS, NAO_ENCONTRADAS, consultar_fichas, filtrar
from backend.services.indicadores import semanas_do_periodo
from backend.services.indicadores_service import FiltroInvalido, IndicadoresService, SemBaseImportada
from backend.services.relatorios import texto_do_periodo
from backend.services.tratamento import Periodo


@dataclass(frozen=True)
class Atalho:
    """Um período pronto. inicio e fim None: o período inteiro da base (sem filtro na URL)."""
    rotulo: str
    inicio: date | None
    fim: date | None
    atual: bool


class AcompanhamentoService:
    def __init__(self, indicadores: IndicadoresService) -> None:
        self._ind = indicadores

    def periodo_da_base(self) -> Periodo:
        return self._ind.base().periodo

    def atalhos(self, inicio: date | None, fim: date | None) -> list[Atalho]:
        """Os períodos prontos, sem repetir: numa base de uma semana, "última semana" é o período todo."""
        base = self._ind.base()
        escolhido = (inicio or base.periodo.inicio, fim or base.periodo.fim)
        semana = semanas_do_periodo(base.periodo)[-1]
        dia = ultimo_dia_com_registro(base)
        atalhos, vistos = [], set()
        for rotulo, ini, fi in (("Período todo", base.periodo.inicio, base.periodo.fim),
                                ("Última semana", semana.inicio, semana.fim), ("Último dia", dia, dia)):
            if (ini, fi) in vistos:
                continue
            vistos.add((ini, fi))
            todo = (ini, fi) == (base.periodo.inicio, base.periodo.fim)
            atalhos.append(Atalho(rotulo, None if todo else ini, None if todo else fi, (ini, fi) == escolhido))
        return atalhos

    def _disparidade(self, periodo: Periodo, pode: Callable[[str], bool]):
        return self._ind.disparidade(periodo.inicio, periodo.fim) if pode(VER_DISPARIDADE) else None

    # --- Acompanhar produtividade --------------------------------------------------
    def produtividade(self, inicio, fim, pode: Callable[[str], bool]) -> T.TelaProdutividade:
        periodo = self._ind.periodo(inicio, fim)
        return T.tela_de_produtividade(produtividade(self._ind.base(), periodo), self._disparidade(periodo, pode))

    # --- Operadores --------------------------------------------------------------------
    def operadores(self) -> list[T.ItemDaLista]:
        return T.lista_de_operadores(self._ind.base().cadastro.colaboradores)

    def operador(self, pessoa: str, inicio, fim, pode: Callable[[str], bool]) -> T.TelaDoOperador:
        if pessoa not in self._ind.base().cadastro.colaboradores:
            raise FiltroInvalido(f"Operador desconhecido: {pessoa}.")
        periodo = self._ind.periodo(inicio, fim)
        return T.tela_do_operador(operador(self._ind.base(), pessoa, periodo), texto_do_periodo(periodo),
                                  self._disparidade(periodo, pode))

    # --- Fichas --------------------------------------------------------------------------
    def fichas(self, situacao: str | None, busca: str | None) -> T.TelaDeFichas:
        if situacao not in (None, ENCONTRADAS, NAO_ENCONTRADAS):
            raise FiltroInvalido(f"Situação desconhecida: {situacao}. Use as abas da tela.")
        base = self._ind.base()
        da_busca = filtrar(consultar_fichas(base), None, busca)
        return T.tela_de_fichas(da_busca, filtrar(da_busca, situacao, None), situacao, base.periodo.fim)

    # --- Sino de alertas (ADR-0022) ------------------------------------------------------
    def sino(self, pode: Callable[[str], bool]) -> T.Sino | None:
        """
        Quem está abaixo do padrão dos colegas no PERÍODO TODO da base: numa semana só, quase
        todos ficam abaixo do mínimo de tentativas (ADR-0017) e o sino nunca tocaria.
        None: não há sino (o perfil não vê a comparação, ou nenhuma base foi importada).
        """
        if not pode(VER_DISPARIDADE):
            return None
        try:
            return T.sino(self._ind.disparidade())
        except SemBaseImportada:
            return None
