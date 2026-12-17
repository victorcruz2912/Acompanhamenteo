"""
disparidade.py: pergunta 3, "alguém está fora do padrão do grupo?" (ADR-0016 e ADR-0017).

A regra, em uma frase: cada buscador é comparado com o que os COLEGAS encontraram nas
mesmas áreas, com o mesmo número de tentativas.

    tentativa  = busca de uma ficha num dia, por um buscador, encerrada por REC ou DEV
                 (regra 5 do dicionário, vista pelo lado de quem buscou)
    encontrada = tentativa com REC conforme (regra 7)
    taxa dos colegas na área = encontradas ÷ tentativas dos OUTROS buscadores naquela área
                 (ADR-0017: a pessoa não entra no padrão com que é comparada)
    esperadas  = soma, área por área, de (tentativas da pessoa × taxa dos colegas na área)
    razão      = encontradas ÷ esperadas         (1,00 = exatamente o padrão dos colegas)

    razão <= 1 - limite  -> abaixo do padrão
    razão >= 1 + limite  -> acima do padrão

Por que assim: a área pesa mais do que a pessoa (a Área 1 tem maior índice de acerto,
regra 3), e quem escolhe a área e distribui as fichas é o líder. Ausências e data de
início já entram, porque reduzem as tentativas.

Com poucos dados, a resposta é "não há dados suficientes", e não um alerta (ADR-0017):
- a pessoa precisa de um mínimo de tentativas no período (MINIMO_DE_TENTATIVAS_DA_PESSOA);
- numa área, os colegas precisam de um mínimo de tentativas (MINIMO_DE_TENTATIVAS_DA_AREA)
  para que a taxa deles valha; as tentativas da pessoa numa área sem taxa ficam fora da
  conta (e são informadas);
- o grupo precisa de um mínimo de pessoas com tentativas suficientes (MINIMO_DE_PESSOAS).

O resultado indica um DESVIO PARA ANÁLISE, e não avalia o desempenho: a base não
registra a dificuldade de cada ficha.

Como os outros cálculos, este módulo não conhece o Flask nem o banco. As contas usam
frações exatas; só o resultado exibido é arredondado (ADR-0015).
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction

from backend.config import parametros as P
from backend.services.importacao_service import BaseTratada
from backend.services.indicadores import arredondar
from backend.services.jornada import dias_disponiveis, horas_disponiveis
from backend.services.tratamento import Periodo

ABAIXO = "abaixo do padrão"
DENTRO = "dentro do padrão"
ACIMA = "acima do padrão"
INSUFICIENTE = "dados insuficientes"
FORA = "fora da comparação"

AVISO = ("O alerta indica um desvio para análise, e não avalia o desempenho de ninguém: "
         "a base não registra a dificuldade de cada ficha, que o chefe considera ao distribuí-las.")


@dataclass
class TaxaDaArea:
    """Informação geral de cada área, com todos os buscadores. Cada pessoa é comparada com a
    taxa dos COLEGAS, que aparece em AreaDaPessoa."""
    area: str
    tentativas: int
    encontradas: int
    taxa_percentual: float


@dataclass
class AreaDaPessoa:
    area: str
    tentativas: int                     # da pessoa
    encontradas: int
    tentativas_dos_colegas: int
    encontradas_dos_colegas: int
    taxa_dos_colegas_percentual: float | None
    esperadas: float | None             # None: a área ficou fora da conta
    considerada: bool                   # False: os colegas têm menos tentativas que o mínimo da área


@dataclass
class Ausencia:
    data: date
    tipo: str | None


@dataclass
class LinhaDisparidade:
    id_colaborador: str
    nome: str | None
    funcao: str | None
    equipe: str | None
    situacao: str
    motivo: str
    tentativas: int                     # as que entram na conta (áreas consideradas)
    encontradas: int
    esperadas: float | None
    razao: float | None
    desvio_percentual: float | None     # (razão - 1) × 100: -56,0 = 56% abaixo do esperado
    por_area: list[AreaDaPessoa]
    tentativas_fora_da_conta: int       # em área sem taxa dos colegas ou sem área informada
    dias_disponiveis: int
    ausencias: list[Ausencia]
    horas_disponiveis: float | None
    encontradas_por_hora_disponivel: float | None  # contexto (mesma taxa da pergunta 2)

    @property
    def sinalizada(self) -> bool:
        return self.situacao in (ABAIXO, ACIMA)


@dataclass
class Disparidade:
    periodo: Periodo
    grupo: str
    limite_percentual: float
    minimo_de_tentativas_da_pessoa: int
    minimo_de_tentativas_da_area: int
    minimo_de_pessoas: int
    taxas_por_area: list[TaxaDaArea]
    pessoas: list[LinhaDisparidade]
    aviso_do_grupo: str | None          # preenchido quando o grupo inteiro não pode ser comparado
    tentativas_sem_buscador: int        # RN-019: sem buscador identificado, não há a quem atribuir
    aviso: str = AVISO
    sinalizadas: list[LinhaDisparidade] = field(init=False)

    def __post_init__(self):
        self.sinalizadas = [p for p in self.pessoas if p.sinalizada]


@dataclass
class Tentativa:
    """Uma busca: uma ficha, buscada por uma pessoa num dia, encerrada por REC ou DEV (regra 5)."""
    pessoa: str | None       # None: sem buscador identificado (RN-019)
    id_ficha: str
    dia: date
    area: str
    encontrada: bool = False


def tentativas(base: BaseTratada, periodo: Periodo) -> list[Tentativa]:
    """
    As tentativas do período: uma por (buscador, ficha, dia) com REC ou DEV. Um REC divergente
    seguido de REC conforme no mesmo dia é UMA tentativa, encontrada. Sem buscador identificado,
    a tentativa existe (alguém buscou), mas fica sem pessoa: uma por (ficha, dia).
    Também usada pelas telas (ADR-0021), onde cada tentativa é uma "busca".
    """
    por_chave: dict[tuple[str | None, str, date], Tentativa] = {}
    for l in base.tratamento.validos():
        if l.codigo not in (P.REC, P.DEV) or not periodo.contem(l.data):
            continue
        pessoa = l.buscador_creditado or None
        tentativa = por_chave.setdefault((pessoa, l.id_ficha, l.data),
                                         Tentativa(pessoa, l.id_ficha, l.data, l.area.strip()))
        if l.codigo == P.REC and l.resultado == P.CONFORME:
            tentativa.encontrada = True
    return list(por_chave.values())


def _tentativas(base: BaseTratada, periodo: Periodo) -> tuple[dict[str, list[Tentativa]], int]:
    """As tentativas de cada pessoa no período, e quantas ficaram sem buscador identificado."""
    por_pessoa = defaultdict(list)
    sem_buscador = 0
    for t in tentativas(base, periodo):
        if t.pessoa is None:
            sem_buscador += 1
        else:
            por_pessoa[t.pessoa].append(t)
    return por_pessoa, sem_buscador


def _por_area(tentativas: list[Tentativa]) -> dict[str, tuple[int, int]]:
    """{área: (tentativas, encontradas)}, sem as tentativas sem área."""
    contagem = defaultdict(lambda: [0, 0])
    for t in tentativas:
        if t.area:
            contagem[t.area][0] += 1
            contagem[t.area][1] += t.encontrada
    return {area: (t, e) for area, (t, e) in contagem.items()}


def _pct(valor: Fraction | None) -> float | None:
    return arredondar(valor * 100, 1) if valor is not None else None


def disparidade(base: BaseTratada, periodo: Periodo, limite: float = P.LIMITE_DE_DISPARIDADE,
                minimo_da_pessoa: int = P.MINIMO_DE_TENTATIVAS_DA_PESSOA,
                minimo_da_area: int = P.MINIMO_DE_TENTATIVAS_DA_AREA,
                minimo_de_pessoas: int = P.MINIMO_DE_PESSOAS) -> Disparidade:
    cad = base.cadastro
    limite_exato = Fraction(str(limite))  # 0.40 -> 2/5, sem erro de ponto flutuante
    tentativas, sem_buscador = _tentativas(base, periodo)
    grupo = sorted(p for p, c in cad.colaboradores.items() if c.funcao == P.FUNCAO_BUSCADOR)

    # 1. Totais de cada área, com todos os buscadores (informação geral e ponto de partida).
    do_grupo = _por_area([t for p in grupo for t in tentativas.get(p, [])])
    taxas_por_area = [TaxaDaArea(area, t, e, _pct(Fraction(e, t))) for area, (t, e) in sorted(do_grupo.items())]

    # 2. Conta de cada buscador: em cada área, a taxa dos colegas = totais da área menos a pessoa.
    contas = {}
    for pessoa in grupo:
        lista = tentativas.get(pessoa, [])
        por_area, esperadas = [], Fraction(0)
        n = encontradas = 0
        for area, (t, e) in sorted(_por_area(lista).items()):
            t_col, e_col = do_grupo[area][0] - t, do_grupo[area][1] - e
            taxa = Fraction(e_col, t_col) if t_col >= minimo_da_area else None
            if taxa is not None:
                n, encontradas, esperadas = n + t, encontradas + e, esperadas + t * taxa
            por_area.append(AreaDaPessoa(
                area=area, tentativas=t, encontradas=e, tentativas_dos_colegas=t_col, encontradas_dos_colegas=e_col,
                taxa_dos_colegas_percentual=_pct(Fraction(e_col, t_col)) if t_col else None,
                esperadas=arredondar(t * taxa, 1) if taxa is not None else None, considerada=taxa is not None,
            ))
        contas[pessoa] = dict(por_area=por_area, n=n, encontradas=encontradas, esperadas=esperadas, fora=len(lista) - n)

    comparaveis = [p for p in grupo if contas[p]["n"] >= minimo_da_pessoa]
    aviso_do_grupo = None
    if len(comparaveis) < minimo_de_pessoas:
        aviso_do_grupo = (f"Só {len(comparaveis)} buscador(es) com pelo menos {minimo_da_pessoa} tentativas "
                          f"no período; são precisos {minimo_de_pessoas} para definir o padrão do grupo.")

    pessoas = []
    for pessoa, c in sorted(cad.colaboradores.items()):
        horas = horas_disponiveis(cad, pessoa, periodo.inicio, periodo.fim)
        todas = tentativas.get(pessoa, [])
        encontradas_total = sum(t.encontrada for t in todas)
        contexto = dict(
            id_colaborador=pessoa, nome=c.nome, funcao=c.funcao, equipe=c.equipe,
            dias_disponiveis=len(dias_disponiveis(cad, pessoa, periodo.inicio, periodo.fim)),
            ausencias=[Ausencia(d, a.tipo) for (p, d), a in sorted(cad.ausencias.items())
                       if p == pessoa and periodo.contem(d)],
            horas_disponiveis=horas,
            encontradas_por_hora_disponivel=(arredondar(Fraction(encontradas_total) / Fraction(horas), 4)
                                             if horas else None),
        )
        if pessoa not in contas:
            motivo = ("Função não informada no cadastro." if not c.funcao else
                      f"Só buscadores são comparados; a função {c.funcao} busca em exceções (regra 4) "
                      "e o tempo de coordenação não é mensurável com a base (ADR-0015).")
            pessoas.append(LinhaDisparidade(
                situacao=FORA, motivo=motivo, tentativas=len(todas), encontradas=encontradas_total,
                esperadas=None, razao=None, desvio_percentual=None, por_area=[], tentativas_fora_da_conta=0,
                **contexto))
            continue

        conta = contas[pessoa]
        razao = conta["encontradas"] / conta["esperadas"] if conta["esperadas"] else None

        if conta["n"] < minimo_da_pessoa:
            # Se parte das tentativas ficou fora da conta, a frase mostra os dois números: a tela
            # do operador mostra o total de buscas ao lado, e um número só pareceria errado.
            contadas = (f"{conta['n'] + conta['fora']} tentativas no período, {conta['n']} em áreas com "
                        f"dados suficientes dos colegas" if conta["fora"] else f"{conta['n']} tentativas no período")
            situacao, motivo = INSUFICIENTE, f"{contadas}; o mínimo para comparar é {minimo_da_pessoa}."
        elif aviso_do_grupo:
            situacao, motivo = INSUFICIENTE, aviso_do_grupo
        elif razao is None:
            situacao, motivo = INSUFICIENTE, ("Os colegas não encontraram nenhum processo nas áreas em que a "
                                              "pessoa buscou: não há padrão para comparar.")
        elif razao <= 1 - limite_exato:
            situacao, motivo = ABAIXO, _motivo(conta, razao, limite_exato, "abaixo")
        elif razao >= 1 + limite_exato:
            situacao, motivo = ACIMA, _motivo(conta, razao, limite_exato, "acima")
        else:
            situacao, motivo = DENTRO, _motivo(conta, razao, limite_exato, None)

        comparada = situacao in (ABAIXO, DENTRO, ACIMA)  # com dados insuficientes, a razão não é exibida
        pessoas.append(LinhaDisparidade(
            situacao=situacao, motivo=motivo, tentativas=conta["n"], encontradas=conta["encontradas"],
            esperadas=arredondar(conta["esperadas"], 1), razao=arredondar(razao, 2) if comparada else None,
            desvio_percentual=arredondar((razao - 1) * 100, 1) if comparada else None,
            por_area=conta["por_area"], tentativas_fora_da_conta=conta["fora"], **contexto))

    return Disparidade(
        periodo=periodo, grupo=P.FUNCAO_BUSCADOR, limite_percentual=_pct(limite_exato),
        minimo_de_tentativas_da_pessoa=minimo_da_pessoa, minimo_de_tentativas_da_area=minimo_da_area,
        minimo_de_pessoas=minimo_de_pessoas, taxas_por_area=taxas_por_area, pessoas=pessoas,
        aviso_do_grupo=aviso_do_grupo, tentativas_sem_buscador=sem_buscador,
    )


def _motivo(conta: dict, razao: Fraction, limite: Fraction, sentido: str | None) -> str:
    """A frase do alerta, com os números para conferir à mão."""
    base = (f"Pela taxa dos colegas nas áreas onde buscou, o esperado eram {_num(conta['esperadas'], 1)} "
            f"processos encontrados; foram {conta['encontradas']} ({_num(razao * 100, 0)}% do esperado).")
    if sentido is None:
        return f"{base} Dentro do limite de {_num(limite * 100, 0)}%."
    return f"{base} Está {_num(limite * 100, 0)}% ou mais {sentido} do padrão dos colegas."


def _num(valor: Fraction, casas: int) -> str:
    """Número no formato brasileiro (vírgula decimal), arredondado de forma escolar."""
    texto = f"{arredondar(valor, casas):.{casas}f}"
    return texto.replace(".", ",")
