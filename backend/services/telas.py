"""
telas.py: o que as telas de acompanhamento mostram (ADR-0021). Sem Flask e sem banco.

Recebe os números já calculados (acompanhamento.py e consulta_de_fichas.py) e devolve cada
tela pronta para a página: os textos escritos com os números simplificados (formatacao.py)
e os gráficos já desenhados (graficos.py). A página só arruma as peças.

- tela_de_produtividade(): Acompanhar produtividade, a página inicial, com cinco cartões que
  respondem, cada um, a uma pergunta de quem chefia o núcleo;
- lista_de_operadores() e tela_do_operador(): Operadores (só os nomes; depois, uma pessoa);
- tela_de_fichas(): Fichas, com a situação de cada uma e quem a encontrou;
- sino(): os alertas do sino, no topo de todas as telas (ADR-0022).

Nada aqui julga o desempenho de ninguém: a comparação com os colegas (pergunta 3) só aparece
para quem pode vê-la, com o motivo e o aviso da ADR-0016.
"""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from backend.services import formatacao as F
from backend.services import graficos as G
from backend.services.acompanhamento import Operador, Produtividade, ResumoPessoa
from backend.services.consulta_de_fichas import ENCONTRADAS, NAO_ENCONTRADAS, FichaNaTela
from backend.services.disparidade import ABAIXO, ACIMA, DENTRO, Disparidade, LinhaDisparidade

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


# --- Fichas --------------------------------------------------------------------------

@dataclass(frozen=True)
class Aba:
    rotulo: str
    filtro: str | None
    quantidade: str
    atual: bool


@dataclass(frozen=True)
class LinhaDaFicha:
    id_ficha: str
    urgente: bool
    classe: str                  # encontrada, em-busca ou nao-localizada (cor no CSS)
    situacao: str                # "Encontrada" ou "Não encontrada"
    detalhe: str
    quando: str | None           # None: não encontrada
    quem: str | None
    quem_id: str | None          # para o link da pessoa


@dataclass
class TelaDeFichas:
    referencia: str
    abas: list[Aba]
    linhas: list[LinhaDaFicha]


def _linha_da_ficha(f: FichaNaTela) -> LinhaDaFicha:
    if f.encontrada:
        return LinhaDaFicha(f.id_ficha, f.urgente, "encontrada", "Encontrada", "",
                            F.quando(f.data_achado, f.hora_achado),
                            f.nome_de_quem_encontrou or f.quem_encontrou or "não identificado", f.quem_encontrou)
    if f.nao_localizada:
        return LinhaDaFicha(f.id_ficha, f.urgente, "nao-localizada", "Não encontrada", "dada como não localizada",
                            None, None, None)
    return LinhaDaFicha(f.id_ficha, f.urgente, "em-busca", "Não encontrada", "ainda em busca", None, None, None)


def tela_de_fichas(todas: list[FichaNaTela], mostradas: list[FichaNaTela], situacao: str | None,
                   fim_da_base) -> TelaDeFichas:
    """todas: as fichas que a busca pelo número deixou (as abas contam estas); mostradas: as da aba escolhida."""
    encontradas = sum(f.encontrada for f in todas)
    abas = [Aba("Todas", None, F.inteiro(len(todas)), situacao is None),
            Aba("Encontradas", ENCONTRADAS, F.inteiro(encontradas), situacao == ENCONTRADAS),
            Aba("Não encontradas", NAO_ENCONTRADAS, F.inteiro(len(todas) - encontradas), situacao == NAO_ENCONTRADAS)]
    return TelaDeFichas(f"Situação no fim de {fim_da_base:%d/%m/%Y}, último dia da base.", abas,
                        [_linha_da_ficha(f) for f in mostradas])


# --- Sino de alertas (ADR-0022) -------------------------------------------------------

@dataclass(frozen=True)
class AlertaDoSino:
    id_colaborador: str
    nome: str
    detalhe: str


@dataclass
class Sino:
    periodo: str
    alertas: list[AlertaDoSino]
    vazio: str                   # o que o sino diz quando não há alerta
    aviso: str                   # ADR-0016: o alerta aponta um desvio; não avalia ninguém


def sino(d: Disparidade) -> Sino:
    """Quem está ABAIXO do padrão dos colegas (estar acima não é alerta), em ordem alfabética:
    a lista não é uma classificação de quem está pior."""
    periodo = f"{d.periodo.inicio:%d/%m/%Y} a {d.periodo.fim:%d/%m/%Y}"
    if d.aviso_do_grupo:
        return Sino(periodo, [], "Poucos dados para comparar cada pessoa com os colegas.", d.aviso)
    alertas = [AlertaDoSino(s.id_colaborador, _nome(s.id_colaborador, s.nome),
                            f"Encontrou {F.plural(s.encontradas, 'ficha', 'fichas')}; pela taxa dos colegas nas "
                            f"mesmas áreas, o esperado era {F.decimal_curto(s.esperadas)}.")
               for s in d.sinalizadas if s.situacao == ABAIXO]
    alertas.sort(key=lambda a: (a.nome.casefold(), a.id_colaborador))
    return Sino(periodo, alertas, "Ninguém abaixo do padrão dos colegas.", d.aviso)
