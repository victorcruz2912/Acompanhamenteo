"""
graficos.py: a geometria dos gráficos das telas (ADR-0021). Sem Flask e sem banco.

Os gráficos são desenhados pelo servidor: em SVG (colunas e linhas) ou em HTML (barras). A
política de conteúdo (ADR-0018) não deixa a página montar estilos nem scripts dentro do HTML,
então aqui só se calculam as posições e as larguras; as cores vêm do CSS, por classe.

Regras do desenho (método de visualização de dados adotado na ADR-0021):
- colunas finas (no máximo 24 de largura), com a ponta arredondada e a base reta;
- grade em linhas finas e contínuas, com números "redondos" no eixo (1, 2, 5, 10...);
- o valor escrito só onde importa (o maior e o último), e não em todas as colunas;
- cada gráfico tem ao lado a tabela com todos os números ("Ver os números"), e cada coluna
  tem uma dica (data-dica) com os valores, mostrada ao passar o mouse.
"""
import math
from dataclasses import dataclass, field

from backend.services import formatacao as F

LARGURA, ALTURA = 640, 230          # do desenho (viewBox); na tela, o SVG ocupa a largura do cartão
LARGURA_MAXIMA_DA_COLUNA = 24
RAIO = 4


def escala(maximo: float, divisoes: int = 4) -> list[int]:
    """As marcas do eixo, de 0 até um número redondo que cubra o máximo (passos 1, 2 ou 5 × 10ⁿ, inteiros)."""
    if maximo <= 0:
        return [0, 1]
    bruto = maximo / divisoes
    potencia = 10 ** math.floor(math.log10(bruto))
    passo = next(m * potencia for m in (1, 2, 5, 10) if m * potencia >= bruto)
    passo = max(1, round(passo))
    topo = math.ceil(maximo / passo) * passo
    return [passo * i for i in range(topo // passo + 1)]


def percentual(valor: float | None, maximo: float) -> int:
    """Largura de uma barra, em % inteiro (as classes w-0 a w-100 do CSS). Um valor positivo nunca some."""
    if not valor or maximo <= 0:
        return 0
    return max(1, min(100, round(valor / maximo * 100)))


def partes_inteiras(valores: list[int]) -> list[int]:
    """
    Converte as partes de um todo em percentuais inteiros que somam exatamente 100 (maiores
    restos): a barra segmentada não sobra nem falta. Uma parte maior que zero nunca vira 0.
    """
    total = sum(valores)
    if total <= 0:
        return [0] * len(valores)
    exatos = [v * 100 / total for v in valores]
    inteiros = [math.floor(x) for x in exatos]
    for i in sorted(range(len(valores)), key=lambda i: exatos[i] - inteiros[i], reverse=True)[:100 - sum(inteiros)]:
        inteiros[i] += 1
    for i, v in enumerate(valores):  # uma parte pequena demais ganha 1%, tirado da maior
        if v > 0 and inteiros[i] == 0:
            inteiros[i] = 1
            inteiros[inteiros.index(max(inteiros))] -= 1
    return inteiros


def _coluna(x: float, y: float, largura: float, altura: float, arredondar: bool) -> str:
    """Caminho SVG de uma coluna: ponta de cima arredondada (raio 4) e base reta."""
    r = min(RAIO, largura / 2, altura) if arredondar else 0
    base = y + altura
    if r <= 0:
        return f"M{x:.1f},{base:.1f}V{y:.1f}H{x + largura:.1f}V{base:.1f}Z"
    return (f"M{x:.1f},{base:.1f}V{y + r:.1f}Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f}"
            f"H{x + largura - r:.1f}Q{x + largura:.1f},{y:.1f} {x + largura:.1f},{y + r:.1f}V{base:.1f}Z")


@dataclass(frozen=True)
class Serie:
    nome: str
    classe: str                      # cor da série no CSS (s-azul, s-laranja...)
    valores: list[int]


@dataclass(frozen=True)
class Marca:
    caminho: str
    classe: str


@dataclass(frozen=True)
class Categoria:
    rotulo: str                      # escrito embaixo (ex.: 02/03); vazio quando não cabe
    x: float                         # centro
    alvo_x: float                    # área da dica (maior que a coluna)
    alvo_largura: float
    dica: str
    apagada: bool


@dataclass(frozen=True)
class Valor:
    x: float
    y: float
    texto: str


@dataclass
class GraficoDeColunas:
    titulo: str
    largura: int
    altura: int
    esquerda: float
    direita: float
    base_y: float
    topo_y: float
    grade: list[tuple[float, str]]   # (y, número da marca)
    categorias: list[Categoria]
    marcas: list[Marca]
    valores: list[Valor]
    series: list[Serie]
    cabecalho: list[str]             # a tabela "Ver os números"
    linhas: list[list[str]]
    nota: str | None = None
    apagadas: bool = False           # há categorias de contexto (dias antes do período)

    @property
    def legenda(self) -> bool:
        return len(self.series) > 1


def colunas(titulo: str, rotulos: list[str], series: list[Serie], *, apagadas: list[bool] | None = None,
            dicas: list[str] | None = None, rotulos_da_tabela: list[str] | None = None,
            nota: str | None = None) -> GraficoDeColunas:
    """
    Colunas por categoria (um dia, uma semana...). Com uma série, a maior coluna do período fica
    destacada e o valor dela e o da última são escritos. Com duas ou mais, as séries ficam
    empilhadas (as partes de um mesmo total, ex.: buscas que encontraram e que não encontraram).
    As categorias "apagadas" são de contexto (dias antes do período): aparecem mais claras e
    nunca são destacadas.
    """
    n = len(rotulos)
    apagadas = apagadas or [False] * n
    esquerda, direita, topo, rodape = 34.0, LARGURA - 6.0, 22.0, ALTURA - 26.0
    totais = [sum(s.valores[i] for s in series) for i in range(n)]
    marcas_y = escala(max(totais, default=0))
    teto = marcas_y[-1]

    def y(valor: float) -> float:
        return rodape - (valor / teto) * (rodape - topo)

    faixa = (direita - esquerda) / max(n, 1)
    largura_coluna = min(LARGURA_MAXIMA_DA_COLUNA, faixa * 0.56)
    pular = 1 if faixa >= 40 else 2 if faixa >= 22 else 3           # rótulos do eixo que cabem
    do_periodo = [i for i in range(n) if not apagadas[i]]
    maior = (max(do_periodo, key=lambda i: totais[i])
             if do_periodo and len(series) == 1 and max(totais) > 0 else None)

    categorias, marcas, valores = [], [], []
    for i, rotulo in enumerate(rotulos):
        centro = esquerda + faixa * (i + 0.5)
        dica = dicas[i] if dicas else f"{rotulo}: " + " · ".join(f"{s.nome} {s.valores[i]}" for s in series)
        escrito = rotulo if (n - 1 - i) % pular == 0 else ""   # conta do fim: o último dia sempre aparece
        categorias.append(Categoria(escrito, round(centro, 1), round(esquerda + faixa * i, 1), round(faixa, 1),
                                    dica, apagadas[i]))
        extra = " contexto" if apagadas[i] else ""
        acumulado = 0
        ultima = max((k for k, s in enumerate(series) if s.valores[i]), default=None)
        for k, s in enumerate(series):   # de baixo para cima; só a parte de cima tem a ponta arredondada
            v = s.valores[i]
            if not v:
                continue
            base_v, topo_v = acumulado, acumulado + v
            acumulado = topo_v
            y_topo, y_base = y(topo_v), y(base_v) - (2 if base_v else 0)   # 2 de folga entre as partes
            classe = s.classe + (" destaque" if i == maior else "") + extra
            marcas.append(Marca(_coluna(centro - largura_coluna / 2, y_topo, largura_coluna,
                                        max(y_base - y_topo, 0.5), k == ultima), classe))
        if len(series) == 1 and (i == maior or i == n - 1) and totais[i]:
            valores.append(Valor(round(centro, 1), round(y(totais[i]) - 7, 1), F.inteiro(totais[i])))

    return GraficoDeColunas(
        titulo=titulo, largura=LARGURA, altura=ALTURA, esquerda=esquerda, direita=direita,
        base_y=round(rodape, 1), topo_y=topo, grade=[(round(y(v), 1), F.inteiro(v)) for v in marcas_y],
        categorias=categorias, marcas=marcas, valores=valores, series=series,
        cabecalho=["Dia"] + [s.nome for s in series],
        linhas=[[(rotulos_da_tabela or rotulos)[i]] + [F.inteiro(s.valores[i]) for s in series] for i in range(n)],
        nota=nota, apagadas=any(apagadas),
    )


@dataclass
class Linha:
    """Uma linha pequena, sem eixos (a "linha de pulso" do cartão azul). O zero fica embaixo (base_y)."""
    largura: int
    altura: int
    caminho: str
    ultimo_x: float
    ultimo_y: float
    base_y: float
    pontos: list[tuple[float, float, str]] = field(default_factory=list)  # (x, y, dica)


def linha(valores: list[int], dicas: list[str], largura: int = 300, altura: int = 64) -> Linha | None:
    if len(valores) < 2:
        return None
    margem = 6
    teto = max(max(valores), 1)
    passo = (largura - 2 * margem) / (len(valores) - 1)
    pontos = [(round(margem + i * passo, 1), round(altura - margem - v / teto * (altura - 2 * margem), 1))
              for i, v in enumerate(valores)]
    caminho = "M" + " L".join(f"{x},{y}" for x, y in pontos)
    return Linha(largura, altura, caminho, pontos[-1][0], pontos[-1][1], altura - margem,
                 [(x, y, d) for (x, y), d in zip(pontos, dicas)])
