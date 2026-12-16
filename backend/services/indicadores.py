"""
indicadores.py: os cálculos das perguntas do desafio (ADR-0015).

Cada função recebe a base tratada (a mesma estrutura que a importação produz, ou que o
repository lê do banco) e um período, e devolve dados prontos para exibir.
Nada aqui conhece o Flask nem o banco: por isso cada cálculo é testado sem eles.

Regras comuns (ADR-0015):
- Entram os lançamentos VÁLIDOS: os descartados ficam de fora; os sinalizados entram.
- Cada lançamento de busca (RED, REC, DEV) dá crédito a DUAS pessoas, em papéis diferentes:
  a que buscou ("buscador") e a que registrou ("responsável").
- A RED inserida pelo tratamento (ADR-0012) conta para quem buscou, porque a busca
  aconteceu, mas não para o responsável, porque ninguém a registrou.
- Semana: de segunda a domingo, numerada a partir do início do período importado.
- Taxas por hora usam as horas DISPONÍVEIS (jornada sem ausências): é assim que o
  contexto de ausências e jornada entra na comparação.

Perguntas e funções:
    1 produção por pessoa, dia, semana e tipo ... producao()
    2 semana 2 x semana 1 ........................ comparar() e evolucao() (semana a semana)
    4 qualidade da base .......................... qualidade()
    5 e 6 jornada registrada e horas por tipo .... jornada()
    7 dias sem lançamento e sem ausência ......... dias_sem_registro()
    8 solicitações atendidas e não atendidas ..... solicitacoes()
A pergunta 3 (fora do padrão do grupo) está em disparidade.py (ADR-0016).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from backend.config import parametros as P
from backend.services.fichas import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA, ResumoFicha, resumir_fichas
from backend.services.horas_de_busca import FECHAMENTOS, horas_por_dia, montar_intervalos
from backend.services.importacao_service import BaseTratada
from backend.services.jornada import dias_disponiveis, horas_disponiveis, numero_da_semana, segunda_feira
from backend.services.tratamento import LancamentoTratado, Periodo

BUSCADOR, RESPONSAVEL = "buscador", "responsavel"
SEM_BUSCA = "sem_busca_registrada"  # parte da jornada sem nenhuma busca registrada (pergunta 6)


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------
def arredondar(valor: Fraction | float | int, casas: int) -> float:
    """
    Arredondamento "escolar": o 5 sobe (6,25 -> 6,3). O round() do Python arredonda os
    empates para o número par (6,25 -> 6,2), o que confundiria quem confere à mão.
    O valor é convertido em fração exata antes, para não herdar erros de ponto flutuante.
    """
    exato = Fraction(valor)
    decimal = Decimal(exato.numerator) / Decimal(exato.denominator)
    return float(decimal.quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP))


def _taxa(quantidade: int, horas: float | None) -> float | None:
    """Quantidade por hora disponível (4 casas); não calculável sem horas."""
    return arredondar(Fraction(quantidade) / Fraction(horas), 4) if horas else None


def _horas(minutos: Fraction) -> float:
    return arredondar(minutos / 60, 2)


def _percentual(parte: int, total: int) -> float | None:
    return arredondar(Fraction(parte, total) * 100, 1) if total else None


def atividade_de(l: LancamentoTratado) -> str:
    """Tipo de atividade para exibição. O REC é separado pelo resultado da conferência."""
    if l.codigo != P.REC:
        return l.codigo
    if l.resultado in (P.CONFORME, P.DIVERGENTE):
        return f"{P.REC} {l.resultado}"
    return f"{P.REC} sem resultado"


def creditos(l: LancamentoTratado) -> list[tuple[str, str]]:
    """Quem recebe crédito por um lançamento válido, e em qual papel."""
    pares = []
    if l.codigo in P.ETAPAS_DE_BUSCA and l.buscador_creditado:
        pares.append((l.buscador_creditado, BUSCADOR))
    if l.responsavel_creditado and not l.gerado:
        pares.append((l.responsavel_creditado, RESPONSAVEL))
    return pares


def _ordem(base: BaseTratada, atividade: str) -> tuple:
    """Ordena as atividades pela posição no fluxo (ordem_etapa do cadastro)."""
    tipo = base.cadastro.tipos.get(atividade.split()[0])
    return (tipo.ordem_etapa if tipo and tipo.ordem_etapa is not None else 99, atividade)


# ---------------------------------------------------------------------------
# Pergunta 1: produção por pessoa, dia, semana e tipo de atividade
# ---------------------------------------------------------------------------
@dataclass
class LinhaProducao:
    id_colaborador: str
    nome: str | None
    funcao: str | None
    equipe: str | None
    papel: str                      # buscador | responsavel
    atividade: str                  # DIS, RED, REC conforme, REC divergente, DEV, ENC, COM, PER
    por_dia: dict[date, int]
    por_semana: dict[int, int]
    total: int
    horas_disponiveis: float | None
    por_hora_disponivel: float | None


def _contar(base: BaseTratada, periodo: Periodo, atividade: str | None) -> dict[tuple[str, str, str], Counter]:
    contagem: dict[tuple[str, str, str], Counter] = defaultdict(Counter)
    for l in base.tratamento.validos():
        if not periodo.contem(l.data) or (atividade and l.codigo != atividade):
            continue
        for pessoa, papel in creditos(l):
            contagem[(pessoa, papel, atividade_de(l))][l.data] += 1
    return contagem


def producao(base: BaseTratada, periodo: Periodo, atividade: str | None = None) -> list[LinhaProducao]:
    linhas = []
    for (pessoa, papel, tipo), por_dia in _contar(base, periodo, atividade).items():
        c = base.cadastro.colaboradores[pessoa]
        por_semana = Counter()
        for dia, n in por_dia.items():
            por_semana[numero_da_semana(dia, base.periodo.inicio)] += n
        total = sum(por_dia.values())
        horas = horas_disponiveis(base.cadastro, pessoa, periodo.inicio, periodo.fim)
        linhas.append(LinhaProducao(pessoa, c.nome, c.funcao, c.equipe, papel, tipo,
                                    dict(sorted(por_dia.items())), dict(sorted(por_semana.items())),
                                    total, horas, _taxa(total, horas)))
    return sorted(linhas, key=lambda x: (x.id_colaborador, x.papel, _ordem(base, x.atividade)))


# ---------------------------------------------------------------------------
# Pergunta 2: comparação entre dois períodos (por padrão, semana 1 x semana 2)
# ---------------------------------------------------------------------------
@dataclass
class LinhaComparacao:
    grupo: str                      # id do colaborador, ou a função (nos totais por função)
    nome: str | None
    funcao: str | None
    papel: str
    atividade: str
    quantidade_referencia: int
    quantidade_comparada: int
    diferenca: int
    horas_referencia: float | None
    horas_comparada: float | None
    taxa_referencia: float | None   # quantidade por hora disponível
    taxa_comparada: float | None
    variacao_percentual: float | None  # da taxa; None se a referência é zero ou não calculável


@dataclass
class Comparacao:
    referencia: Periodo
    comparado: Periodo
    por_pessoa: list[LinhaComparacao]
    por_funcao: list[LinhaComparacao]


def _variacao(q_ref: int, h_ref: float | None, q_comp: int, h_comp: float | None) -> float | None:
    """Variação % da taxa por hora, calculada com os valores exatos (sem arredondar as taxas antes)."""
    if not q_ref or not h_ref or not h_comp:
        return None
    taxa_ref, taxa_comp = Fraction(q_ref) / Fraction(h_ref), Fraction(q_comp) / Fraction(h_comp)
    return arredondar((taxa_comp - taxa_ref) / taxa_ref * 100, 1)


def _linha_comparacao(grupo, nome, funcao, papel, tipo, q_ref, q_comp, h_ref, h_comp) -> LinhaComparacao:
    return LinhaComparacao(grupo, nome, funcao, papel, tipo, q_ref, q_comp, q_comp - q_ref, h_ref, h_comp,
                           _taxa(q_ref, h_ref), _taxa(q_comp, h_comp), _variacao(q_ref, h_ref, q_comp, h_comp))


def comparar(base: BaseTratada, referencia: Periodo, comparado: Periodo, atividade: str | None = None) -> Comparacao:
    cad = base.cadastro
    ref = {k: sum(v.values()) for k, v in _contar(base, referencia, atividade).items()}
    comp = {k: sum(v.values()) for k, v in _contar(base, comparado, atividade).items()}

    def horas(pessoa, periodo):
        return horas_disponiveis(cad, pessoa, periodo.inicio, periodo.fim)

    por_pessoa = []
    for chave in sorted(set(ref) | set(comp)):
        pessoa, papel, tipo = chave
        c = cad.colaboradores[pessoa]
        por_pessoa.append(_linha_comparacao(pessoa, c.nome, c.funcao, papel, tipo, ref.get(chave, 0),
                                            comp.get(chave, 0), horas(pessoa, referencia), horas(pessoa, comparado)))

    # Totais por função: soma das quantidades e das horas de TODAS as pessoas da função.
    membros = defaultdict(list)
    for pessoa, c in cad.colaboradores.items():
        membros[c.funcao].append(pessoa)
    grupos = defaultdict(lambda: [0, 0])
    for linha in por_pessoa:
        soma = grupos[(linha.funcao, linha.papel, linha.atividade)]
        soma[0] += linha.quantidade_referencia
        soma[1] += linha.quantidade_comparada
    por_funcao = []
    for (funcao, papel, tipo), (q_ref, q_comp) in grupos.items():
        horas_ref = [horas(p, referencia) for p in membros[funcao]]
        horas_comp = [horas(p, comparado) for p in membros[funcao]]
        h_ref = None if None in horas_ref else sum(horas_ref)
        h_comp = None if None in horas_comp else sum(horas_comp)
        rotulo = funcao or "Função não informada"
        por_funcao.append(_linha_comparacao(rotulo, None, funcao, papel, tipo, q_ref, q_comp, h_ref, h_comp))

    ordem = lambda x: (x.grupo, x.papel, _ordem(base, x.atividade))  # noqa: E731
    return Comparacao(referencia, comparado, sorted(por_pessoa, key=ordem), sorted(por_funcao, key=ordem))


# ---------------------------------------------------------------------------
# Pergunta 4: qualidade da base e o que foi feito
# ---------------------------------------------------------------------------
@dataclass
class RegraAplicada:
    regra: str
    acao: str
    ocorrencias: int
    e_problema: bool  # False para situações válidas (parametros.ACOES_SEM_PROBLEMA)


@dataclass
class Qualidade:
    linhas_do_arquivo: int
    linhas_com_problema: int
    percentual_com_problema: float | None
    descartadas: int                 # cada linha com problema cai em UMA destas três
    sinalizadas: int
    corrigidas: int                  # só correções de formato
    registros_inseridos: int         # gerados pelo tratamento (ADR-0012)
    linhas_so_com_situacao_valida: int
    por_regra: list[RegraAplicada]
    avisos_do_cadastro: list[str]


def qualidade(base: BaseTratada) -> Qualidade:
    """Vale para a base inteira: os problemas são da importação, não de um período."""
    lancamentos = base.tratamento.lancamentos
    do_arquivo = [l for l in lancamentos if not l.gerado]
    com_problema = [l for l in do_arquivo if any(o.acao not in P.ACOES_SEM_PROBLEMA for o in l.ocorrencias)]
    descartadas = sum(l.descartado for l in com_problema)
    sinalizadas = sum(l.sinalizado for l in com_problema)
    contagem = Counter((o.regra, o.acao) for l in lancamentos for o in l.ocorrencias)
    return Qualidade(
        linhas_do_arquivo=len(do_arquivo),
        linhas_com_problema=len(com_problema),
        percentual_com_problema=_percentual(len(com_problema), len(do_arquivo)),
        descartadas=descartadas,
        sinalizadas=sinalizadas,
        corrigidas=len(com_problema) - descartadas - sinalizadas,
        registros_inseridos=sum(l.gerado for l in lancamentos),
        linhas_so_com_situacao_valida=sum(1 for l in do_arquivo if l.ocorrencias
                                          and all(o.acao in P.ACOES_SEM_PROBLEMA for o in l.ocorrencias)),
        por_regra=[RegraAplicada(regra, acao, n, acao not in P.ACOES_SEM_PROBLEMA)
                   for (regra, acao), n in sorted(contagem.items())],
        avisos_do_cadastro=list(base.cadastro.avisos),
    )


# ---------------------------------------------------------------------------
# Perguntas 5 e 6: jornada registrada em busca, e distribuição das horas
# ---------------------------------------------------------------------------
@dataclass
class JornadaPessoa:
    id_colaborador: str
    nome: str | None
    funcao: str | None
    equipe: str | None
    dias_disponiveis: int
    horas_disponiveis: float | None
    horas_em_busca: float | None              # None: expediente desconhecido
    percentual_em_busca: float | None
    horas_por_fechamento: dict[str, float] | None
    horas_sem_busca: float | None
    distribuicao_percentual: dict[str, float] | None  # fechamentos + sem busca = 100% da jornada
    buscas_indeterminadas: int


@dataclass
class TotalJornada:
    grupo: str                                # a função, ou "Equipe inteira"
    pessoas: int
    pessoas_sem_calculo: int                  # sem jornada ou expediente no cadastro (ficam fora das somas)
    horas_disponiveis: float
    horas_em_busca: float
    percentual_em_busca: float | None
    horas_por_fechamento: dict[str, float]
    horas_sem_busca: float | None
    distribuicao_percentual: dict[str, float] | None
    buscas_indeterminadas: int


@dataclass
class Jornada:
    periodo: Periodo
    por_pessoa: list[JornadaPessoa]
    por_funcao: list[TotalJornada]
    equipe: TotalJornada


@dataclass
class _Minutos:
    """Valores de uma pessoa ou grupo em MINUTOS exatos. Só são arredondados na saída."""

    disponivel: Fraction | None
    em_busca: Fraction | None
    partes: dict[str, Fraction] | None

    @property
    def calculavel(self) -> bool:
        return self.disponivel is not None and self.em_busca is not None


def _pct(parte: Fraction, total: Fraction) -> float | None:
    return arredondar(parte / total * 100, 1) if total else None


def _saida(m: _Minutos) -> dict:
    """Converte os minutos exatos nos campos exibidos (horas com 2 casas, percentuais com 1)."""
    saida = {
        "horas_disponiveis": _horas(m.disponivel) if m.disponivel is not None else None,
        "horas_em_busca": _horas(m.em_busca) if m.em_busca is not None else None,
        "horas_por_fechamento": {f: _horas(v) for f, v in m.partes.items()} if m.partes is not None else None,
        "percentual_em_busca": None, "horas_sem_busca": None, "distribuicao_percentual": None,
    }
    if m.calculavel:
        sem_busca = m.disponivel - m.em_busca
        saida["percentual_em_busca"] = _pct(m.em_busca, m.disponivel)
        saida["horas_sem_busca"] = _horas(sem_busca)
        if m.disponivel:
            saida["distribuicao_percentual"] = {**{f: _pct(v, m.disponivel) for f, v in m.partes.items()},
                                                SEM_BUSCA: _pct(sem_busca, m.disponivel)}
    return saida


def _total(grupo: str, pessoas: list[tuple[JornadaPessoa, _Minutos]]) -> TotalJornada:
    """Soma os minutos exatos das pessoas com dados completos; as demais são contadas à parte."""
    calculaveis = [m for _, m in pessoas if m.calculavel]
    soma = _Minutos(
        disponivel=sum((m.disponivel for m in calculaveis), Fraction(0)),
        em_busca=sum((m.em_busca for m in calculaveis), Fraction(0)),
        partes={f: sum((m.partes[f] for m in calculaveis), Fraction(0)) for f in FECHAMENTOS},
    )
    return TotalJornada(grupo=grupo, pessoas=len(pessoas), pessoas_sem_calculo=len(pessoas) - len(calculaveis),
                        buscas_indeterminadas=sum(p.buscas_indeterminadas for p, _ in pessoas), **_saida(soma))


def jornada(base: BaseTratada, periodo: Periodo) -> Jornada:
    cad = base.cadastro
    validos = [l for l in base.tratamento.validos() if periodo.contem(l.data)]
    intervalos, indeterminadas = montar_intervalos(validos)
    por_dia = horas_por_dia(intervalos, cad)
    indeterminadas_por_pessoa = Counter(i.id_colaborador for i in indeterminadas)

    pessoas = []  # (resultado exibido, minutos exatos)
    for pessoa, c in sorted(cad.colaboradores.items()):
        horas = horas_disponiveis(cad, pessoa, periodo.inicio, periodo.fim)
        minutos = _Minutos(Fraction(horas) * 60 if horas is not None else None, None, None)
        if c.horario_inicio is not None:  # sem expediente conhecido, as horas não são calculáveis
            dias_da_pessoa = [h for (p, _), h in por_dia.items() if p == pessoa]
            minutos.em_busca = sum((h.em_busca for h in dias_da_pessoa), Fraction(0))
            minutos.partes = {f: sum((h.por_fechamento[f] for h in dias_da_pessoa), Fraction(0)) for f in FECHAMENTOS}
        resultado = JornadaPessoa(
            id_colaborador=pessoa, nome=c.nome, funcao=c.funcao, equipe=c.equipe,
            dias_disponiveis=len(dias_disponiveis(cad, pessoa, periodo.inicio, periodo.fim)),
            buscas_indeterminadas=indeterminadas_por_pessoa[pessoa], **_saida(minutos),
        )
        pessoas.append((resultado, minutos))

    funcoes = defaultdict(list)
    for par in pessoas:
        funcoes[par[0].funcao or "Função não informada"].append(par)
    return Jornada(periodo, [p for p, _ in pessoas], [_total(f, ps) for f, ps in sorted(funcoes.items())],
                   _total("Equipe inteira", pessoas))


# ---------------------------------------------------------------------------
# Pergunta 7: dias úteis sem nenhum lançamento e sem ausência que explique
# ---------------------------------------------------------------------------
@dataclass
class DiaSemRegistro:
    data: date
    id_colaborador: str
    nome: str | None
    funcao: str | None
    equipe: str | None


def dias_sem_registro(base: BaseTratada, periodo: Periodo) -> list[DiaSemRegistro]:
    """Dia útil, com a pessoa já na equipe, sem ausência e sem nenhum lançamento válido (nos dois papéis)."""
    com_registro = {(pessoa, l.data) for l in base.tratamento.validos() for pessoa, _ in creditos(l)}
    resultado = []
    for pessoa, c in base.cadastro.colaboradores.items():
        for dia in dias_disponiveis(base.cadastro, pessoa, periodo.inicio, periodo.fim):
            if (pessoa, dia) not in com_registro:
                resultado.append(DiaSemRegistro(dia, pessoa, c.nome, c.funcao, c.equipe))
    return sorted(resultado, key=lambda x: (x.data, x.id_colaborador))


# ---------------------------------------------------------------------------
# Pergunta 8: solicitações atendidas e não atendidas (e o tempo de busca, ADR-0010)
# ---------------------------------------------------------------------------
@dataclass
class Solicitacoes:
    periodo: Periodo
    data_de_corte: datetime            # fim do período: a situação é calculada neste momento
    atendidas: int                     # encontradas no período (REC conforme, regra 7)
    atendidas_comunicadas: int         # das atendidas, quantas já têm COM
    nao_atendidas: int                 # registradas como não localizadas (PER) no período
    em_aberto: int                     # sem REC conforme nem PER até o fim do período
    tempo_medio_encontradas_h: float | None
    encontradas_com_tempo: int         # as demais têm tempo indeterminado (REC sem hora)
    tempo_medio_com_em_aberto_h: float | None  # em aberto contadas até o corte, como mínimo
    em_aberto_com_tempo: int
    fichas: list[ResumoFicha]


def _media_em_horas(intervalos: list[tuple[datetime, datetime]]) -> float | None:
    """Média exata das durações (calculada das datas, e não de valores já arredondados)."""
    if not intervalos:
        return None
    segundos = sum(int((fim - inicio).total_seconds()) for inicio, fim in intervalos)
    return arredondar(Fraction(segundos, 3600 * len(intervalos)), 2)


def solicitacoes(base: BaseTratada, periodo: Periodo) -> Solicitacoes:
    """
    A situação de cada ficha é calculada no FIM do período escolhido (modelo de dados,
    decisão 5): só entram lançamentos até essa data. Fichas encontradas ou dadas como não
    localizadas antes do início do período já tinham sido resolvidas e não entram.
    """
    ate_o_fim = [l for l in base.tratamento.lancamentos if l.data is not None and l.data <= periodo.fim]
    existentes = {l.id_ficha for l in ate_o_fim if not l.descartado}
    resumos = resumir_fichas(ate_o_fim, {f: base.tratamento.prioridades[f] for f in existentes}, periodo)

    primeira_per: dict[str, date] = {}
    for l in ate_o_fim:
        if not l.descartado and l.codigo == P.PER:
            primeira_per[l.id_ficha] = min(primeira_per.get(l.id_ficha, l.data), l.data)

    atendidas = [r for r in resumos.values() if r.situacao == ENCONTRADA and r.data_achado >= periodo.inicio]
    nao_atendidas = [r for r in resumos.values()
                     if r.situacao == NAO_LOCALIZADA and primeira_per[r.id_ficha] >= periodo.inicio]
    em_aberto = [r for r in resumos.values() if r.situacao == EM_ABERTO]

    # Tempo exato de cada ficha: da 1ª RED ao REC conforme (encontradas) ou ao corte (em aberto, ADR-0010).
    tempos_encontradas = [(r.inicio_busca, datetime.combine(r.data_achado, r.hora_achado))
                          for r in atendidas if r.tempo_busca_h is not None]
    tempos_em_aberto = [(r.inicio_busca, periodo.corte) for r in em_aberto if r.tempo_ate_corte_h is not None]
    return Solicitacoes(
        periodo=periodo,
        data_de_corte=periodo.corte,
        atendidas=len(atendidas),
        atendidas_comunicadas=sum(r.comunicada for r in atendidas),
        nao_atendidas=len(nao_atendidas),
        em_aberto=len(em_aberto),
        tempo_medio_encontradas_h=_media_em_horas(tempos_encontradas),
        encontradas_com_tempo=len(tempos_encontradas),
        tempo_medio_com_em_aberto_h=_media_em_horas(tempos_encontradas + tempos_em_aberto),
        em_aberto_com_tempo=len(tempos_em_aberto),
        fichas=sorted(atendidas + nao_atendidas + em_aberto, key=lambda r: r.id_ficha),
    )


def semanas_padrao(periodo: Periodo) -> tuple[Periodo, Periodo] | None:
    """
    Semana 1 e semana 2 do período (segunda a domingo), usadas quando a comparação
    não informa os períodos. None se o período tem uma semana só.
    """
    fim_1 = min(segunda_feira(periodo.inicio) + timedelta(days=6), periodo.fim)
    inicio_2 = fim_1 + timedelta(days=1)
    if inicio_2 > periodo.fim:
        return None
    return Periodo(periodo.inicio, fim_1), Periodo(inicio_2, min(inicio_2 + timedelta(days=6), periodo.fim))


def semanas_do_periodo(periodo: Periodo) -> list[Periodo]:
    """
    As semanas (segunda a domingo) do período, cortadas nas pontas: um período que começa
    numa quarta tem a semana 1 de quarta a domingo.
    """
    semanas, inicio = [], periodo.inicio
    while inicio <= periodo.fim:
        fim = min(segunda_feira(inicio) + timedelta(days=6), periodo.fim)
        semanas.append(Periodo(inicio, fim))
        inicio = fim + timedelta(days=1)
    return semanas


@dataclass
class Evolucao:
    periodo: Periodo
    semanas: list[Periodo]
    comparacoes: list[Comparacao]   # semana 1 x 2, semana 2 x 3...; vazia se há uma semana só


def evolucao(base: BaseTratada, periodo: Periodo, atividade: str | None = None) -> Evolucao:
    """
    Evolução semana a semana (pergunta 2, ADR-0019): cada semana do período é comparada com a
    anterior, com a mesma conta de comparar(). Com as duas semanas da base, é a semana 2 x semana 1.
    """
    semanas = semanas_do_periodo(periodo)
    return Evolucao(periodo, semanas, [comparar(base, anterior, semana, atividade)
                                       for anterior, semana in zip(semanas, semanas[1:])])