"""
relatorios_service.py: monta o relatório que a pessoa pediu no gerador (ADR-0019).

    filtros + assuntos marcados -> IndicadoresService (calcula) -> filtro de equipe/pessoa
                                -> relatorios.py (apresenta cada seção)

Regras de uso dos filtros:
- os filtros são conferidos uma vez, para o relatório inteiro (período dentro da base,
  atividade, equipe e pessoa que existem), mesmo que nenhuma seção marcada os use;
- período e tipo de atividade são aplicados pelo IndicadoresService;
- equipe e pessoa só ESCOLHEM AS LINHAS mostradas. O cálculo continua sendo feito com
  todos: nos pontos de atenção, por exemplo, a pessoa é comparada com o grupo inteiro,
  mesmo quando só a linha dela aparece. Os totais por função também continuam do núcleo;
- uma seção que não usa um filtro escolhido diz isso num aviso, em vez de ignorá-lo calada;
- as listas de equipes, pessoas e atividades vêm da base importada, nunca do código.
"""
from dataclasses import dataclass, replace
from datetime import date
from typing import Callable

from backend.services import relatorios as R
from backend.services.acesso import VER_AUSENCIAS
from backend.services.indicadores_service import FiltroInvalido, IndicadoresService
from backend.services.tratamento import Periodo


@dataclass(frozen=True)
class Filtros:
    inicio: date | None = None
    fim: date | None = None
    atividade: str | None = None
    equipe: str | None = None
    pessoa: str | None = None
    secoes: tuple[str, ...] = ()     # os assuntos marcados (nomes de R.SECOES)


@dataclass(frozen=True)
class OpcoesDeFiltro:
    periodo: Periodo
    atividades: list[tuple[str, str]]  # (código, descrição)
    equipes: list[str]
    pessoas: list[tuple[str, str]]     # (id, "id nome")


@dataclass
class RelatorioGerado:
    periodo: str
    filtros: list[tuple[str, str]]     # (filtro, valor escolhido), para o cabeçalho e a impressão
    secoes: list[R.Relatorio]


class SecaoDesconhecida(LookupError):
    """Não existe seção com esse nome."""


def _juntar(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def filtros_usados(f: Filtros) -> list[str]:
    """Os filtros que a pessoa preencheu (PERIODO, ATIVIDADE, EQUIPE, PESSOA)."""
    usados = {R.PERIODO: f.inicio or f.fim, R.ATIVIDADE: f.atividade, R.EQUIPE: f.equipe, R.PESSOA: f.pessoa}
    return [nome for nome, valor in usados.items() if valor]


def aviso_de_filtros_ignorados(secao: R.Secao, f: Filtros) -> str | None:
    ignorados = [R.NOMES_DOS_FILTROS[n] for n in filtros_usados(f) if n not in secao.filtros]
    if not ignorados:
        return None
    if not secao.filtros:
        return f"Esta seção vale para a base inteira: não usa o filtro de {_juntar(ignorados)}."
    return f"Esta seção não usa o filtro de {_juntar(ignorados)}."


class RelatoriosService:
    def __init__(self, indicadores: IndicadoresService) -> None:
        self._ind = indicadores

    # --- O formulário -------------------------------------------------------------
    def opcoes(self) -> OpcoesDeFiltro:
        base = self._ind.base()
        colaboradores = base.cadastro.colaboradores
        tipos = sorted(base.cadastro.tipos.values(), key=lambda t: (t.ordem_etapa is None, t.ordem_etapa, t.codigo))
        return OpcoesDeFiltro(
            periodo=base.periodo,
            atividades=[(t.codigo, f"{t.codigo}: {t.descricao}" if t.descricao else t.codigo) for t in tipos],
            equipes=sorted({c.equipe for c in colaboradores.values() if c.equipe}),
            pessoas=[(i, R.rotulo_da_pessoa(i, colaboradores[i].nome)) for i in sorted(colaboradores)],
        )

    @staticmethod
    def secoes(pode: Callable[[str], bool]) -> list[R.Secao]:
        """Os assuntos que o perfil pode marcar, na ordem do relatório."""
        return [s for s in R.SECOES.values() if pode(s.permissao)]

    @staticmethod
    def escolhidas(nomes: tuple[str, ...]) -> list[R.Secao]:
        """As seções pedidas, na ordem do relatório (não na ordem do endereço)."""
        if not nomes:
            raise FiltroInvalido("Marque pelo menos um assunto para gerar o relatório.")
        desconhecidas = [n for n in nomes if n not in R.SECOES]
        if desconhecidas:
            raise FiltroInvalido(f"Assunto desconhecido: {desconhecidas[0]}.")
        return [s for s in R.SECOES.values() if s.nome in nomes]

    # --- Filtros ------------------------------------------------------------------
    def pessoas_escolhidas(self, filtros: Filtros) -> set[str] | None:
        """As pessoas que ficam na tela, ou None (todas)."""
        if not filtros.equipe and not filtros.pessoa:
            return None
        opcoes = self.opcoes()
        if filtros.equipe and filtros.equipe not in opcoes.equipes:
            raise FiltroInvalido(f"Equipe desconhecida: {filtros.equipe}.")
        colaboradores = self._ind.base().cadastro.colaboradores
        if filtros.pessoa and filtros.pessoa not in colaboradores:
            raise FiltroInvalido(f"Pessoa desconhecida: {filtros.pessoa}.")
        return {i for i, c in colaboradores.items()
                if (not filtros.equipe or c.equipe == filtros.equipe) and (not filtros.pessoa or i == filtros.pessoa)}

    def _descrever(self, f: Filtros) -> list[tuple[str, str]]:
        """Os filtros escolhidos, em texto, para o cabeçalho do relatório."""
        opcoes = self.opcoes()
        atividades, pessoas = dict(opcoes.atividades), dict(opcoes.pessoas)
        return [
            ("Equipe", f.equipe or "todas"),
            ("Pessoa", pessoas[f.pessoa] if f.pessoa else "todas"),
            ("Tipo de atividade", atividades.get(f.atividade.strip().upper(), f.atividade) if f.atividade else "todos"),
        ]

    # --- O relatório --------------------------------------------------------------
    def gerar(self, filtros: Filtros, pode: Callable[[str], bool]) -> RelatorioGerado:
        """
        O relatório com as seções marcadas. Quem chama já conferiu a permissão de cada seção
        (controller); aqui, por garantia, uma seção sem permissão nunca é calculada.
        """
        secoes = self.escolhidas(filtros.secoes)
        periodo = self._ind.validar_filtros(filtros.inicio, filtros.fim, filtros.atividade)
        self.pessoas_escolhidas(filtros)
        return RelatorioGerado(
            periodo=R.texto_do_periodo(periodo),
            filtros=self._descrever(filtros),
            secoes=[self.relatorio(s.nome, filtros, pode) for s in secoes if pode(s.permissao)],
        )

    def relatorio(self, nome: str, filtros: Filtros, pode: Callable[[str], bool]) -> R.Relatorio:
        """Uma seção do relatório (também usada pelo CSV, que exporta uma tabela dela)."""
        secao = R.SECOES.get(nome)
        if secao is None:
            raise SecaoDesconhecida(nome)
        f = self._so_os_que_se_aplicam(secao, filtros)
        ids = self.pessoas_escolhidas(f)

        def manter(linhas, campo="id_colaborador"):
            return [l for l in linhas if ids is None or getattr(l, campo) in ids]

        ind = self._ind
        if nome == "atencao":
            d = ind.disparidade(f.inicio, f.fim)
            r = R.disparidade(secao, d, manter(d.pessoas), pode(VER_AUSENCIAS))
        elif nome == "producao":
            r = R.producao(secao, ind.periodo(f.inicio, f.fim), manter(ind.producao(f.inicio, f.fim, f.atividade)))
        elif nome == "evolucao":
            e = ind.evolucao(f.inicio, f.fim, f.atividade)
            r = R.evolucao(secao, e, [manter(c.por_pessoa, "grupo") for c in e.comparacoes], ids is not None)
        elif nome == "jornada":
            j = ind.jornada(f.inicio, f.fim)
            r = R.jornada(secao, j, manter(j.por_pessoa), ids is not None)
        elif nome == "dias-sem-registro":
            r = R.dias_sem_registro(secao, ind.periodo(f.inicio, f.fim), manter(ind.dias_sem_registro(f.inicio, f.fim)))
        elif nome == "solicitacoes":
            r = R.solicitacoes(secao, ind.solicitacoes(f.inicio, f.fim))
        else:
            r = R.qualidade(secao, ind.qualidade(), ind.base().periodo)
        aviso = aviso_de_filtros_ignorados(secao, filtros)
        if aviso:
            r.avisos.append(aviso)
        return r

    @staticmethod
    def _so_os_que_se_aplicam(secao: R.Secao, f: Filtros) -> Filtros:
        usa = set(secao.filtros)
        return replace(
            f,
            inicio=f.inicio if R.PERIODO in usa else None, fim=f.fim if R.PERIODO in usa else None,
            atividade=f.atividade if R.ATIVIDADE in usa else None,
            equipe=f.equipe if R.EQUIPE in usa else None, pessoa=f.pessoa if R.PESSOA in usa else None,
        )
