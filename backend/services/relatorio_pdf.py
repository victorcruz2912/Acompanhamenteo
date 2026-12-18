"""
relatorio_pdf.py: o relatório gerado, num arquivo PDF para baixar (ADR-0027). Sem Flask e sem banco.

Recebe o MESMO RelatorioGerado que a página do relatório usa (relatorios_service.py) e o desenha
com a biblioteca fpdf2. Nenhum número é calculado aqui: cada valor é escrito pelo mesmo Item.texto
e pela mesma Coluna.tela da tela. Assim, a tela, a impressão, o CSV e o PDF mostram os mesmos números.

Como o arquivo é montado:
- 1ª página: o título, o cabeçalho (período, filtros e emissão) e o sumário, com a página de
  cada assunto (o arquivo é montado duas vezes: a primeira só descobre essas páginas);
- cada assunto começa numa página nova: título, "Como é calculado", avisos, resumo, gráficos
  (barras desenhadas com retângulos, como as da tela) e tabelas;
- folha A4 em pé; um assunto com tabela larga demais para ela vai em folhas deitadas;
- tabela larga: a letra diminui (até 6 pontos) para as palavras caberem inteiras, e um texto
  longo (como o motivo) passa para baixo da linha, na largura toda;
- o cabeçalho das tabelas se repete em cada folha; o rodapé traz a emissão e "Página X de Y";
- cada assunto vira um marcador do PDF (o painel lateral do leitor), para navegar.

Fonte: DejaVu Sans (frontend/fontes, licença em LICENSE_DEJAVU.txt). Ela tem os acentos, os
símbolos usados (→, −) e quase qualquer caractere que venha da base. Um caractere que ela não
tiver sai em branco, com um aviso no log, sem interromper o arquivo.
"""
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from backend.services import formatacao as F
from backend.services import relatorios as R
from backend.services.relatorios_service import RelatorioGerado

PASTA_DAS_FONTES = Path(__file__).resolve().parents[2] / "frontend" / "fontes"
FONTE = "DejaVu"
TIPO_DO_ARQUIVO = "application/pdf"

# --- Cores: as mesmas do tema claro da tela (estilo.css), em RGB ---
TEXTO = (29, 36, 51)
TEXTO_2 = (86, 96, 112)
AZUL = (10, 104, 176)
BORDA = (207, 214, 225)
TRILHO = (233, 237, 243)
FUNDO_DO_RESUMO = (232, 243, 251)
ZEBRA = (246, 249, 252)
AVISO_FUNDO = (253, 235, 211)
AVISO_TEXTO = (154, 74, 0)
SERIES = [(11, 123, 208), (223, 123, 0), (109, 40, 217), (15, 118, 110), (138, 90, 0), (107, 114, 128)]

# --- Medidas, em milímetros, e tamanhos de letra, em pontos ---
MARGEM = 15
MARGEM_DE_BAIXO = 18             # espaço do rodapé
LARGURA_EM_PE = 210 - 2 * MARGEM
LETRA = 9
LETRA_PEQUENA = 7.5
LETRAS_DA_TABELA = (7.5, 7, 6.5, 6)  # a tabela larga diminui a letra até as palavras caberem
LARGURA_MAXIMA_DA_COLUNA = 60    # um texto mais largo quebra em linhas
TEXTO_LONGO = 40                 # como na tela (_macros.html): acima disso, o texto é "longo"
LIMITE_DO_TEXTO = 300            # um campo maior que isso é cortado, com "…" no fim
LINHAS_POR_CELULA = 12           # idem, para uma célula (só com dados muito fora do comum)
FOLGA_DA_CELULA = 1.2            # espaço entre o texto e a borda da célula, de cada lado
FOLGA_VERTICAL = 0.9


def nome_do_arquivo(emitido_em: datetime) -> str:
    """Nome do arquivo baixado: só letras, números e hífens, com a data e a hora da emissão."""
    return f"relatorio-de-produtividade-{emitido_em:%Y-%m-%d-%Hh%M}.pdf"


def gerar_pdf(gerado: RelatorioGerado, emitido_em: datetime, usuario: str) -> bytes:
    """O relatório em PDF. A primeira montagem só descobre a página de cada assunto, para o sumário."""
    paginas = _desenhar(gerado, emitido_em, usuario, paginas_do_sumario=None).paginas_das_secoes
    return bytes(_desenhar(gerado, emitido_em, usuario, paginas_do_sumario=paginas).output())


# --- O documento -----------------------------------------------------------------

class _Documento(FPDF):
    """Folha A4 com o cabeçalho (a partir da 2ª página) e o rodapé de todas as páginas."""

    def __init__(self, topo: str, rodape: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.topo, self.rodape = topo, rodape
        self.paginas_das_secoes: list[int] = []
        self.set_margins(MARGEM, MARGEM, MARGEM)
        self.set_auto_page_break(True, margin=MARGEM_DE_BAIXO)
        self.add_font(FONTE, "", str(PASTA_DAS_FONTES / "DejaVuSans.ttf"))
        self.add_font(FONTE, "B", str(PASTA_DAS_FONTES / "DejaVuSans-Bold.ttf"))
        self.set_lang("pt-BR")
        self.set_line_width(0.2)

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font(FONTE, "", LETRA_PEQUENA)
        self.set_text_color(*TEXTO_2)
        self.cell(0, 4, self.topo, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(*BORDA)
        self.line(self.l_margin, self.get_y() + 1, self.w - self.r_margin, self.get_y() + 1)
        self.ln(5)

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(FONTE, "", LETRA_PEQUENA)
        self.set_text_color(*TEXTO_2)
        self.cell(0, 4, self.rodape, align="L")
        self.set_x(self.l_margin)
        self.cell(0, 4, f"Página {self.page_no()} de {{nb}}", align="R")

    def garantir_espaco(self, altura: float) -> None:
        """Começa outra página se não couber `altura` mm (um título não fica sozinho no pé da folha)."""
        if self.get_y() + altura > self.page_break_trigger:
            self.add_page(same=True)


def _desenhar(gerado: RelatorioGerado, emitido_em: datetime, usuario: str,
              paginas_do_sumario: list[int] | None) -> _Documento:
    emissao = f"{F.formatar(emitido_em, F.DATA_HORA)}, por {usuario}"
    pdf = _Documento(topo=f"Relatório de produtividade · {gerado.periodo}", rodape=f"Emitido em {emissao}")
    pdf.set_title(f"Relatório de produtividade: {gerado.periodo}")
    pdf.set_subject("Acompanhamento da produtividade do núcleo de desarquivamento")
    pdf.set_author(usuario)
    pdf.set_creator("Produtividade do núcleo de desarquivamento")
    pdf.set_creation_date(emitido_em)
    _primeira_pagina(pdf, gerado, emissao, paginas_do_sumario)
    for r in gerado.secoes:
        _secao(pdf, r, gerado.periodo)
    return pdf


def _primeira_pagina(pdf: _Documento, gerado: RelatorioGerado, emissao: str,
                     paginas_do_sumario: list[int] | None) -> None:
    pdf.add_page()
    pdf.set_text_color(*TEXTO)
    pdf.set_font(FONTE, "B", 20)
    pdf.cell(0, 10, "Relatório de produtividade", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(FONTE, "", 10)
    pdf.set_text_color(*TEXTO_2)
    pdf.cell(0, 6, "Núcleo de desarquivamento", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(5)
    _pares(pdf, [("Período", gerado.periodo), *gerado.filtros, ("Emitido", emissao)])
    pdf.ln(3)
    _paragrafo(pdf, "Os números apoiam a decisão, mas não a substituem: cada assunto explica como foi "
                    "calculado e o que fica de fora.", cor=TEXTO_2)
    if not gerado.secoes:
        return
    pdf.ln(4)
    _subtitulo(pdf, "Assuntos deste relatório")
    pdf.set_font(FONTE, "", LETRA)
    for numero, r in enumerate(gerado.secoes, start=1):
        pagina = paginas_do_sumario[numero - 1] if paginas_do_sumario else None
        link = pdf.add_link(page=pagina) if pagina else ""
        pdf.set_text_color(*AZUL)
        pdf.cell(pdf.epw - 20, 6, _limpo(f"{numero}. {r.secao.titulo}"), link=link)
        pdf.set_text_color(*TEXTO_2)
        pdf.cell(20, 6, f"página {pagina}" if pagina else "", align="R", link=link,
                 new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _secao(pdf: _Documento, r: R.Relatorio, periodo_do_relatorio: str) -> None:
    deitada = any(not _planejar(pdf, t, LARGURA_EM_PE).folgada for t in r.tabelas if t.linhas)
    pdf.add_page(orientation="L" if deitada else "P")
    pdf.paginas_das_secoes.append(pdf.page_no())
    pdf.start_section(_limpo(r.secao.titulo))
    pdf.set_text_color(*AZUL)
    pdf.set_font(FONTE, "B", 14)
    pdf.multi_cell(0, 7, _limpo(r.secao.titulo, limite=None), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)
    if r.periodo != periodo_do_relatorio:
        _paragrafo(pdf, f"{r.periodo}.", negrito_no_inicio="Período desta seção:")
    _paragrafo(pdf, r.secao.explicacao, negrito_no_inicio="Como é calculado:")
    for aviso in r.avisos:
        _aviso(pdf, aviso)
    pdf.ln(1)
    _subtitulo(pdf, "Resumo")
    _resumo(pdf, r.resumo)
    for g in r.graficos:
        _grafico(pdf, g)
    for t in r.tabelas:
        _tabela(pdf, t)


# --- Textos ----------------------------------------------------------------------

def _limpo(texto, limite: int | None = LIMITE_DO_TEXTO) -> str:
    """
    O texto numa linha só, sem caracteres de controle (um campo da base pode trazê-los: a quebra de
    linha vira espaço). Um dado longo demais é cortado (`limite`); os textos do sistema, não.
    """
    texto = "".join(" " if unicodedata.category(c) == "Cc" else c for c in str(texto))
    return texto if limite is None or len(texto) <= limite else texto[:limite - 1] + "…"


def _altura(letra: float) -> float:
    """Altura de uma linha de texto, em mm, para uma letra de `letra` pontos."""
    return letra * 0.46


def _medir(pdf: _Documento, texto: str, negrito: bool = False, letra: float = LETRA) -> float:
    """
    Largura do texto, em mm, pela tabela de larguras da própria fonte: a mesma conta da
    get_string_width da fpdf2, sem o custo de preparar a página a cada medida (são milhares).
    """
    fonte = pdf.fonts[FONTE.lower() + ("B" if negrito else "")]
    return sum(fonte.cw[ord(c)] for c in texto) * letra * 0.001 / pdf.k


def _quebrar(pdf: _Documento, texto: str, largura: float, negrito: bool = False, letra: float = LETRA) -> list[str]:
    """O texto em linhas que cabem na largura: por palavras e, numa palavra maior que a linha, por letras."""
    if _medir(pdf, texto, negrito, letra) <= largura:
        return [texto]
    linhas, atual = [], ""
    for palavra in texto.split():
        tentativa = f"{atual} {palavra}" if atual else palavra
        if _medir(pdf, tentativa, negrito, letra) <= largura:
            atual = tentativa
            continue
        if atual:
            linhas.append(atual)
        atual = ""
        for caractere in palavra:
            if atual and _medir(pdf, atual + caractere, negrito, letra) > largura:
                linhas.append(atual)
                atual = ""
            atual += caractere
    linhas.append(atual)
    if len(linhas) > LINHAS_POR_CELULA:
        linhas = linhas[:LINHAS_POR_CELULA]
        linhas[-1] = linhas[-1][:-1] + "…"
    return linhas


def _paragrafo(pdf: _Documento, texto: str, letra: float = LETRA, cor=TEXTO,
               negrito_no_inicio: str | None = None) -> None:
    pdf.set_text_color(*cor)
    if negrito_no_inicio:
        pdf.set_font(FONTE, "B", letra)
        pdf.write(_altura(letra), negrito_no_inicio + " ")
    pdf.set_font(FONTE, "", letra)
    pdf.write(_altura(letra), _limpo(texto, limite=None))
    pdf.ln(_altura(letra) + 1.5)


def _subtitulo(pdf: _Documento, texto: str) -> None:
    pdf.garantir_espaco(20)
    pdf.set_text_color(*TEXTO)
    pdf.set_font(FONTE, "B", 10)
    pdf.multi_cell(0, 5.5, _limpo(texto), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1)


def _aviso(pdf: _Documento, texto: str) -> None:
    pdf.set_fill_color(*AVISO_FUNDO)
    pdf.set_text_color(*AVISO_TEXTO)
    pdf.set_font(FONTE, "", 8.5)
    pdf.multi_cell(0, _altura(8.5), _limpo(texto, limite=None), fill=True, padding=(1.5, 2.5),
                   new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(1.5)


def _pares(pdf: _Documento, pares: list[tuple[str, str]]) -> None:
    """Rótulo e valor, um por linha (o cabeçalho da 1ª página)."""
    for rotulo, valor in pares:
        pdf.set_font(FONTE, "", LETRA)
        pdf.set_text_color(*TEXTO_2)
        pdf.cell(38, 5.5, rotulo)
        pdf.set_font(FONTE, "B", LETRA)
        pdf.set_text_color(*TEXTO)
        pdf.multi_cell(0, 5.5, _limpo(valor), new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _resumo(pdf: _Documento, itens: list[R.Item]) -> None:
    """O resumo do topo da seção: o rótulo e, em negrito, o valor (na tela, os cartões azuis)."""
    larguras = [min(pdf.epw * 0.4, 70), min(pdf.epw * 0.6, 100)]
    for n, item in enumerate(itens):
        linha = _Linha([_limpo(item.rotulo), _limpo(item.texto)], LETRA, negritos=[False, True],
                       cores=[TEXTO_2, TEXTO], fundo=FUNDO_DO_RESUMO if n % 2 == 0 else None)
        pdf.garantir_espaco(linha.altura(pdf, larguras))
        linha.desenhar(pdf, larguras, ["L", "L"])
    pdf.ln(4)


# --- Gráficos: as mesmas barras da tela (_macros.html), desenhadas com retângulos ---

def _grafico(pdf: _Documento, g: R.Grafico) -> None:
    _subtitulo(pdf, g.titulo)
    if len(g.series) > 1:
        _legenda(pdf, g.series)
    if g.referencias:
        _paragrafo(pdf, "Linhas verticais: " + "; ".join(texto for _, texto in g.referencias) + ".",
                   letra=LETRA_PEQUENA, cor=TEXTO_2)
    letra, linha_de_texto = 8, _altura(8)
    largura_do_rotulo = min(60, pdf.epw * 0.3)
    largura_do_valor = min(50, pdf.epw * 0.27)
    largura_da_area = pdf.epw - largura_do_rotulo - largura_do_valor - 4
    n = len(g.series) if g.tipo == R.AGRUPADO else 1
    altura_da_barra = 3.2 * n - 0.6 if g.tipo == R.AGRUPADO else 3.2
    for linha in g.linhas:
        rotulo = _quebrar(pdf, _limpo(linha.rotulo), largura_do_rotulo, letra=letra)[:3]
        texto = _quebrar(pdf, _limpo(linha.texto), largura_do_valor, letra=letra)[:3]
        altura = max(altura_da_barra, max(len(rotulo), len(texto)) * linha_de_texto) + 1.6
        pdf.garantir_espaco(altura)
        x, y = pdf.l_margin, pdf.get_y()
        pdf.set_font(FONTE, "", letra)
        pdf.set_text_color(*TEXTO)
        _escrever_linhas(pdf, rotulo, x + FOLGA_DA_CELULA, y, linha_de_texto)
        bx, by = x + largura_do_rotulo + 2, y + (altura - 1.6 - altura_da_barra) / 2
        _barras(pdf, g, linha, bx, by, largura_da_area, altura_da_barra)
        _escrever_linhas(pdf, texto, bx + largura_da_area + 2, y, linha_de_texto)
        pdf.set_xy(x, y + altura)
    pdf.ln(3)


def _escrever_linhas(pdf: _Documento, linhas: list[str], x: float, y: float, altura: float) -> None:
    for texto in linhas:
        if texto:
            pdf.text(x, y + altura / 2 + 0.3 * pdf.font_size, texto)
        y += altura


def _barras(pdf: _Documento, g: R.Grafico, linha: R.LinhaDoGrafico,
            x: float, y: float, largura: float, altura: float) -> None:
    pdf.set_fill_color(*TRILHO)
    pdf.rect(x, y, largura, altura, style="F")
    for i, valor in enumerate(linha.valores):
        if not valor:
            continue
        pdf.set_fill_color(*SERIES[i % len(SERIES) if g.tipo in (R.EMPILHADO, R.AGRUPADO) else 0])
        w = largura * g.largura(valor) / 100
        if g.tipo == R.EMPILHADO:
            pdf.rect(x + largura * g.inicio(linha, i) / 100, y, w, altura, style="F")
        elif g.tipo == R.AGRUPADO:
            pdf.rect(x, y + 3.2 * i, w, 2.6, style="F")
        else:
            pdf.rect(x, y, w, altura, style="F")
    if g.referencias:
        pdf.set_draw_color(*TEXTO_2)
        pdf.set_dash_pattern(dash=0.8, gap=0.6)
        for valor, _ in g.referencias:
            xr = x + largura * g.largura(valor) / 100
            pdf.line(xr, y - 0.8, xr, y + altura + 0.8)
        pdf.set_dash_pattern()


def _legenda(pdf: _Documento, series: list[str]) -> None:
    pdf.set_font(FONTE, "", LETRA_PEQUENA)
    pdf.set_text_color(*TEXTO)
    x, y = pdf.l_margin, pdf.get_y()
    for i, serie in enumerate(series):
        nome = _limpo(serie)[:80]
        largura = 4 + _medir(pdf, nome, letra=LETRA_PEQUENA) + 6
        if x + largura > pdf.l_margin + pdf.epw and x > pdf.l_margin:
            x, y = pdf.l_margin, y + 5
        pdf.set_fill_color(*SERIES[i % len(SERIES)])
        pdf.rect(x, y + 0.9, 2.8, 2.8, style="F")
        pdf.text(x + 4, y + 2.3 + 0.3 * pdf.font_size, nome)
        x += largura
    pdf.set_xy(pdf.l_margin, y + 6)


# --- Tabelas ---------------------------------------------------------------------
# Desenhadas aqui mesmo: a tabela pronta da fpdf2 quebra o texto de cada célula duas vezes e
# ficava lenta com milhares de células.

@dataclass
class _Plano:
    """Como uma tabela cabe na largura: o tamanho da letra, as colunas da grade e as de baixo."""
    letra: float
    grade: list[int]          # colunas desenhadas lado a lado
    larguras: list[float]     # uma por coluna da grade, em mm
    abaixo: list[int]         # colunas de texto longo, escritas abaixo de cada linha
    folgada: bool             # cabe com a letra normal e sem apertar muito o texto


def _palavras(texto: str) -> list[str]:
    return texto.split() or [""]


def _larguras(pdf: _Documento, t: R.Tabela, colunas: list[int], letra: float) -> tuple[list[float], list[float]]:
    """
    Duas larguras por coluna, em mm: a mínima (a maior palavra cabe sem ser quebrada) e a desejada
    (o texto inteiro numa linha, até LARGURA_MAXIMA_DA_COLUNA; o título pode ocupar duas linhas).
    """
    folga = 2 * FOLGA_DA_CELULA + 0.6
    minimas, desejadas = [], []
    for i in colunas:
        coluna = t.colunas[i]
        minima = max(_medir(pdf, p, True, letra) for p in _palavras(coluna.titulo))
        desejada = max(minima, _medir(pdf, coluna.titulo, True, letra) / 2)
        for linha in t.linhas:
            texto = _limpo(coluna.tela(linha[i]))
            minima = max(minima, *(_medir(pdf, p, False, letra) for p in _palavras(texto)))
            desejada = max(desejada, _medir(pdf, texto, False, letra))
        minima = min(minima, LARGURA_MAXIMA_DA_COLUNA) + folga
        minimas.append(minima)
        desejadas.append(max(min(desejada, LARGURA_MAXIMA_DA_COLUNA) + folga, minima))
    return minimas, desejadas


def _encaixar(minimas: list[float], desejadas: list[float], disponivel: float) -> list[float]:
    """
    As larguras finais: a desejada, se couber. Senão, cada coluna começa na mínima e a sobra vai
    primeiro para as colunas que precisam de pouco para caber numa linha só (assim, mais colunas
    ficam sem quebra); o resto, em partes, para as que ainda quebram.
    """
    if sum(desejadas) <= disponivel:
        return desejadas
    if sum(minimas) >= disponivel:
        return [m * disponivel / sum(minimas) for m in minimas]
    larguras, sobra = list(minimas), disponivel - sum(minimas)
    for i in sorted(range(len(minimas)), key=lambda i: desejadas[i] - minimas[i]):
        falta = desejadas[i] - larguras[i]
        if falta <= sobra:
            larguras[i], sobra = desejadas[i], sobra - falta
    faltas = [d - w for d, w in zip(desejadas, larguras)]
    if sum(faltas) > 0:
        larguras = [w + sobra * f / sum(faltas) for w, f in zip(larguras, faltas)]
    return larguras


def _planejar(pdf: _Documento, t: R.Tabela, disponivel: float) -> _Plano:
    todas = list(range(len(t.colunas)))
    longas = [i for i in todas if not t.colunas[i].identifica
              and any(len(_limpo(t.colunas[i].tela(linha[i]))) > TEXTO_LONGO for linha in t.linhas)]
    _, desejadas = _larguras(pdf, t, todas, LETRAS_DA_TABELA[0])
    abaixo = longas if sum(desejadas) > disponivel and len(longas) < len(todas) else []
    grade = [i for i in todas if i not in abaixo]
    for letra in LETRAS_DA_TABELA:
        minimas, desejadas = _larguras(pdf, t, grade, letra)
        if sum(minimas) <= disponivel:
            break
    folgada = letra == LETRAS_DA_TABELA[0] and sum(desejadas) <= disponivel * 1.3
    return _Plano(letra, grade, _encaixar(minimas, desejadas, disponivel), abaixo, folgada)


def _tabela(pdf: _Documento, t: R.Tabela) -> None:
    if not t.linhas:
        _subtitulo(pdf, t.titulo)
        _paragrafo(pdf, "Nenhum registro para os filtros escolhidos.", letra=8, cor=TEXTO_2)
    else:
        plano = _planejar(pdf, t, pdf.epw)
        lados = ["R" if t.colunas[i].numerica else "L" for i in plano.grade]
        cabecalho = _Linha([_limpo(t.colunas[i].titulo) for i in plano.grade], plano.letra,
                           negritos=[True] * len(plano.grade), fundo=TRILHO)
        linhas = []
        for n, valores in enumerate(t.linhas):
            textos = [_limpo(c.tela(v)) for c, v in zip(t.colunas, valores)]
            abaixo = [f"{t.colunas[i].titulo}: {textos[i]}" for i in plano.abaixo if textos[i]]
            linhas.append(_Linha([textos[i] for i in plano.grade], plano.letra,
                                 fundo=ZEBRA if n % 2 else None, abaixo=abaixo))
        pdf.garantir_espaco(8 + cabecalho.altura(pdf, plano.larguras) + linhas[0].altura(pdf, plano.larguras))
        _subtitulo(pdf, t.titulo)
        cabecalho.desenhar(pdf, plano.larguras, lados)
        for linha in linhas:
            if pdf.get_y() + linha.altura(pdf, plano.larguras) > pdf.page_break_trigger:
                pdf.add_page(same=True)
                cabecalho.desenhar(pdf, plano.larguras, lados)   # o cabeçalho se repete em cada folha
            linha.desenhar(pdf, plano.larguras, lados)
        pdf.ln(1.5)
    if t.nota:
        _paragrafo(pdf, t.nota, letra=LETRA_PEQUENA, cor=TEXTO_2)
    pdf.ln(3)


def _util(largura: float) -> float:
    """A largura da coluna menos a folga dos dois lados (nunca zero: na fpdf2, zero é "até a margem")."""
    return max(largura - 2 * FOLGA_DA_CELULA, 0.5)


class _Linha:
    """
    Uma linha de tabela: o texto de cada célula, já quebrado na largura da coluna, e os textos
    longos que vão abaixo dela, na largura toda.
    """

    def __init__(self, textos: list[str], letra: float, negritos: list[bool] | None = None,
                 cores: list | None = None, fundo=None, abaixo: list[str] | None = None) -> None:
        self.textos, self.letra, self.fundo = textos, letra, fundo
        self.negritos = negritos or [False] * len(textos)
        self.cores = cores or [TEXTO] * len(textos)
        self.abaixo = abaixo or []
        self._quebradas: tuple[list[list[str]], list[str]] | None = None

    def _quebrar(self, pdf: _Documento, larguras: list[float]) -> tuple[list[list[str]], list[str]]:
        if self._quebradas is None:
            celulas = [_quebrar(pdf, texto, _util(largura), negrito, self.letra)
                       for texto, largura, negrito in zip(self.textos, larguras, self.negritos)]
            abaixo = [parte for texto in self.abaixo
                      for parte in _quebrar(pdf, texto, _util(sum(larguras)), letra=self.letra)]
            self._quebradas = (celulas, abaixo)
        return self._quebradas

    def altura(self, pdf: _Documento, larguras: list[float]) -> float:
        celulas, abaixo = self._quebrar(pdf, larguras)
        linhas = max(len(c) for c in celulas) + len(abaixo)
        return linhas * _altura(self.letra) + 2 * FOLGA_VERTICAL + (0.6 if abaixo else 0)

    def desenhar(self, pdf: _Documento, larguras: list[float], lados: list[str]) -> None:
        celulas, abaixo = self._quebrar(pdf, larguras)
        altura, linha = self.altura(pdf, larguras), _altura(self.letra)
        x0, y0, total = pdf.l_margin, pdf.get_y(), sum(larguras)
        if self.fundo:
            pdf.set_fill_color(*self.fundo)
            pdf.rect(x0, y0, total, altura, style="F")
        grade = max(len(c) for c in celulas) * linha
        x = x0
        for textos, largura, lado, negrito, cor in zip(celulas, larguras, lados, self.negritos, self.cores):
            pdf.set_font(FONTE, "B" if negrito else "", self.letra)
            pdf.set_text_color(*cor)
            y = y0 + FOLGA_VERTICAL + (grade - len(textos) * linha) / 2   # no meio da altura da linha
            for texto in textos:
                if texto:
                    # text() escreve na linha de base, 4 vezes mais rápido que cell(); o alinhamento
                    # à direita (números) é feito aqui, com a largura medida do texto.
                    recuo = _util(largura) - _medir(pdf, texto, negrito, self.letra) if lado == "R" else 0
                    pdf.text(x + FOLGA_DA_CELULA + recuo, y + linha / 2 + 0.3 * pdf.font_size, texto)
                y += linha
            x += largura
        if abaixo:
            pdf.set_font(FONTE, "", self.letra)
            pdf.set_text_color(*TEXTO_2)
            _escrever_linhas(pdf, abaixo, x0 + FOLGA_DA_CELULA, y0 + FOLGA_VERTICAL + grade + 0.6, linha)
        pdf.set_draw_color(*BORDA)
        pdf.line(x0, y0 + altura, x0 + total, y0 + altura)
        pdf.set_xy(x0, y0 + altura)
