"""
telas.py: o que as telas de acompanhamento mostram (ADR-0021). Sem Flask e sem banco.

Recebe os números já calculados (acompanhamento.py e consulta_de_fichas.py) e devolve cada
tela pronta para a página: os textos escritos com os números simplificados (formatacao.py)
e os gráficos já desenhados (graficos.py). A página só arruma as peças.

- tela_de_produtividade(): Acompanhar produtividade, a página inicial, com cinco cartões que
  respondem, cada um, a uma pergunta de quem chefia o núcleo;
- lista_de_operadores() e tela_do_operador(): Operadores (só os nomes; depois, uma pessoa);
- tela_de_fichas() e tela_do_dia(): Fichas, no fim da base ou num dia escolhido, com as
  tentativas de cada ficha e os alertas do dia (ADR-0023);
- sino(): os alertas do sino, no topo de todas as telas: os de fichas (ADR-0023) e os de
  produtividade (ADR-0022).

Nada aqui julga o desempenho de ninguém: a comparação com os colegas (pergunta 3) só aparece
para quem pode vê-la, com o motivo e o aviso da ADR-0016.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from backend.config import parametros as P
from backend.services import formatacao as F
from backend.services import graficos as G
from backend.services.acompanhamento import Operador, Produtividade, ResumoPessoa
from backend.services.alertas import ATENCAO, INFORMATIVO, URGENTE, AlertaDeFicha, resultado_por_extenso
from backend.services.consulta_de_fichas import (ENCONTRADAS, NAO_ENCONTRADAS, NO_LIMITE, PENDENTES, FichaNaTela,
                                                 FichaNoDia, ResumoDoDia, na_aba)
from backend.services.disparidade import ABAIXO, ACIMA, DENTRO, Disparidade, LinhaDisparidade
from backend.services.percurso import POR_TENTATIVAS

AZUL, LARANJA = "s-azul", "s-laranja"      # as duas cores das séries (CSS), sempre nesta ordem
SEM_EQUIPE = "Equipe não informada"


@dataclass(frozen=True)
class Destaque:
    """Um número pequeno com rótulo: os "mini cartões" embaixo de um gráfico."""
    rotulo: str
    valor: str
    detalhe: str = ""


@dataclass(frozen=True)
class Medidor:
    """Uma barra horizontal com o texto ao lado."""
    rotulo: str
    valor: str
    largura: int                 # 0 a 100: a classe w-N do CSS
    detalhe: str = ""
    dica: str = ""


@dataclass(frozen=True)
class Parte:
    classe: str
    largura: int                 # 0 a 100, dentro da barra
    texto: str                   # para o leitor de tela


@dataclass(frozen=True)
class BarraDaPessoa:
    id_colaborador: str
    nome: str
    funcao: str
    encontradas: str
    buscas: str
    por_dia: str
    largura: int                 # da barra inteira, em relação a quem mais buscou
    partes: list[Parte]
    dica: str


@dataclass(frozen=True)
class GrupoDePessoas:
    nome: str
    resumo: str
    pessoas: list[BarraDaPessoa]


@dataclass(frozen=True)
class Alerta:
    id_colaborador: str
    nome: str
    situacao: str                # "abaixo" ou "acima"


def _nome(id_colaborador: str, nome: str | None) -> str:
    return nome or id_colaborador


def iniciais(nome: str) -> str:
    """As letras do avatar: "Carla Mendes" -> "CM"; um id ("C05") fica como está."""
    partes = nome.split()
    if len(partes) == 1:
        return partes[0][:3].upper()
    return (partes[0][0] + partes[-1][0]).upper()


def _variacao(atual: int, anterior: int) -> str:
    """'11% a mais', '5% a menos', 'o mesmo número'."""
    if atual == anterior:
        return "o mesmo número"
    if not anterior:
        return "antes, nenhuma"
    texto = F.porcento(abs(atual - anterior), anterior)
    return f"{texto} a mais" if atual > anterior else f"{texto} a menos"


# --- Acompanhar produtividade ------------------------------------------------------

@dataclass
class CartaoEncontradas:
    numero: str
    complemento: str
    grafico: G.GraficoDeColunas
    destaques: list[Destaque]


@dataclass
class CartaoEmBusca:
    numero: str
    complemento: str
    frases: list[str]
    pulso: G.Linha | None
    pulso_tabela: list[tuple[str, str]]
    urgentes: str | None          # "2 de 7"; None: nenhuma urgente no período
    urgentes_largura: int
    urgentes_texto: str


@dataclass
class CartaoBuscas:
    numero: str | None            # "59%", na 1ª busca; None: nenhuma ficha encontrada no período
    complemento: str
    por_buscas: list[Medidor]


@dataclass
class CartaoAreas:
    areas: list[Medidor]
    notas: list[str]


@dataclass
class PadraoDosColegas:
    texto: str
    alertas: list[Alerta]


@dataclass
class CartaoPessoas:
    grupos: list[GrupoDePessoas]
    notas: list[str]
    jornada: str | None
    padrao: PadraoDosColegas | None   # None: o perfil não vê a comparação (ADR-0018)


@dataclass
class TelaProdutividade:
    periodo: str
    dias_uteis: str
    encontradas: CartaoEncontradas
    em_busca: CartaoEmBusca
    buscas: CartaoBuscas
    areas: CartaoAreas
    pessoas: CartaoPessoas


def _cartao_encontradas(p: Produtividade) -> CartaoEncontradas:
    contexto = [not d.no_periodo for d in p.dias]
    sufixo = [" (antes do período)" if c else "" for c in contexto]
    grafico = G.colunas(
        "Fichas encontradas por dia", [F.data_curta(d.dia) for d in p.dias],
        [G.Serie("Encontradas", AZUL, [d.encontradas for d in p.dias])],
        apagadas=contexto,
        dicas=[f"{F.dia_da_semana(d.dia)}{s}: {F.plural(d.encontradas, 'encontrada', 'encontradas')} "
               f"em {F.plural(d.buscas, 'busca', 'buscas')}" for d, s in zip(p.dias, sufixo)],
        rotulos_da_tabela=[F.dia_da_semana(d.dia) + s for d, s in zip(p.dias, sufixo)],
        nota="As colunas mais claras são dos dias anteriores ao período, para comparar." if any(contexto) else None,
    )
    grafico.cabecalho.append("Buscas")
    for linha, d in zip(grafico.linhas, p.dias):
        linha.append(F.inteiro(d.buscas))

    destaques = []
    no_periodo = [d for d in p.dias if d.no_periodo]
    if p.dias_uteis >= 2:
        melhor = max(no_periodo, key=lambda d: d.encontradas)
        destaques.append(Destaque("Melhor dia", F.inteiro(melhor.encontradas), F.dia_da_semana(melhor.dia)))
        destaques.append(Destaque("Média por dia útil", F.decimal_curto(Fraction(p.encontradas, p.dias_uteis)),
                                  f"em {p.dias_uteis} dias úteis"))
    else:
        antes = [d for d in p.dias if not d.no_periodo]
        if antes:
            destaques.append(Destaque("Média dos dias anteriores",
                                      F.decimal_curto(Fraction(sum(d.encontradas for d in antes), len(antes))),
                                      f"nos {len(antes)} dias úteis antes"))
    if len(p.semanas) >= 2:
        (_, anterior), (_, atual) = p.semanas[-2], p.semanas[-1]
        destaques.append(Destaque("Última semana", F.inteiro(atual),
                                  f"{F.inteiro(anterior)} na anterior ({_variacao(atual, anterior)})"))
    return CartaoEncontradas(F.inteiro(p.encontradas),
                             "ficha encontrada no período" if p.encontradas == 1 else "fichas encontradas no período",
                             grafico, destaques)


def _cartao_em_busca(p: Produtividade) -> CartaoEmBusca:
    n = len(p.em_busca)
    frases = []
    antiga = next((f for f in p.em_busca if f.inicio_busca), None)
    if antiga:
        frases.append(f"A mais antiga é a {antiga.id_ficha}, em busca desde "
                      f"{F.data_curta(antiga.inicio_busca.date())} às {antiga.inicio_busca:%H:%M}.")
    if p.nao_localizadas:
        frases.append(f"{F.plural(p.nao_localizadas, 'ficha foi dada', 'fichas foram dadas')} como não "
                      f"localizada{'s' if p.nao_localizadas > 1 else ''} no período.")
    valores = [d.em_busca for d in p.dias]
    rotulos = [F.dia_da_semana(d.dia) + ("" if d.no_periodo else " (antes do período)") for d in p.dias]
    pulso = G.linha(valores, [f"{r}: {F.inteiro(v)} em busca" for r, v in zip(rotulos, valores)])
    return CartaoEmBusca(
        numero=F.inteiro(n),
        complemento=(f"{'ficha continuava' if n == 1 else 'fichas continuavam'} em busca no fim de "
                     f"{p.periodo.fim:%d/%m/%Y}"),
        frases=frases, pulso=pulso, pulso_tabela=[(r, F.inteiro(v)) for r, v in zip(rotulos, valores)],
        urgentes=f"{F.inteiro(p.urgentes_em_busca)} de {F.inteiro(p.urgentes)}" if p.urgentes else None,
        urgentes_largura=G.percentual(p.urgentes_em_busca, p.urgentes),
        urgentes_texto="urgente ainda em busca" if p.urgentes_em_busca == 1 else "urgentes ainda em busca",
    )


def _cartao_buscas(p: Produtividade) -> CartaoBuscas:
    """Em qual busca (dia de busca, regra 5) as fichas foram encontradas. O tempo médio até
    encontrar saiu do painel (ADR-0022) e continua no relatório, em Solicitações atendidas."""
    total = sum(p.encontradas_por_buscas.values())
    maior = max(p.encontradas_por_buscas.values(), default=0)
    ultima = max(p.encontradas_por_buscas, default=1)
    medidores = []
    for n, qtd in p.encontradas_por_buscas.items():
        rotulo = f"Na {n}ª busca" + (" ou depois" if n == ultima and n > 1 else "")
        medidores.append(Medidor(rotulo, F.inteiro(qtd), G.percentual(qtd, maior), F.porcento(qtd, total, "—"),
                                 f"{F.plural(qtd, 'ficha encontrada', 'fichas encontradas')} "
                                 f"{rotulo.lower()} ({F.porcento(qtd, total, '0%')})"))
    if not total:
        return CartaoBuscas(None, "", [])
    return CartaoBuscas(F.porcento(p.encontradas_por_buscas.get(1, 0), total),
                        "das fichas foram encontradas já na 1ª busca", medidores)


def _cartao_areas(p: Produtividade) -> CartaoAreas:
    medidores = []
    for a in p.areas:
        detalhe = f"{F.inteiro(a.encontradas)} de {F.plural(a.buscas, 'busca', 'buscas')}"
        if a.em_busca:
            detalhe += f" · {F.plural(a.em_busca, 'ficha ainda em busca', 'fichas ainda em busca')}"
        medidores.append(Medidor(a.area, F.porcento(a.encontradas, a.buscas, "sem buscas"),
                                 G.percentual(a.encontradas, a.buscas), detalhe,
                                 f"{a.area}: {F.inteiro(a.encontradas)} de {F.plural(a.buscas, 'busca', 'buscas')} "
                                 f"encontraram a ficha"))
    notas = []
    sem_area = p.buscas - sum(a.buscas for a in p.areas)
    if sem_area > 0:
        notas.append(f"{F.plural(sem_area, 'busca', 'buscas')} sem área informada "
                     f"{'ficou' if sem_area == 1 else 'ficaram'} fora desta conta.")
    return CartaoAreas(medidores, notas)


def _barra_da_pessoa(r: ResumoPessoa, maior: int) -> BarraDaPessoa:
    nome = _nome(r.id_colaborador, r.nome)
    nao = r.buscas - r.encontradas
    larguras = G.partes_inteiras([r.encontradas, nao])
    partes = [Parte(classe, largura, texto) for classe, largura, texto, qtd in (
        (AZUL, larguras[0], f"{F.inteiro(r.encontradas)} encontraram a ficha", r.encontradas),
        (LARANJA, larguras[1], f"{F.inteiro(nao)} não encontraram", nao)) if qtd]
    por_dia = f"{F.decimal_curto(r.buscas_por_dia)} por dia" if r.buscas_por_dia is not None else ""
    return BarraDaPessoa(
        id_colaborador=r.id_colaborador, nome=nome, funcao=r.funcao or "função não informada",
        encontradas=F.inteiro(r.encontradas), buscas=F.inteiro(r.buscas), por_dia=por_dia,
        largura=G.percentual(r.buscas, maior), partes=partes,
        dica=(f"{nome}: {F.plural(r.buscas, 'busca', 'buscas')}, {F.inteiro(r.encontradas)} encontraram a ficha"
              + (f" · {por_dia} disponível" if por_dia else "")),
    )


def _padrao(d: Disparidade, nomes: dict[str, str]) -> PadraoDosColegas:
    if d.aviso_do_grupo:
        return PadraoDosColegas("Poucos dados no período para comparar cada pessoa com os colegas.", [])
    alertas = [Alerta(s.id_colaborador, nomes.get(s.id_colaborador, s.id_colaborador),
                      "abaixo" if s.situacao == ABAIXO else "acima") for s in d.sinalizadas]
    if not alertas:
        return PadraoDosColegas("Ninguém fora do padrão dos colegas no período.", [])
    return PadraoDosColegas("Fora do padrão dos colegas:", alertas)


def _cartao_pessoas(p: Produtividade, disparidade: Disparidade | None) -> CartaoPessoas:
    buscaram = [r for r in p.pessoas if r.buscas]
    maior = max((r.buscas for r in buscaram), default=0)
    por_equipe: dict[str, list[ResumoPessoa]] = defaultdict(list)
    for r in buscaram:
        por_equipe[r.equipe or SEM_EQUIPE].append(r)
    grupos = []
    for equipe in sorted(por_equipe):
        rs = sorted(por_equipe[equipe], key=lambda r: _nome(r.id_colaborador, r.nome).casefold())
        buscas, achadas = sum(r.buscas for r in rs), sum(r.encontradas for r in rs)
        grupos.append(GrupoDePessoas(equipe, f"{F.plural(buscas, 'busca', 'buscas')} · "
                                             f"{F.plural(achadas, 'encontrada', 'encontradas')}",
                                     [_barra_da_pessoa(r, maior) for r in rs]))
    notas = []
    sem_buscas = [r for r in p.pessoas if not r.buscas]
    if sem_buscas:
        notas.append("Sem buscas no período: " + ", ".join(
            f"{_nome(r.id_colaborador, r.nome)} ({r.funcao or 'função não informada'})" for r in sem_buscas) + ".")
    sem_registro = [r for r in p.pessoas if r.dias_sem_registro]
    if sem_registro:
        notas.append("Dia útil sem nenhum registro: " + ", ".join(
            f"{_nome(r.id_colaborador, r.nome)} ({F.plural(r.dias_sem_registro, 'dia', 'dias')})"
            for r in sem_registro) + ".")
    if p.buscas_sem_buscador:
        notas.append(f"{F.plural(p.buscas_sem_buscador, 'busca', 'buscas')} sem buscador identificado "
                     f"{'ficou' if p.buscas_sem_buscador == 1 else 'ficaram'} fora das barras.")
    jornada = (f"{F.percentual_inteiro(p.jornada.percentual_em_busca)} da jornada da equipe com pelo menos uma "
               f"ficha em busca." if p.jornada.percentual_em_busca is not None else None)
    nomes = {r.id_colaborador: _nome(r.id_colaborador, r.nome) for r in p.pessoas}
    return CartaoPessoas(grupos, notas, jornada, _padrao(disparidade, nomes) if disparidade else None)


def tela_de_produtividade(p: Produtividade, disparidade: Disparidade | None) -> TelaProdutividade:
    """disparidade: a comparação com os colegas no mesmo período, ou None (o perfil não a vê)."""
    return TelaProdutividade(
        periodo=f"{p.periodo.inicio:%d/%m/%Y} a {p.periodo.fim:%d/%m/%Y}",
        dias_uteis=F.plural(p.dias_uteis, "dia útil", "dias úteis"),
        encontradas=_cartao_encontradas(p), em_busca=_cartao_em_busca(p), buscas=_cartao_buscas(p),
        areas=_cartao_areas(p), pessoas=_cartao_pessoas(p, disparidade),
    )


# --- Operadores --------------------------------------------------------------------

@dataclass(frozen=True)
class ItemDaLista:
    id_colaborador: str
    nome: str
    iniciais: str


def lista_de_operadores(colaboradores: dict) -> list[ItemDaLista]:
    """Só os nomes, em ordem alfabética (o id entra quando o cadastro não tem o nome)."""
    itens = [ItemDaLista(i, _nome(i, c.nome), iniciais(_nome(i, c.nome))) for i, c in colaboradores.items()]
    return sorted(itens, key=lambda x: (x.nome.casefold(), x.id_colaborador))


@dataclass
class Comparacao:
    situacao: str
    classe: str                  # abaixo, acima, dentro ou sem-dados (cor no CSS)
    motivo: str
    aviso: str


@dataclass
class TelaDoOperador:
    id_colaborador: str
    nome: str
    iniciais: str
    descricao: str
    periodo: str
    numero: str
    complemento: str
    por_dia: str
    grafico: G.GraficoDeColunas | None
    destaques: list[Destaque]
    comparacao: Comparacao | None


_SITUACOES = {ABAIXO: ("Abaixo do padrão dos colegas", "abaixo"), ACIMA: ("Acima do padrão dos colegas", "acima"),
              DENTRO: ("Dentro do padrão dos colegas", "dentro")}


def _comparacao(linha: LinhaDisparidade, aviso: str) -> Comparacao:
    situacao, classe = _SITUACOES.get(linha.situacao, (linha.situacao.capitalize(), "sem-dados"))
    return Comparacao(situacao, classe, linha.motivo, aviso)


def tela_do_operador(o: Operador, periodo: str, disparidade: Disparidade | None) -> TelaDoOperador:
    """disparidade: a comparação com os colegas no mesmo período, ou None (o perfil não a vê)."""
    r = o.resumo
    nome = _nome(r.id_colaborador, r.nome)
    contexto = [not d.no_periodo for d in o.dias]
    sufixo = [" (antes do período)" if c else "" for c in contexto]
    nota = "As colunas mais claras são dos dias anteriores ao período, para comparar." if any(contexto) else None

    if r.buscas or not r.registros:
        numero = F.inteiro(r.encontradas)
        complemento = (f"{'ficha encontrada' if r.encontradas == 1 else 'fichas encontradas'} "
                       f"em {F.plural(r.buscas, 'busca', 'buscas')}")
        por_dia = (f"{F.decimal_curto(r.buscas_por_dia)} buscas por dia disponível"
                   if r.buscas and r.buscas_por_dia is not None else "")
        grafico = G.colunas(
            "Buscas por dia", [F.data_curta(d.dia) for d in o.dias],
            [G.Serie("Encontrou a ficha", AZUL, [d.encontradas for d in o.dias]),
             G.Serie("Não encontrou", LARANJA, [d.buscas - d.encontradas for d in o.dias])],
            apagadas=contexto,
            dicas=[f"{F.dia_da_semana(d.dia)}{s}: {F.plural(d.buscas, 'busca', 'buscas')}, "
                   f"{F.inteiro(d.encontradas)} encontraram a ficha" for d, s in zip(o.dias, sufixo)],
            rotulos_da_tabela=[F.dia_da_semana(d.dia) + s for d, s in zip(o.dias, sufixo)], nota=nota,
        ) if r.buscas else None
    else:   # quem só registra etapas (chefe, líderes sem buscas no período)
        numero = F.inteiro(r.registros)
        complemento = "etapas registradas (lançamentos em que a pessoa é a responsável)"
        por_dia, grafico = "", G.colunas(
            "Etapas registradas por dia", [F.data_curta(d.dia) for d in o.dias],
            [G.Serie("Etapas registradas", AZUL, [d.registros for d in o.dias])], apagadas=contexto,
            dicas=[f"{F.dia_da_semana(d.dia)}{s}: {F.plural(d.registros, 'etapa registrada', 'etapas registradas')}"
                   for d, s in zip(o.dias, sufixo)],
            rotulos_da_tabela=[F.dia_da_semana(d.dia) + s for d, s in zip(o.dias, sufixo)], nota=nota,
        )

    disponiveis = f"de {F.plural(o.dias_uteis, 'dia útil', 'dias úteis')}"
    if r.ausencias:
        disponiveis += f" · {F.plural(r.ausencias, 'ausência', 'ausências')}"
    destaques = [
        Destaque("Dias disponíveis", F.inteiro(r.dias_disponiveis), disponiveis),
        Destaque("Jornada em busca", F.percentual_inteiro(r.percentual_em_busca, "sem dados"),
                 "com pelo menos uma ficha em busca"),
        Destaque("Dias sem registro", F.inteiro(r.dias_sem_registro), "dia útil disponível sem nenhum lançamento"),
    ]
    if r.registros and r.buscas:   # quem só registra já tem as etapas no número principal
        destaques.append(Destaque("Etapas registradas", F.inteiro(r.registros), "como responsável pelo lançamento"))

    comparacao = None
    if disparidade is not None:
        linha = next((x for x in disparidade.pessoas if x.id_colaborador == r.id_colaborador), None)
        comparacao = _comparacao(linha, disparidade.aviso) if linha else None

    return TelaDoOperador(
        id_colaborador=r.id_colaborador, nome=nome, iniciais=iniciais(nome),
        descricao=" · ".join([r.funcao or "função não informada", r.equipe or "equipe não informada"]),
        periodo=periodo, numero=numero, complemento=complemento, por_dia=por_dia, grafico=grafico,
        destaques=destaques, comparacao=comparacao,
    )


# --- Fichas (ADR-0021 e ADR-0023) ----------------------------------------------------

N = P.TENTATIVAS_PARA_PER
ABAS = ((None, "Todas"), (ENCONTRADAS, "Encontradas"), (PENDENTES, "Pendentes"),
        (NAO_ENCONTRADAS, "Não encontradas"), (NO_LIMITE, f"Com {N} tentativas"))
NIVEIS_NA_TELA = {URGENTE: ("Urgente", "alerta"), ATENCAO: ("Atenção", "alerta"), INFORMATIVO: ("Informativo", "info")}


@dataclass(frozen=True)
class Aba:
    rotulo: str
    filtro: str | None
    quantidade: str
    atual: bool


@dataclass(frozen=True)
class TentativaNaLinha:
    numero: str                  # "1ª"; "não conta": busca depois do encerramento (RN-025)
    data: str                    # "11/03/2026 (qua)"
    quem: str                    # "Ana Ribeiro"; com repasse, "Ana Ribeiro → Carla Mendes"
    resultado: str               # "devolvida sem localizar", "conferência divergente"...


@dataclass(frozen=True)
class LinhaDaFicha:
    id_ficha: str
    urgente: bool
    prioridade: str              # "Urgente" ou "Normal"
    classe: str                  # encontrada, em-busca ou nao-localizada (cor no CSS)
    situacao: str                # "Encontrada", "Pendente" ou "Não encontrada"
    detalhe: str
    tentativas: str              # "3 de 5"
    lista: list[TentativaNaLinha]
    distribuida: str | None      # a data da DIS; None: sem registro de distribuição
    quando: str | None           # encontrada em; None: não encontrada
    quem: str | None
    quem_id: str | None          # para o link da pessoa
    tentativa_do_dia: str | None = None   # só na visão de um dia: "2 de 5", "sem busca no dia"...
    resultado_do_dia: str | None = None
    quem_buscou: str | None = None


@dataclass(frozen=True)
class OpcaoDeDia:
    valor: str                   # aaaa-mm-dd, o valor do filtro
    texto: str                   # "13/03/2026 (sex)"
    atual: bool


@dataclass(frozen=True)
class AlertaNaTela:
    id_ficha: str
    nivel: str                   # urgente, atencao ou informativo (a cor, no CSS)
    rotulo: str                  # "Urgente", "Atenção" ou "Informativo": a cor nunca vem sozinha
    icone: str                   # alerta ou info
    titulo: str
    campos: tuple[tuple[str, str], ...]
    detalhes: tuple[str, ...]
    resumo: str                  # uma linha, para o sino


@dataclass
class QuadroDeAlertas:
    dia: str                     # "13/03/2026"
    valor_do_dia: str            # "2026-03-13", para o link
    principais: list[AlertaNaTela]    # urgentes e de atenção
    informativos: list[AlertaNaTela]
    contagem: str                # "2 urgentes · 2 de atenção · 17 informativos"


@dataclass
class TelaDeFichas:
    referencia: str
    dia: str | None              # "13/03/2026 (sex)"; None: no fim da base
    abas: list[Aba]
    linhas: list[LinhaDaFicha]
    resumo: list[Destaque]       # só na visão de um dia
    alertas: QuadroDeAlertas | None   # no dia: os alertas dele; no fim da base: os do último dia, num aviso
    aviso: str | None = None     # dia sem nenhum lançamento


def data_e_dia(dia: date) -> str:
    """13/03/2026 (sex)"""
    return f"{dia:%d/%m/%Y} ({F.DIAS_DA_SEMANA_CURTOS[dia.weekday()]})"


def opcoes_de_dia(dias: list[date], escolhido: date | None) -> list[OpcaoDeDia]:
    """Os dias com lançamento, do mais recente para o mais antigo; o escolhido entra mesmo sem lançamento."""
    todos = sorted(set(dias) | ({escolhido} if escolhido else set()), reverse=True)
    return [OpcaoDeDia(d.isoformat(), data_e_dia(d), d == escolhido) for d in todos]


def _quem(ids, nomes: dict[str, str]) -> str:
    """Os nomes de quem buscou, na ordem; com repasse, "Ana → Carla"."""
    textos = [nomes.get(i) or i if i else "não identificado" for i in ids]
    return " → ".join(textos) if textos else "não identificado"


def _situacao(f: FichaNaTela) -> tuple[str, str, str]:
    """(classe, situação, detalhe) no fim da data de referência."""
    p, n = f.percurso, f.tentativas
    if f.encontrada:
        achado = p.dia(f.data_achado)
        if achado is not None and achado.numero is not None:
            return "encontrada", "Encontrada", f"na {achado.numero}ª tentativa · busca encerrada"
        return "encontrada", "Encontrada", "depois do encerramento (RN-025)"
    if f.nao_localizada:
        if p.encerramento.motivo == POR_TENTATIVAS:
            return "nao-localizada", "Não encontrada", (f"após {N} dias de busca"
                                                        + (" · falta registrar o PER" if p.falta_per else ""))
        return "nao-localizada", "Não encontrada", f"não localizada (PER) com {n} de {N} tentativas"
    if n == 0:
        return "em-busca", "Pendente", "distribuída, ainda sem busca"
    if n == N - 1:
        return "em-busca", "Pendente", f"vai para a {N}ª e última tentativa"
    return "em-busca", "Pendente", "volta para a fila do próximo dia útil"


def _linha_da_ficha(f: FichaNaTela, nomes: dict[str, str], no_dia: FichaNoDia | None = None) -> LinhaDaFicha:
    p = f.percurso
    classe, situacao, detalhe = _situacao(f)
    lista = [TentativaNaLinha(f"{d.numero}ª" if d.numero else "não conta", data_e_dia(d.data),
                              _quem(d.buscadores, nomes), resultado_por_extenso(d.resultado)) for d in p.dias]
    tentativa_do_dia = resultado_do_dia = quem_buscou = None
    if no_dia is not None:
        b = no_dia.busca
        if b is not None:
            tentativa_do_dia = f"{b.numero} de {N}" if b.numero else "não conta (já encerrada)"
            resultado_do_dia, quem_buscou = resultado_por_extenso(b.resultado), _quem(b.buscadores, nomes)
        elif no_dia.distribuida_no_dia:
            tentativa_do_dia = "distribuída, sem busca no dia"
        elif no_dia.sem_busca:
            tentativa_do_dia = "na fila, sem busca no dia"
        else:
            tentativa_do_dia = "sem busca no dia"
        if no_dia.per_no_dia:
            resultado_do_dia = "não localizado (PER) registrado no dia"
    encontrada = f.encontrada
    return LinhaDaFicha(
        id_ficha=f.id_ficha, urgente=f.urgente, prioridade="Urgente" if f.urgente else "Normal",
        classe=classe, situacao=situacao, detalhe=detalhe, tentativas=f"{f.tentativas} de {N}", lista=lista,
        distribuida=f"{p.distribuida_em:%d/%m/%Y}" if p.distribuida_em else None,
        quando=F.quando(f.data_achado, f.hora_achado) if encontrada else None,
        quem=(f.nome_de_quem_encontrou or f.quem_encontrou or "não identificado") if encontrada else None,
        quem_id=f.quem_encontrou if encontrada else None,
        tentativa_do_dia=tentativa_do_dia, resultado_do_dia=resultado_do_dia, quem_buscou=quem_buscou,
    )


def _abas(fichas: list[FichaNaTela], situacao: str | None) -> list[Aba]:
    return [Aba(rotulo, filtro, F.inteiro(sum(na_aba(f, filtro) for f in fichas)), situacao == filtro)
            for filtro, rotulo in ABAS]


def alerta_na_tela(a: AlertaDeFicha) -> AlertaNaTela:
    rotulo, icone = NIVEIS_NA_TELA[a.nivel]
    situacao = dict(a.campos).get("Situação")
    resumo = f"{a.id_ficha} · {situacao}" if situacao else (a.detalhes[0] if a.detalhes else "")
    return AlertaNaTela(a.id_ficha, a.nivel, rotulo, icone, a.titulo, a.campos, a.detalhes, resumo)


def _contagem(alertas: list[AlertaDeFicha]) -> str:
    partes = []
    for nivel, singular, plural_ in ((URGENTE, "urgente", "urgentes"), (ATENCAO, "de atenção", "de atenção"),
                                     (INFORMATIVO, "informativo", "informativos")):
        n = sum(a.nivel == nivel for a in alertas)
        if n:
            partes.append(F.plural(n, singular, plural_))
    return " · ".join(partes) if partes else "Nenhum alerta"


def quadro_de_alertas(alertas: list[AlertaDeFicha], dia: date) -> QuadroDeAlertas:
    """Os alertas já vêm do mais grave para o menos grave (alertas.py)."""
    na_tela = [alerta_na_tela(a) for a in alertas]
    return QuadroDeAlertas(f"{dia:%d/%m/%Y}", dia.isoformat(), [a for a in na_tela if a.nivel != INFORMATIVO],
                           [a for a in na_tela if a.nivel == INFORMATIVO], _contagem(alertas))


def tela_de_fichas(todas: list[FichaNaTela], mostradas: list[FichaNaTela], situacao: str | None,
                   fim_da_base: date, nomes: dict[str, str],
                   alertas_do_ultimo_dia: QuadroDeAlertas | None = None) -> TelaDeFichas:
    """
    No fim da base. todas: as fichas que a busca pelo número deixou (as abas contam estas);
    mostradas: as da aba escolhida. alertas_do_ultimo_dia: para o aviso que leva aos alertas.
    """
    return TelaDeFichas(f"Situação no fim de {fim_da_base:%d/%m/%Y}, último dia da base.", None,
                        _abas(todas, situacao), [_linha_da_ficha(f, nomes) for f in mostradas], [],
                        alertas_do_ultimo_dia)


def _resumo_do_dia(r: ResumoDoDia) -> list[Destaque]:
    destaques = [Destaque("Distribuídas", F.inteiro(r.distribuidas), "pela chefia, no dia"),
                 Destaque("Buscadas", F.inteiro(r.buscadas), "com uma tentativa no dia"),
                 Destaque("Encontradas", F.inteiro(r.encontradas), "no dia"),
                 Destaque("Na fila", F.inteiro(r.na_fila), "voltam no próximo dia útil"),
                 Destaque("Encerradas sem localização", F.inteiro(r.encerradas_sem_localizacao),
                          f"na {N}ª tentativa ou pelo PER")]
    if r.buscas_apos_encerramento:
        destaques.append(Destaque("Buscas fora da regra", F.inteiro(r.buscas_apos_encerramento),
                                  "em fichas já encerradas (RN-025)"))
    return destaques


def tela_do_dia(todas: list[FichaNoDia], mostradas: list[FichaNoDia], situacao: str | None, dia: date,
                nomes: dict[str, str], resumo: ResumoDoDia, alertas: list[AlertaDeFicha],
                com_expediente: bool) -> TelaDeFichas:
    """
    Num dia escolhido. todas: as fichas do dia que a busca pelo número deixou (as abas contam
    estas); mostradas: as da aba escolhida; alertas: os do dia, do mais grave para o menos grave.
    """
    aviso = None if com_expediente else (
        f"Nenhum lançamento em {dia:%d/%m/%Y}: pode ter sido feriado ou um dia sem expediente, e a base não "
        "informa feriados. Esse dia não conta como tentativa, e as fichas pendentes continuam na fila.")
    return TelaDeFichas(
        f"Fichas distribuídas ou buscadas em {dia:%d/%m/%Y} e a situação de cada uma no fim do dia.",
        data_e_dia(dia), _abas([x.ficha for x in todas], situacao),
        [_linha_da_ficha(x.ficha, nomes, x) for x in mostradas], _resumo_do_dia(resumo),
        quadro_de_alertas(alertas, dia), aviso)


# --- Sino de alertas (ADR-0022 e ADR-0023) ---------------------------------------------

@dataclass(frozen=True)
class AlertaDoSino:
    id_colaborador: str
    nome: str
    detalhe: str


@dataclass
class SinoDeProdutividade:
    periodo: str
    alertas: list[AlertaDoSino]
    vazio: str                   # o que o sino diz quando não há alerta
    aviso: str                   # ADR-0016: o alerta aponta um desvio; não avalia ninguém


@dataclass
class SinoDeFichas:
    dia: str                     # "13/03/2026": o último dia com lançamento na base
    valor_do_dia: str            # "2026-03-13", para o link
    alertas: list[AlertaNaTela]  # só os urgentes e os de atenção
    vazio: str


@dataclass
class Sino:
    fichas: SinoDeFichas | None              # todos os perfis que veem as fichas (ADR-0023)
    produtividade: SinoDeProdutividade | None  # só quem vê a comparação com os colegas (ADR-0022)

    @property
    def quantidade(self) -> int:
        return (len(self.fichas.alertas) if self.fichas else 0) + \
            (len(self.produtividade.alertas) if self.produtividade else 0)

    @property
    def descricao(self) -> str:
        """O que o leitor de tela ouve no botão do sino."""
        partes = []
        if self.fichas and self.fichas.alertas:
            partes.append(F.plural(len(self.fichas.alertas), "alerta de ficha", "alertas de fichas"))
        if self.produtividade and self.produtividade.alertas:
            n = len(self.produtividade.alertas)
            partes.append(f"{F.plural(n, 'pessoa', 'pessoas')} abaixo do padrão dos colegas")
        return " e ".join(partes) if partes else "nenhum"


def sino_de_fichas(alertas: list[AlertaDeFicha], dia: date) -> SinoDeFichas:
    """Os alertas urgentes e de atenção do dia; os informativos ficam na tela Fichas."""
    principais = [alerta_na_tela(a) for a in alertas if a.nivel != INFORMATIVO]
    return SinoDeFichas(f"{dia:%d/%m/%Y}", dia.isoformat(), principais, "Nenhuma ficha urgente ou que precise de atenção.")


def sino_de_produtividade(d: Disparidade) -> SinoDeProdutividade:
    """Quem está ABAIXO do padrão dos colegas (estar acima não é alerta), em ordem alfabética:
    a lista não é uma classificação de quem está pior."""
    periodo = f"{d.periodo.inicio:%d/%m/%Y} a {d.periodo.fim:%d/%m/%Y}"
    if d.aviso_do_grupo:
        return SinoDeProdutividade(periodo, [], "Poucos dados para comparar cada pessoa com os colegas.", d.aviso)
    alertas = [AlertaDoSino(s.id_colaborador, _nome(s.id_colaborador, s.nome),
                            f"Encontrou {F.plural(s.encontradas, 'ficha', 'fichas')}; pela taxa dos colegas nas "
                            f"mesmas áreas, o esperado era {F.decimal_curto(s.esperadas)}.")
               for s in d.sinalizadas if s.situacao == ABAIXO]
    alertas.sort(key=lambda a: (a.nome.casefold(), a.id_colaborador))
    return SinoDeProdutividade(periodo, alertas, "Ninguém abaixo do padrão dos colegas.", d.aviso)


def sino(fichas: SinoDeFichas | None, produtividade: SinoDeProdutividade | None) -> Sino | None:
    """None: não há sino (nenhuma das duas partes vale para o perfil)."""
    return Sino(fichas, produtividade) if fichas or produtividade else None
