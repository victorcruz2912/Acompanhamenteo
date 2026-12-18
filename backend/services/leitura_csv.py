"""
leitura_csv.py: etapa EXTRAIR do ETL. Lê os 4 CSVs e monta o cadastro.

Formato (dicionário, seção 1): UTF-8, separador ";", primeira linha = cabeçalho.
Os arquivos fornecidos começam com BOM (um caractere invisível do Excel); a
codificação "utf-8-sig" o remove, senão a primeira coluna viraria "\\ufeffcodigo".

Problemas graves (arquivo ou coluna faltando) interrompem a importação com uma
mensagem clara. Problemas nas tabelas de apoio NÃO interrompem: viram avisos, porque
a base de verificação da comissão também pode ter problemas. Um campo inválido fica
vazio; só um identificador inválido faz a linha ser ignorada (ADR-0014, P3).
"""
import csv
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from backend.validators.csv_schemas import (
    COLUNAS,
    AusenciaEntrada,
    ColaboradorEntrada,
    LancamentoEntrada,
    TipoAtividadeEntrada,
)


class ErroDeImportacao(Exception):
    """A base não pode ser importada (arquivo ou coluna ausente)."""


@dataclass
class Cadastro:
    """Tabelas de apoio já validadas, prontas para as regras de tratamento."""

    colaboradores: dict[str, ColaboradorEntrada]
    tipos: dict[str, TipoAtividadeEntrada]
    ausencias: dict[tuple[str, date], AusenciaEntrada]
    avisos: list[str] = field(default_factory=list)

    def ausente(self, id_colaborador: str, dia: date) -> bool:
        return (id_colaborador, dia) in self.ausencias

    def motivo_inativo(self, id_colaborador: str, dia: date) -> str | None:
        """Por que a pessoa NÃO poderia ter trabalhado no dia (ou None, se podia)."""
        colaborador = self.colaboradores.get(id_colaborador)
        if colaborador is None:
            return f"{id_colaborador or '(vazio)'} não existe no cadastro"
        if colaborador.data_inicio and dia < colaborador.data_inicio:
            return f"{id_colaborador} só entrou na equipe em {colaborador.data_inicio:%d/%m/%Y}"
        if self.ausente(id_colaborador, dia):
            tipo = self.ausencias[(id_colaborador, dia)].tipo
            return f"{id_colaborador} estava ausente ({tipo}) em {dia:%d/%m/%Y}"
        return None


FORMATO = "CSV em UTF-8, separado por ponto e vírgula, como diz o dicionário de dados"
VALORES_A_MAIS = "_valores_a_mais"   # onde o leitor põe os valores além das colunas do cabeçalho


def _ler_linhas(arquivo: Path, avisos: list[str]) -> list[tuple[int, dict[str, str]]]:
    """
    As linhas do arquivo, com o número de cada uma. Uma linha com MAIS valores do que o
    cabeçalho (ex.: um ponto e vírgula sem aspas dentro da observação) não derruba a
    importação: os valores a mais são desconsiderados, com aviso, e o restante da linha vale
    (como um campo inválido, ADR-0014, P3). Um arquivo que não é CSV em UTF-8 interrompe a
    importação com uma mensagem clara (ADR-0025).
    """
    if not arquivo.exists():
        raise ErroDeImportacao(f"Arquivo não encontrado: {arquivo}")
    try:
        with arquivo.open(encoding="utf-8-sig", newline="") as f:
            leitor = csv.DictReader(f, delimiter=";", restkey=VALORES_A_MAIS)
            cabecalho = leitor.fieldnames or []
            faltando = [c for c in COLUNAS[arquivo.name] if c not in cabecalho]
            if faltando:
                dica = " O arquivo parece separado por vírgula." if len(cabecalho) == 1 and "," in cabecalho[0] else ""
                raise ErroDeImportacao(f"{arquivo.name}: colunas ausentes: {', '.join(faltando)}.{dica} "
                                       f"O arquivo precisa ser {FORMATO}.")
            linhas = []
            # Linha 1 é o cabeçalho, então a primeira linha de dados é a 2.
            for n, linha in enumerate(leitor, start=2):
                a_mais = [v for v in linha.pop(VALORES_A_MAIS, None) or [] if v and v.strip()]
                if a_mais:  # um ponto e vírgula sobrando no fim da linha, sem valor, não é problema
                    avisos.append(f"{arquivo.name}, linha {n}: {len(a_mais)} valor(es) além das colunas do "
                                  "cabeçalho, desconsiderado(s) (um ponto e vírgula dentro de um campo?); "
                                  "o restante da linha foi mantido")
                linhas.append((n, {k: (v or "") for k, v in linha.items()}))
            return linhas
    except UnicodeDecodeError:
        raise ErroDeImportacao(f"{arquivo.name} não está em UTF-8. O arquivo precisa ser {FORMATO} "
                               "(no Excel: \"CSV UTF-8\").") from None
    except csv.Error as erro:
        raise ErroDeImportacao(f"{arquivo.name} não pôde ser lido ({erro}). O arquivo precisa ser {FORMATO}.") from None


# As mensagens do Pydantic vêm em inglês; os avisos aparecem para a chefia (tela Qualidade dos dados).
MOTIVOS = {
    "missing": "vazio",
    "string_too_short": "vazio",
    "string_pattern_mismatch": "fora do formato esperado",
    "int_parsing": "não é um número inteiro",
    "int_from_float": "não é um número inteiro",
    "date_parsing": "não é uma data válida",
    "date_from_datetime_parsing": "não é uma data válida",
    "date_from_datetime_inexact": "não é uma data válida",
    "time_parsing": "não é um horário válido",
}


def _motivo(erro: dict) -> str:
    """O motivo de um erro de validação, em português: "campo: motivo"."""
    tipo, limites = erro["type"], erro.get("ctx") or {}
    if tipo == "value_error":   # as regras do próprio projeto, já em português
        texto = erro["msg"].removeprefix("Value error, ")
    elif tipo in ("less_than_equal", "less_than"):
        texto = f"acima do máximo ({limites.get('le', limites.get('lt'))})"
    elif tipo in ("greater_than_equal", "greater_than"):
        texto = f"abaixo do mínimo ({limites.get('ge', limites.get('gt'))})"
    else:
        texto = MOTIVOS.get(tipo, erro["msg"])
    return f"{erro['loc'][0]}: {texto}" if erro["loc"] else texto


def _validar(arquivo: Path, schema, avisos: list[str]) -> list:
    """
    Valida cada linha CAMPO A CAMPO (ADR-0014, P3):
    1. tenta validar a linha como veio;
    2. se falhar num campo ESSENCIAL (o identificador), a linha é ignorada, com aviso;
    3. se falhar em outros campos, eles ficam vazios (None), com aviso, e a linha vale.
       Se o campo com problema faz parte de um CONJUNTO (ex.: o expediente), todo o
       conjunto fica vazio, porque os campos só fazem sentido juntos.
    """
    validos = []
    for n, linha in _ler_linhas(arquivo, avisos):
        try:
            validos.append(schema(**linha))
            continue
        except ValidationError as erro:
            problemas = erro.errors()

        invalidos = {str(e["loc"][0]) for e in problemas if e["loc"]}
        erro_de_conjunto = [e for e in problemas if not e["loc"]]  # vem de um model_validator
        for conjunto in schema.CONJUNTOS:
            if invalidos & conjunto or erro_de_conjunto:
                invalidos |= conjunto
        motivos = "; ".join(_motivo(e) for e in problemas)

        if invalidos & schema.ESSENCIAIS:
            avisos.append(f"{arquivo.name}, linha {n}: ignorada ({motivos})")
            continue
        try:
            validos.append(schema(**{**linha, **{campo: None for campo in invalidos}}))
            avisos.append(f"{arquivo.name}, linha {n}: {', '.join(sorted(invalidos))} "
                          f"desconsiderado(s) ({motivos}); o restante da linha foi mantido")
        except ValidationError:
            avisos.append(f"{arquivo.name}, linha {n}: ignorada ({motivos})")
    return validos


def ler_cadastro(pasta: Path) -> Cadastro:
    avisos: list[str] = []
    colaboradores: dict[str, ColaboradorEntrada] = {}
    for c in _validar(pasta / "colaboradores.csv", ColaboradorEntrada, avisos):
        if c.id_colaborador in colaboradores:
            avisos.append(f"colaboradores.csv: {c.id_colaborador} repetido; mantido o primeiro")
            continue
        colaboradores[c.id_colaborador] = c

    tipos: dict[str, TipoAtividadeEntrada] = {}
    for t in _validar(pasta / "tipos_atividade.csv", TipoAtividadeEntrada, avisos):
        if t.codigo in tipos:
            avisos.append(f"tipos_atividade.csv: {t.codigo} repetido; mantido o primeiro")
            continue
        tipos[t.codigo] = t

    ausencias: dict[tuple[str, date], AusenciaEntrada] = {}
    for a in _validar(pasta / "ausencias.csv", AusenciaEntrada, avisos):
        if a.id_colaborador not in colaboradores:
            avisos.append(f"ausencias.csv: {a.id_colaborador} em {a.data} não existe no cadastro; ignorada")
            continue
        if (a.id_colaborador, a.data) in ausencias:
            avisos.append(f"ausencias.csv: {a.id_colaborador} em {a.data} repetida; mantida a primeira")
            continue
        ausencias[(a.id_colaborador, a.data)] = a

    funcoes = {c.funcao for c in colaboradores.values() if c.funcao}
    for t in tipos.values():
        if t.responsavel and t.responsavel not in funcoes:
            avisos.append(f"tipos_atividade.csv: {t.codigo} é registrada por '{t.responsavel}', "
                          "função que nenhum colaborador tem (confira a grafia)")

    if not colaboradores or not tipos:
        raise ErroDeImportacao("Cadastro de colaboradores ou de tipos de atividade vazio.")
    return Cadastro(colaboradores, tipos, ausencias, avisos)


def ler_producao(pasta: Path, avisos: list[str] | None = None) -> list[LancamentoEntrada]:
    """Os avisos da leitura (ex.: valores a mais numa linha) vão para a lista recebida."""
    avisos = [] if avisos is None else avisos
    return [LancamentoEntrada(linha=n, **linha) for n, linha in _ler_linhas(pasta / "producao.csv", avisos)]