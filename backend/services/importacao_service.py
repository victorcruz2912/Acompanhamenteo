"""
importacao_service.py: coordena o ETL completo (extrair, transformar, carregar).

    ler os CSVs -> definir o período -> tratar (ADR-0011) -> resumir as fichas
    -> verificar a coerência -> gravar (via repositório) -> devolver um resumo

O service não sabe COMO os dados são gravados: recebe um repositório que cumpra
o contrato RepositorioDeImportacao (mesmo padrão do SaudeService). Nos testes,
um repositório falso permite verificar todo o processo sem banco.

Registros adicionados pela tela (ADR-0026): cada um é uma linha a mais de colaboradores.csv ou de
producao.csv, guardada com a impressão digital da base. Na importação, essas linhas entram no FIM
do arquivo (como se alguém as tivesse acrescentado à planilha) e passam pelas mesmas regras de
tratamento. A impressão digital da base continua sendo a dos arquivos originais: é ela que
reconhece a base na tela Bases e que traz de volta os registros quando a base é usada de novo.
"""
import csv
import hashlib
import io
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from backend.services.fichas import resumir_fichas, verificar_coerencia
from backend.services.leitura_csv import FORMATO, Cadastro, ErroDeImportacao, ler_cadastro, ler_producao
from backend.validators.csv_schemas import COLUNAS
from backend.services.tratamento import Periodo, ResultadoTratamento, inferir_periodo, ler_data, tratar


@dataclass(frozen=True)
class RegistroManual:
    """Uma linha adicionada pela tela: o arquivo, os valores (texto, colunas do dicionário) e quem."""

    arquivo: str                   # "colaboradores.csv" ou "producao.csv"
    valores: dict[str, str]
    adicionado_por: str
    adicionado_em: datetime | None = None


@dataclass
class BaseTratada:
    """Tudo o que será gravado: cadastro, lançamentos tratados e metadados da carga."""

    origem: str
    arquivos: dict[str, str]  # nome do arquivo -> SHA-256 (impressão digital)
    periodo: Periodo
    cadastro: Cadastro
    tratamento: ResultadoTratamento
    realizada_em: datetime | None = None  # quando foi importada (só na base lida do banco)
    conteudo: dict[str, str] = field(default_factory=dict)  # o texto dos 4 arquivos (ADR-0026)
    registros_manuais: int = 0             # linhas adicionadas pela tela que entraram no tratamento


@dataclass(frozen=True)
class BaseGuardada:
    """A base em uso como o banco a guarda: o suficiente para tratá-la de novo (ADR-0026)."""

    origem: str
    arquivos: dict[str, str]
    periodo: Periodo
    conteudo: dict[str, str]


class RepositorioDeImportacao(Protocol):
    def substituir_base(self, base: BaseTratada) -> int: ...
    def registros_da_base(self, chave: str) -> list[RegistroManual]: ...
    def guardar_registro(self, chave: str, registro: RegistroManual) -> None: ...
    def base_guardada(self) -> BaseGuardada | None: ...


@dataclass
class ResultadoImportacao:
    id_importacao: int
    periodo: Periodo
    total_linhas: int       # linhas que vieram do arquivo
    inseridos: int          # registros gerados pelo tratamento (ADR-0012)
    descartadas: int
    sinalizadas: int
    ocorrencias_por_regra: dict[str, int]
    fichas_por_situacao: dict[str, int]
    inconsistencias: list[str]
    avisos: list[str]
    registros_manuais: int = 0   # linhas adicionadas pela tela (incluídas no total_linhas)


def impressao_digital(pasta: Path) -> dict[str, str]:
    """
    SHA-256 de cada um dos 4 arquivos do dicionário: prova qual base gerou os números. Se um único
    byte mudar, a impressão digital muda. A tela Bases usa a mesma conta para reconhecer a base em uso.
    Um arquivo faltando dá a mesma mensagem da leitura dos CSVs.
    """
    for nome in sorted(COLUNAS):
        if not (pasta / nome).is_file():
            raise ErroDeImportacao(f"Arquivo não encontrado: {pasta / nome}")
    return {nome: hashlib.sha256((pasta / nome).read_bytes()).hexdigest() for nome in sorted(COLUNAS)}


def impressao_dos_textos(conteudo: dict[str, str]) -> dict[str, str]:
    """A impressão digital que os arquivos teriam, gravados por gravar_conteudo (planilha online)."""
    return {nome: hashlib.sha256(conteudo[nome].encode("utf-8")).hexdigest() for nome in sorted(COLUNAS)}


def chave_da_base(arquivos: dict[str, str]) -> str:
    """Uma impressão digital só para a base inteira: o SHA-256 das impressões dos 4 arquivos."""
    return hashlib.sha256(json.dumps(arquivos, sort_keys=True).encode("utf-8")).hexdigest()


def _texto(arquivo: Path) -> str:
    try:
        return arquivo.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise ErroDeImportacao(f"{arquivo.name} não está em UTF-8. O arquivo precisa ser {FORMATO}.") from None


def ler_conteudo(pasta: Path) -> dict[str, str]:
    """O texto dos 4 arquivos, sem nenhuma alteração (gravado de volta, dá os mesmos bytes)."""
    return {nome: _texto(pasta / nome) for nome in sorted(COLUNAS)}


def gravar_conteudo(conteudo: dict[str, str], pasta: Path) -> None:
    """O caminho inverso de ler_conteudo: os mesmos bytes, então a mesma impressão digital."""
    for nome in COLUNAS:
        if nome not in conteudo:
            raise ErroDeImportacao(f"A base guardada não tem o arquivo {nome}.")
        (pasta / nome).write_bytes(conteudo[nome].encode("utf-8"))


def linha_csv(valores: dict[str, str], colunas: list[str]) -> str:
    """Uma linha no formato do dicionário (ponto e vírgula), com aspas só se o valor precisar."""
    saida = io.StringIO()
    csv.writer(saida, delimiter=";", lineterminator="\r\n").writerow([valores.get(c, "") for c in colunas])
    return saida.getvalue()


def juntar_registros(pasta: Path, registros: list[RegistroManual], destino: Path) -> Path:
    """
    Copia os 4 arquivos para o destino e acrescenta, no fim de cada um, as linhas adicionadas pela
    tela, na ordem em que foram adicionadas. As colunas seguem o cabeçalho do próprio arquivo.
    """
    for nome in COLUNAS:
        texto = _texto(pasta / nome)
        linhas = [r for r in registros if r.arquivo == nome]
        if linhas:
            cabecalho = next(csv.reader(io.StringIO(texto.lstrip("\ufeff")), delimiter=";"), [])
            if texto and not texto.endswith(("\n", "\r")):
                texto += "\r\n"
            texto += "".join(linha_csv(r.valores, cabecalho) for r in linhas)
        (destino / nome).write_bytes(texto.encode("utf-8"))
    return destino


def _processar_pasta(pasta: Path, periodo: Periodo | None) -> tuple[BaseTratada, dict]:
    cadastro = ler_cadastro(pasta)
    entradas = ler_producao(pasta, cadastro.avisos)
    if periodo is None:
        periodo = inferir_periodo([d for d, _ in (ler_data(e.data) for e in entradas) if d])
    tratamento = tratar(entradas, cadastro, periodo)
    fichas = resumir_fichas(tratamento.lancamentos, tratamento.prioridades, periodo)
    return BaseTratada(str(pasta), {}, periodo, cadastro, tratamento), fichas


def processar(pasta: Path, periodo: Periodo | None = None,
              registros: list[RegistroManual] = ()) -> tuple[BaseTratada, dict]:
    """Extrai e transforma, sem gravar nada. Usado pela importação e pelos testes."""
    arquivos = impressao_digital(pasta)
    if registros:
        with TemporaryDirectory() as temporaria:
            base, fichas = _processar_pasta(juntar_registros(pasta, list(registros), Path(temporaria)), periodo)
    else:
        base, fichas = _processar_pasta(pasta, periodo)
    base.origem = str(pasta)
    base.arquivos = arquivos
    base.conteudo = ler_conteudo(pasta)
    base.registros_manuais = len(registros)
    return base, fichas


class ImportacaoService:
    def __init__(self, repositorio: RepositorioDeImportacao) -> None:
        self._repositorio = repositorio

    def importar(self, pasta: Path, periodo: Periodo | None = None, origem: str | None = None) -> ResultadoImportacao:
        """
        origem: de onde veio a base (por padrão, a pasta); a tela informa quem enviou.
        Os registros adicionados pela tela nesta mesma base (mesma impressão digital) entram juntos.
        """
        return self._importar(pasta, periodo, origem)[0]

    def _importar(self, pasta: Path, periodo: Periodo | None, origem: str | None):
        registros = self._repositorio.registros_da_base(chave_da_base(impressao_digital(pasta)))
        base, fichas = processar(pasta, periodo, registros)
        if origem:
            base.origem = origem
        id_importacao = self._repositorio.substituir_base(base)
        return self._resumo(id_importacao, base, fichas), base

    @staticmethod
    def _resumo(id_importacao: int, base: BaseTratada, fichas: dict) -> ResultadoImportacao:
        lancs = base.tratamento.lancamentos
        return ResultadoImportacao(
            id_importacao=id_importacao,
            periodo=base.periodo,
            total_linhas=sum(not l.gerado for l in lancs),
            inseridos=sum(l.gerado for l in lancs),
            descartadas=sum(l.descartado for l in lancs),
            sinalizadas=sum(l.sinalizado for l in lancs),
            ocorrencias_por_regra=dict(sorted(Counter(o.regra for l in lancs for o in l.ocorrencias).items())),
            fichas_por_situacao=dict(Counter(r.situacao for r in fichas.values())),
            inconsistencias=verificar_coerencia(fichas),
            avisos=base.cadastro.avisos,
            registros_manuais=base.registros_manuais,
        )

    def adicionar(self, registro: RegistroManual):
        """
        Guarda uma linha adicionada pela tela na base em uso e trata a base de novo, com ela.
        A base é remontada a partir do texto guardado na importação: os mesmos bytes, a mesma
        impressão digital. Se não der os mesmos bytes, nada é gravado (a linha ficaria órfã).

        Devolve (resumo da importação, a linha nova já tratada). A linha nova é a última da produção
        (as linhas da tela entram no fim, na ordem em que foram adicionadas); para um colaborador, None.
        """
        guardada = self._repositorio.base_guardada()
        if guardada is None or not guardada.conteudo:
            raise ErroDeImportacao("Não há uma base em uso que possa receber registros. Escolha uma base "
                                   "na tela Bases (ou importe-a de novo) e tente outra vez.")
        with TemporaryDirectory() as temporaria:
            pasta = Path(temporaria)
            gravar_conteudo(guardada.conteudo, pasta)
            if impressao_digital(pasta) != guardada.arquivos:
                raise ErroDeImportacao("A base em uso não pôde ser remontada igual à original. "
                                       "Importe-a de novo na tela Bases.")
            self._repositorio.guardar_registro(chave_da_base(guardada.arquivos), registro)
            periodo = guardada.periodo if guardada.periodo.informado else None
            resultado, base = self._importar(pasta, periodo, guardada.origem)
        linha_nova = None
        if registro.arquivo == "producao.csv":
            do_arquivo = [l for l in base.tratamento.lancamentos if not l.gerado]
            linha_nova = max(do_arquivo, key=lambda l: l.linha, default=None)
        return resultado, linha_nova
