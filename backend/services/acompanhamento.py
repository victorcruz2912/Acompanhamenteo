"""
acompanhamento.py: os números das telas Acompanhar produtividade e Operadores (ADR-0021).
Sem Flask e sem banco.

Não cria indicador novo: junta os que já existem (indicadores.py, fichas.py e disparidade.py)
do jeito que cada tela precisa.
- produtividade(): os painéis da tela inicial, num período;
- resumo_por_pessoa(): os números de cada pessoa;
- operador(): os números de uma pessoa, dia a dia;
- dias_do_grafico(): os dias que os gráficos "por dia" mostram.

Termos das telas (ADR-0021):
- busca: a tentativa da pergunta 3 (regra 5 do dicionário): uma ficha buscada por uma pessoa
  num dia, encerrada por REC ou DEV (disparidade.tentativas);
- encontrada no dia: a ficha teve o REC conforme naquele dia (regra 7);
- em busca no fim do dia: a ficha estava em aberto no fim do dia (ADR-0010 e ADR-0020);
- buscas por dia trabalhado: buscas ÷ dias disponíveis da pessoa (dia útil, já na equipe, sem ausência);
- área da ficha em busca: a área do lançamento válido mais recente dela (onde foi buscada por último).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction

from backend.config import parametros as P
from backend.services.consulta_de_fichas import dias_com_lancamento
from backend.services.disparidade import Tentativa, tentativas
from backend.services.fichas import EM_ABERTO, ENCONTRADA, ResumoFicha
from backend.services.importacao_service import BaseTratada
from backend.services.indicadores import (RESPONSAVEL, Jornada, TotalJornada, arredondar, dias_sem_registro,
                                          jornada, producao, semanas_do_periodo, solicitacoes)
from backend.services.jornada import dias_uteis
from backend.services.tratamento import Periodo

# Com menos dias úteis que isto no período, os gráficos "por dia" mostram também os dias
# anteriores (apagados), para que um dia sozinho tenha com o que ser comparado.
MINIMO_DE_DIAS_NO_GRAFICO = 5


def _por_dia(total: int, dias: int) -> float | None:
    return arredondar(Fraction(total, dias), 1) if dias else None


def ultimo_dia_com_registro(base: BaseTratada) -> date:
    """O último dia do período com algum lançamento válido (ou o fim do período, se não houver)."""
    dias = dias_com_lancamento(base)
    return dias[-1] if dias else base.periodo.fim


def dias_do_grafico(base: BaseTratada, periodo: Periodo) -> list[tuple[date, bool]]:
    """
    Os dias dos gráficos "por dia": (dia, está no período). São os dias úteis do período e os
    dias com lançamento. Se forem menos que MINIMO_DE_DIAS_NO_GRAFICO, entram antes os dias
    úteis anteriores da base, como contexto.
    """
    com_registro = {l.data for l in base.tratamento.validos() if l.data and periodo.contem(l.data)}
    dias = sorted(set(dias_uteis(periodo.inicio, periodo.fim)) | com_registro)
    faltam = MINIMO_DE_DIAS_NO_GRAFICO - len(dias)
    anteriores = dias_uteis(base.periodo.inicio, periodo.inicio - timedelta(days=1)) if faltam > 0 else []
    contexto = anteriores[-faltam:] if anteriores else []
    return [(d, False) for d in contexto] + [(d, True) for d in dias]


# --- Pessoas e equipes -------------------------------------------------------------

@dataclass
class ResumoPessoa:
    id_colaborador: str
    nome: str | None
    funcao: str | None
    equipe: str | None
    buscas: int                         # tentativas em que a pessoa buscou a ficha
    encontradas: int                    # dessas, as que encontraram a ficha
    registros: int                      # lançamentos em que a pessoa é a responsável (etapas registradas)
    dias_disponiveis: int
    buscas_por_dia: float | None        # buscas ÷ dias disponíveis
    percentual_em_busca: float | None   # da jornada, com pelo menos uma ficha em busca (pergunta 5)
    dias_sem_registro: int
    ausencias: int                      # dias úteis do período com ausência registrada


def _buscas_por_pessoa(lista: list[Tentativa]) -> dict[str, list[int]]:
    contagem: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for t in lista:
        if t.pessoa:
            contagem[t.pessoa][0] += 1
            contagem[t.pessoa][1] += t.encontrada
    return contagem


def resumo_por_pessoa(base: BaseTratada, periodo: Periodo, j: Jornada | None = None) -> list[ResumoPessoa]:
    """Uma linha por pessoa do cadastro (j: a jornada do período, se já foi calculada)."""
    buscas = _buscas_por_pessoa(tentativas(base, periodo))
    registros = Counter()
    for linha in producao(base, periodo):
        if linha.papel == RESPONSAVEL:
            registros[linha.id_colaborador] += linha.total
    sem_registro = Counter(d.id_colaborador for d in dias_sem_registro(base, periodo))
    uteis = set(dias_uteis(periodo.inicio, periodo.fim))
    ausencias = Counter(pessoa for (pessoa, dia) in base.cadastro.ausencias if dia in uteis)
    resumos = []
    for p in (j or jornada(base, periodo)).por_pessoa:
        feitas, achadas = buscas[p.id_colaborador]
        resumos.append(ResumoPessoa(
            p.id_colaborador, p.nome, p.funcao, p.equipe, feitas, achadas, registros[p.id_colaborador],
            p.dias_disponiveis, _por_dia(feitas, p.dias_disponiveis), p.percentual_em_busca,
            sem_registro[p.id_colaborador], ausencias[p.id_colaborador],
        ))
    return resumos


# --- Acompanhar produtividade (tela inicial) -------------------------------------

@dataclass
class DiaDoGrafico:
    dia: date
    no_periodo: bool                    # False: dia de contexto, antes do período
    encontradas: int                    # fichas encontradas no dia
    em_busca: int                       # fichas em busca no fim do dia
    buscas: int                         # buscas feitas no dia (todas as pessoas)


@dataclass
class ResumoArea:
    area: str
    buscas: int
    encontradas: int                    # buscas que encontraram a ficha
    em_busca: int                       # fichas em busca no fim do período, buscadas por último nesta área


@dataclass
class Produtividade:
    periodo: Periodo
    encontradas: int                    # encontradas no período
    nao_localizadas: int                # encerradas sem localização no período (5ª tentativa ou PER; ADR-0023)
    em_busca: list[ResumoFicha]         # em aberto no fim do período, da mais antiga para a mais nova
    urgentes: int                       # fichas urgentes, entre as do período
    urgentes_em_busca: int
    encontradas_por_buscas: dict[int, int]  # quantas buscas cada encontrada levou (a última faixa junta as demais)
    dias: list[DiaDoGrafico]
    semanas: list[tuple[Periodo, int]]  # fichas encontradas em cada semana do período
    areas: list[ResumoArea]
    pessoas: list[ResumoPessoa]
    buscas: int                         # todas as buscas do período, inclusive sem buscador identificado
    buscas_sem_buscador: int
    jornada: TotalJornada               # da equipe inteira

    @property
    def dias_uteis(self) -> int:
        return sum(d.no_periodo and d.dia.weekday() in P.DIAS_UTEIS for d in self.dias)


def _area_da_ficha(base: BaseTratada, ate: date) -> dict[str, str]:
    """A área do lançamento válido mais recente de cada ficha, até a data (onde foi buscada por último)."""
    ultimo: dict[str, tuple] = {}
    for l in base.tratamento.validos():
        if l.data is None or l.data > ate or not l.area.strip():
            continue
        chave = (l.data, l.hora is not None, l.hora, l.posicao)
        if l.id_ficha not in ultimo or chave > ultimo[l.id_ficha][0]:
            ultimo[l.id_ficha] = (chave, l.area.strip())
    return {ficha: area for ficha, (_, area) in ultimo.items()}


def produtividade(base: BaseTratada, periodo: Periodo) -> Produtividade:
    s = solicitacoes(base, periodo)
    encontradas = [f for f in s.fichas if f.situacao == ENCONTRADA]
    em_busca = sorted((f for f in s.fichas if f.situacao == EM_ABERTO),
                      key=lambda f: (f.inicio_busca is None, f.inicio_busca, f.id_ficha))
    urgentes = [f for f in s.fichas if f.prioridade == P.PRIORIDADE_URGENTE]

    ultima_faixa = P.TENTATIVAS_PARA_PER
    por_buscas = Counter(min(max(f.tentativas, 1), ultima_faixa) for f in encontradas)

    dias = dias_do_grafico(base, periodo)
    inicio_do_grafico = dias[0][0] if dias else periodo.inicio
    buscas_do_grafico = tentativas(base, Periodo(inicio_do_grafico, periodo.fim))
    buscas_por_dia = Counter(t.dia for t in buscas_do_grafico)
    no_grafico = []
    for dia, no_periodo in dias:
        s_dia = solicitacoes(base, Periodo(dia, dia))
        no_grafico.append(DiaDoGrafico(dia, no_periodo, s_dia.atendidas, s_dia.em_aberto, buscas_por_dia[dia]))

    do_periodo = [t for t in buscas_do_grafico if periodo.contem(t.dia)]
    por_area: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for t in do_periodo:
        if t.area:
            por_area[t.area][0] += 1
            por_area[t.area][1] += t.encontrada
    area_da_ficha = _area_da_ficha(base, periodo.fim)
    em_busca_por_area = Counter(area_da_ficha.get(f.id_ficha) for f in em_busca)
    areas = [ResumoArea(area, feitas, achadas, em_busca_por_area[area])
             for area, (feitas, achadas) in sorted(por_area.items())]
    for area in sorted(a for a in em_busca_por_area if a and a not in por_area):
        areas.append(ResumoArea(area, 0, 0, em_busca_por_area[area]))

    j = jornada(base, periodo)
    pessoas = resumo_por_pessoa(base, periodo, j)
    return Produtividade(
        periodo=periodo, encontradas=s.atendidas, nao_localizadas=s.nao_atendidas,
        em_busca=em_busca, urgentes=len(urgentes),
        urgentes_em_busca=sum(f.situacao == EM_ABERTO for f in urgentes),
        encontradas_por_buscas={n: por_buscas[n] for n in range(1, ultima_faixa + 1)},
        dias=no_grafico,
        semanas=[(semana, solicitacoes(base, semana).atendidas) for semana in semanas_do_periodo(periodo)],
        areas=areas, pessoas=pessoas,
        buscas=len(do_periodo), buscas_sem_buscador=sum(t.pessoa is None for t in do_periodo), jornada=j.equipe,
    )


# --- Operador -----------------------------------------------------------------------

@dataclass
class DiaDoOperador:
    dia: date
    no_periodo: bool
    buscas: int
    encontradas: int
    registros: int                      # lançamentos em que a pessoa é a responsável, no dia


@dataclass
class Operador:
    resumo: ResumoPessoa
    dias: list[DiaDoOperador]
    dias_uteis: int                     # do período (para "8 de 10 dias úteis")


def operador(base: BaseTratada, pessoa: str, periodo: Periodo) -> Operador:
    dias = dias_do_grafico(base, periodo)
    do_grafico = Periodo(dias[0][0] if dias else periodo.inicio, periodo.fim)
    por_dia: dict[date, list[int]] = defaultdict(lambda: [0, 0, 0])
    for t in tentativas(base, do_grafico):
        if t.pessoa == pessoa:
            por_dia[t.dia][0] += 1
            por_dia[t.dia][1] += t.encontrada
    for linha in producao(base, do_grafico):
        if linha.id_colaborador == pessoa and linha.papel == RESPONSAVEL:
            for dia, n in linha.por_dia.items():
                por_dia[dia][2] += n
    resumo = next(r for r in resumo_por_pessoa(base, periodo) if r.id_colaborador == pessoa)
    return Operador(resumo, [DiaDoOperador(d, no, *por_dia[d]) for d, no in dias],
                    len(dias_uteis(periodo.inicio, periodo.fim)))
