"""
indicadores_service.py: coordena o cálculo dos indicadores (ADR-0015).

    carregar a base (via repositório) -> conferir o filtro -> calcular -> devolver

Mesmo padrão do ImportacaoService: o service não sabe COMO a base é lida. Ele recebe
um repositório que cumpra o contrato RepositorioDeIndicadores. Na aplicação, a base vem
do banco (IndicadoresRepository); nos testes, pode vir direto dos CSVs, sem banco.

Os cálculos em si estão em indicadores.py. Aqui ficam só as regras de USO:
- sem filtro, vale o período inteiro da base importada;
- o filtro precisa estar dentro desse período e ter início antes do fim;
- o tipo de atividade, se informado, precisa existir no cadastro.
"""
from datetime import date
from typing import Protocol

from backend.services import indicadores as calc
from backend.services.disparidade import Disparidade, disparidade
from backend.services.importacao_service import BaseTratada
from backend.services.tratamento import Periodo


class RepositorioDeIndicadores(Protocol):
    def carregar_base(self) -> BaseTratada | None: ...


class SemBaseImportada(Exception):
    """Nenhuma base foi importada ainda."""


class FiltroInvalido(ValueError):
    """O filtro pedido não faz sentido para a base importada (a mensagem explica por quê)."""


class IndicadoresService:
    def __init__(self, repositorio: RepositorioDeIndicadores) -> None:
        self._repositorio = repositorio
        self._base: BaseTratada | None = None

    def base(self) -> BaseTratada:
        """Lê a base uma única vez por instância (o controller cria uma instância por requisição)."""
        if self._base is None:
            self._base = self._repositorio.carregar_base()
            if self._base is None:
                raise SemBaseImportada("Nenhuma base importada. Rode: python -m database.seeds.importar")
        return self._base

    # --- Filtros -------------------------------------------------------------
    def periodo(self, inicio: date | None = None, fim: date | None = None) -> Periodo:
        importado = self.base().periodo
        inicio, fim = inicio or importado.inicio, fim or importado.fim
        if inicio > fim:
            raise FiltroInvalido(f"A data inicial ({inicio:%d/%m/%Y}) é posterior à final ({fim:%d/%m/%Y}).")
        if inicio < importado.inicio or fim > importado.fim:
            raise FiltroInvalido(f"O período precisa estar dentro da base importada "
                                 f"({importado.inicio:%d/%m/%Y} a {importado.fim:%d/%m/%Y}).")
        return Periodo(inicio, fim)

    def _atividade(self, atividade: str | None) -> str | None:
        if atividade is None:
            return None
        codigo = atividade.strip().upper()
        if codigo not in self.base().cadastro.tipos:
            raise FiltroInvalido(f"Tipo de atividade desconhecido: {atividade}. "
                                 f"Use um destes: {', '.join(sorted(self.base().cadastro.tipos))}.")
        return codigo

    def validar_filtros(self, inicio=None, fim=None, atividade=None) -> Periodo:
        """Confere o período e a atividade de uma vez (FiltroInvalido) e devolve o período."""
        self._atividade(atividade)
        return self.periodo(inicio, fim)

    # --- Perguntas -----------------------------------------------------------
    def producao(self, inicio=None, fim=None, atividade=None) -> list[calc.LinhaProducao]:
        return calc.producao(self.base(), self.periodo(inicio, fim), self._atividade(atividade))

    def comparacao(self, referencia: tuple[date, date] | None = None,
                   comparado: tuple[date, date] | None = None, atividade=None) -> calc.Comparacao:
        """Sem os períodos, compara a semana 2 com a semana 1 da base importada."""
        if referencia is None and comparado is None:
            semanas = calc.semanas_padrao(self.base().periodo)
            if semanas is None:
                raise FiltroInvalido("A base importada tem uma semana só: informe os dois períodos a comparar.")
            ref, comp = semanas
        elif referencia is None or comparado is None:
            raise FiltroInvalido("Informe os dois períodos a comparar, ou nenhum (semana 1 x semana 2).")
        else:
            ref, comp = self.periodo(*referencia), self.periodo(*comparado)
        return calc.comparar(self.base(), ref, comp, self._atividade(atividade))

    def evolucao(self, inicio=None, fim=None, atividade=None) -> calc.Evolucao:
        """Cada semana do período comparada com a anterior (a tela de relatórios usa esta)."""
        return calc.evolucao(self.base(), self.periodo(inicio, fim), self._atividade(atividade))

    def qualidade(self) -> calc.Qualidade:
        return calc.qualidade(self.base())

    def jornada(self, inicio=None, fim=None) -> calc.Jornada:
        return calc.jornada(self.base(), self.periodo(inicio, fim))

    def dias_sem_registro(self, inicio=None, fim=None) -> list[calc.DiaSemRegistro]:
        return calc.dias_sem_registro(self.base(), self.periodo(inicio, fim))

    def solicitacoes(self, inicio=None, fim=None) -> calc.Solicitacoes:
        return calc.solicitacoes(self.base(), self.periodo(inicio, fim))

    def disparidade(self, inicio=None, fim=None) -> Disparidade:
        """Pergunta 3 (ADR-0016): quem está fora do padrão do grupo, com o mesmo filtro de período."""
        return disparidade(self.base(), self.periodo(inicio, fim))    