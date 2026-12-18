"""
formatacao.py: como os valores aparecem na tela e no CSV (ADR-0019). Sem Flask e sem banco.

Na tela, tudo no padrão brasileiro: 1.234,5; 71,9%; 16/03/2026; 16/03/2026 10:30.
Um valor ausente nunca vira uma célula vazia: aparece escrito ("não calculável",
"sem hora"...), porque uma célula vazia não diz nada a quem usa um leitor de tela.

No CSV (para abrir no Excel em português): separador ";", vírgula decimal, sem
separador de milhar (o Excel leria "1.234" como 1,234) e UTF-8 com BOM (a marca que
avisa o Excel de que o arquivo tem acentos). Um valor ausente vira uma célula vazia,
que é como uma planilha representa "sem valor".

Nas telas de acompanhamento (ADR-0021), os números são simplificados para leitura rápida:
contagens inteiras, percentuais sem casas (73%), no máximo 1 casa nas médias (2,4; 3 em vez
de 3,0) e durações por extenso (45 min; 7 h 35 min; 31 h; 2 dias e 7 h). Sempre com o
arredondamento escolar (o 5 sobe). O relatório e o CSV continuam com as casas completas.
"""
import csv
import io
from datetime import date, time
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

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


# --- Números simplificados das telas (ADR-0021) --------------------------------------

DIAS_DA_SEMANA_CURTOS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _exato(valor) -> Fraction:
    """O valor como fração exata. Um float passa pelo texto (2.45 -> 245/100), sem o erro binário."""
    return Fraction(str(valor)) if isinstance(valor, float) else Fraction(valor)


def _arredondado(valor, casas: int = 0) -> Decimal:
    exato = _exato(valor)
    decimal = Decimal(exato.numerator) / Decimal(exato.denominator)
    return decimal.quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def inteiro(valor) -> str:
    """Contagem: 1234 -> "1.234"."""
    return numero(int(_arredondado(valor)), 0)


def porcento(parte, todo, se_vazio: str = NAO_CALCULAVEL) -> str:
    """parte ÷ todo em % sem casas: 43 de 59 -> "73%". Calculado das contagens, sem arredondar duas vezes."""
    if not todo:
        return se_vazio
    return f"{int(_arredondado(_exato(parte) * 100 / _exato(todo)))}%"


def percentual_inteiro(valor, se_vazio: str = NAO_CALCULAVEL) -> str:
    """Um percentual já calculado, sem casas: 60,1 -> "60%"."""
    if valor is None:
        return se_vazio
    return f"{int(_arredondado(valor))}%"


def decimal_curto(valor, se_vazio: str = NAO_CALCULAVEL) -> str:
    """No máximo 1 casa e sem ",0": 2,45 -> "2,5"; 3,0 -> "3"."""
    if valor is None:
        return se_vazio
    texto = numero(float(_arredondado(valor, 1)), 1)
    return texto.removesuffix(",0")


def duracao(horas, se_vazio: str = NAO_CALCULAVEL) -> str:
    """
    Horas por extenso, com a precisão que importa em cada faixa:
    menos de 1 h -> "45 min"; menos de 10 h -> "7 h 35 min"; menos de 48 h -> "31 h";
    a partir de 48 h -> "2 dias e 7 h" (dias de 24 horas corridas).
    """
    if horas is None:
        return se_vazio
    minutos = int(_arredondado(_exato(horas) * 60))
    if minutos < 60:
        return f"{minutos} min"
    if minutos < 10 * 60:
        h, m = divmod(minutos, 60)
        return f"{h} h {m} min" if m else f"{h} h"
    inteiras = int(_arredondado(horas))
    if inteiras < 48:
        return f"{inteiras} h"
    dias, h = divmod(inteiras, 24)
    return f"{dias} dias e {h} h" if h else f"{dias} dias"


def data_curta(dia: date) -> str:
    """13/03"""
    return f"{dia:%d/%m}"


def dia_da_semana(dia: date) -> str:
    """13/03 (sex)"""
    return f"{dia:%d/%m} ({DIAS_DA_SEMANA_CURTOS[dia.weekday()]})"


def quando(dia: date, hora: time | None) -> str:
    """13/03/2026 às 10:30; sem hora: 13/03/2026, hora não registrada."""
    return f"{dia:%d/%m/%Y} às {hora:%H:%M}" if hora else f"{dia:%d/%m/%Y}, hora não registrada"


def plural(n: int, singular: str, plural_: str) -> str:
    """1 ficha; 2 fichas (com o número escrito no padrão brasileiro)."""
    return f"{inteiro(n)} {singular if n == 1 else plural_}"


_ORDINAIS = ["primeira", "segunda", "terceira", "quarta", "quinta", "sexta", "sétima", "oitava", "nona", "décima"]
_CARDINAIS = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez"]


def ordinal(n: int) -> str:
    """No feminino, como em "tentativa": 5 -> "quinta". Depois da décima, "11ª"."""
    return _ORDINAIS[n - 1] if 1 <= n <= len(_ORDINAIS) else f"{n}ª"


def por_extenso(n: int) -> str:
    """No masculino, como em "dias": 5 -> "cinco". Depois de dez, o número."""
    return _CARDINAIS[n] if 0 <= n < len(_CARDINAIS) else inteiro(n)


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
