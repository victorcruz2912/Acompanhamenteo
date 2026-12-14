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


def _ler_linhas(arquivo: Path) -> list[tuple[int, dict[str, str]]]:
    if not arquivo.exists():
        raise ErroDeImportacao(f"Arquivo não encontrado: {arquivo}")
    with arquivo.open(encoding="utf-8-sig", newline="") as f:
        leitor = csv.DictReader(f, delimiter=";")
        faltando = [c for c in COLUNAS[arquivo.name] if c not in (leitor.fieldnames or [])]
        if faltando:
            raise ErroDeImportacao(f"{arquivo.name}: colunas ausentes {faltando}")
        # Linha 1 é o cabeçalho, então a primeira linha de dados é a 2.
        return [(n, {k: (v or "") for k, v in linha.items()}) for n, linha in enumerate(leitor, start=2)]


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
    for n, linha in _ler_linhas(arquivo):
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
        motivos = "; ".join(f"{e['loc'][0]}: {e['msg']}" if e["loc"] else e["msg"] for e in problemas)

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


def ler_producao(pasta: Path) -> list[LancamentoEntrada]:
    return [LancamentoEntrada(linha=n, **linha) for n, linha in _ler_linhas(pasta / "producao.csv")]