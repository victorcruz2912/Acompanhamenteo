"""
acompanhamento_service.py: monta as telas de acompanhamento (ADR-0021).

    filtros da tela -> IndicadoresService (confere e carrega a base) -> acompanhamento.py
                    e consulta_de_fichas.py (calculam) -> telas.py (apresenta)

- atalhos(): os períodos prontos (período todo, última semana, último dia);
- produtividade(): Acompanhar produtividade, a página inicial;
- operadores() e operador(): a lista de nomes e a tela de uma pessoa;
- fichas(): a situação de cada ficha no fim da base ou num dia escolhido, com as abas, a
  busca pelo número e os alertas do dia (ADR-0023);
- sino(): os alertas do topo: os de fichas do último dia da base (ADR-0023) e quem está
  abaixo do padrão dos colegas (ADR-0022);
- qualidade() e qualidade_csv(): o que o tratamento fez com a planilha da base em uso (ADR-0024).

As permissões vêm em `pode` (ADR-0018): sem VER_DISPARIDADE, a comparação com os colegas
não é nem calculada, e o sino mostra só os alertas de fichas.
"""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

from backend.config import parametros as P
from backend.services import telas as T
from backend.services.acesso import VER_AUSENCIAS, VER_DISPARIDADE, VER_INDICADORES
from backend.services.acompanhamento import operador, produtividade, ultimo_dia_com_registro
from backend.services.alertas import AlertaDeFicha, alertas_do_dia
from backend.services.bases import bases_do_sistema
from backend.services.consulta_de_fichas import (FILTROS, consultar_fichas, dias_com_lancamento, fichas_do_dia,
                                                 filtrar, resumo_do_dia, tem_o_numero)
from backend.services.importacao_service import BaseTratada
from backend.services.indicadores import semanas_do_periodo
from backend.services.indicadores_service import FiltroInvalido, IndicadoresService, SemBaseImportada
from backend.services.qualidade import GrupoInvalido, TelaDeQualidade, csv_da_qualidade, tela_de_qualidade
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

    # --- Fichas (ADR-0021 e ADR-0023) ------------------------------------------------------
    def opcoes_de_dia(self, escolhido: date | None) -> list[T.OpcaoDeDia]:
        """Os dias que o filtro "Dia" oferece: os que têm lançamento na base."""
        return T.opcoes_de_dia(dias_com_lancamento(self._ind.base()), escolhido)

    @staticmethod
    def _nomes(base: BaseTratada) -> dict[str, str]:
        return {i: c.nome for i, c in base.cadastro.colaboradores.items() if c.nome}

    @staticmethod
    def _conferir_dia(base: BaseTratada, dia: date) -> None:
        if not base.periodo.contem(dia):
            raise FiltroInvalido(f"O dia {dia:%d/%m/%Y} está fora da base importada "
                                 f"({base.periodo.inicio:%d/%m/%Y} a {base.periodo.fim:%d/%m/%Y}).")
        if dia.weekday() not in P.DIAS_UTEIS:
            raise FiltroInvalido(f"{dia:%d/%m/%Y} cai num fim de semana, sem expediente (regra 1 do dicionário). "
                                 "Escolha um dia útil.")

    @staticmethod
    def _alertas(base: BaseTratada, dia: date) -> list[AlertaDeFicha]:
        """Os alertas de fichas do dia, com o percurso de cada ficha até o fim dele (alertas.py)."""
        return alertas_do_dia(consultar_fichas(base, dia), dia, dia in dias_com_lancamento(base))

    def fichas(self, situacao: str | None, busca: str | None, dia: date | None = None) -> T.TelaDeFichas:
        """Sem dia: a situação no fim da base. Com dia: as fichas daquele dia e os alertas dele."""
        if situacao is not None and situacao not in FILTROS:
            raise FiltroInvalido(f"Situação desconhecida: {situacao}. Use as abas da tela.")
        base = self._ind.base()
        nomes = self._nomes(base)
        if dia is None:
            da_busca = filtrar(consultar_fichas(base), None, busca)
            ultimo = ultimo_dia_com_registro(base)
            return T.tela_de_fichas(da_busca, filtrar(da_busca, situacao, None), situacao, base.periodo.fim, nomes,
                                    T.quadro_de_alertas(self._alertas(base, ultimo), ultimo))
        self._conferir_dia(base, dia)
        ate_o_dia = consultar_fichas(base, dia)
        com_expediente = dia in dias_com_lancamento(base)
        do_dia = filtrar(fichas_do_dia(ate_o_dia, dia, com_expediente), None, busca)
        alertas = [a for a in alertas_do_dia(ate_o_dia, dia, com_expediente) if tem_o_numero(a.id_ficha, busca)]
        return T.tela_do_dia(do_dia, filtrar(do_dia, situacao, None), situacao, dia, nomes,
                             resumo_do_dia(ate_o_dia, dia), alertas, com_expediente)

    # --- Sino de alertas (ADR-0022 e ADR-0023) --------------------------------------------
    def sino(self, pode: Callable[[str], bool]) -> T.Sino | None:
        """
        - Fichas (quem vê os indicadores): os alertas urgentes e de atenção do ÚLTIMO DIA com
          lançamento na base, o mesmo dia do atalho "Último dia".
        - Produtividade (só quem vê a comparação): quem está abaixo do padrão dos colegas no
          PERÍODO TODO da base. Numa semana só, quase todos ficam abaixo do mínimo de tentativas
          (ADR-0017) e o sino nunca tocaria.
        None: não há sino (o perfil não vê nenhuma das duas partes, ou nenhuma base foi importada).
        """
        try:
            base = self._ind.base()
        except SemBaseImportada:
            return None
        fichas = None
        if pode(VER_INDICADORES):
            dia = ultimo_dia_com_registro(base)
            fichas = T.sino_de_fichas(self._alertas(base, dia), dia)
        produtividade_ = T.sino_de_produtividade(self._ind.disparidade()) if pode(VER_DISPARIDADE) else None
        return T.sino(fichas, produtividade_)

    # --- Qualidade dos dados (ADR-0024) ----------------------------------------------------
    def qualidade(self, grupo: str | None, regra: str | None, procura: str | None, pode: Callable[[str], bool],
                  pasta_das_bases: Path, raiz: Path) -> TelaDeQualidade:
        """O que o tratamento fez com a planilha. A base em uso ganha o nome da lista de bases."""
        base = self._ind.base()
        em_uso = bases_do_sistema(pasta_das_bases, raiz, base).em_uso
        try:
            return tela_de_qualidade(base, em_uso, grupo, regra, procura, pode(VER_AUSENCIAS))
        except GrupoInvalido as erro:
            raise FiltroInvalido(str(erro)) from erro

    def qualidade_csv(self, pode: Callable[[str], bool]) -> str:
        return csv_da_qualidade(self._ind.base(), pode(VER_AUSENCIAS))
