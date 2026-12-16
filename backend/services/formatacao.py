"""
formatacao.py: como os valores aparecem na tela e no CSV (ADR-0019). Sem Flask e sem banco.

Na tela, tudo no padrão brasileiro: 1.234,5; 71,9%; 16/03/2026; 16/03/2026 10:30.
Um valor ausente nunca vira uma célula vazia: aparece escrito ("não calculável",
"sem hora"...), porque uma célula vazia não diz nada a quem usa um leitor de tela.

No CSV (para abrir no Excel em português): separador ";", vírgula decimal, sem
separador de milhar (o Excel leria "1.234" como 1,234) e UTF-8 com BOM (a marca que
avisa o Excel de que o arquivo tem acentos). Um valor ausente vira uma célula vazia,
que é como uma planilha representa "sem valor".
"""
import csv
import io

TEXTO = "texto"
NUMERO = "numero"
PERCENTUAL = "percentual"
DATA = "data"
DATA_HORA = "data_hora"
HORA = "hora"
SIM_NAO = "sim_nao"

NAO_CALCULAVEL = "não calculável"


def numero(valor: float | int, casas: int = 0, milhar: bool = True) -> str:
    """1234.5 -> "1.234,5". O valor já chega arredondado pelo cálculo; aqui só se escreve."""
    texto = f"{valor:,.{casas}f}" if milhar else f"{valor:.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def formatar(valor, tipo: str = TEXTO, casas: int = 0, se_vazio: str = NAO_CALCULAVEL) -> str:
    """Texto de um valor para a TELA."""
    if valor is None or valor == "":
        return se_vazio
    if isinstance(valor, str):  # o cálculo já mandou um texto no lugar do número ("não se aplica")
        return valor
    if tipo == NUMERO:
        return numero(valor, casas)
    if tipo == PERCENTUAL:
        return numero(valor, casas) + "%"
    if tipo == DATA:
        return f"{valor:%d/%m/%Y}"
    if tipo == DATA_HORA:
        return f"{valor:%d/%m/%Y %H:%M}"
    if tipo == HORA:
        return f"{valor:%H:%M}"
    if tipo == SIM_NAO:
        return "sim" if valor else "não"
    return str(valor)


def para_csv(valor, tipo: str = TEXTO, casas: int = 0) -> str:
    """Texto de um valor para o CSV."""
    if valor is None:
        return ""
    if isinstance(valor, str):
        return valor
    if tipo in (NUMERO, PERCENTUAL):
        return numero(valor, casas, milhar=False)
    if tipo in (DATA, DATA_HORA, HORA):
        return formatar(valor, tipo)
    if tipo == SIM_NAO:
        return "sim" if valor else "não"
    return str(valor)


def gerar_csv(cabecalho: list[str], linhas: list[list[str]]) -> str:
    """
    Monta o CSV já com os textos prontos. O módulo csv cuida das aspas: um nome com ";"
    ou com quebra de linha não desmonta as colunas.

    Proteção contra "injeção de fórmula": uma célula que começa com =, +, - ou @ seria
    executada pelo Excel como fórmula. Essas células recebem um apóstrofo na frente
    (o Excel mostra o texto como está). Números negativos ("-12,5") não são afetados.
    """
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    escritor.writerow([_seguro(c) for c in cabecalho])
    for linha in linhas:
        escritor.writerow([_seguro(c) for c in linha])
    return "﻿" + saida.getvalue()


def _seguro(celula: str) -> str:
    if celula and celula[0] in "=+-@\t\r" and not _e_numero(celula):
        return "'" + celula
    return celula


def _e_numero(texto: str) -> bool:
    try:
        float(texto.replace(".", "").replace(",", "."))
        return True
    except ValueError:
        return False
