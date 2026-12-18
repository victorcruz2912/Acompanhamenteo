"""
importacao_service.py: coordena o ETL completo (extrair, transformar, carregar).

    ler os CSVs -> definir o período -> tratar (ADR-0011) -> resumir as fichas
    -> verificar a coerência -> gravar (via repositório) -> devolver um resumo

O service não sabe COMO os dados são gravados: recebe um repositório que cumpra
o contrato RepositorioDeImportacao (mesmo padrão do SaudeService). Nos testes,
um repositório falso permite verificar todo o processo sem banco.
"""
import hashlib
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from backend.services.fichas import resumir_fichas, verificar_coerencia
from backend.services.leitura_csv import Cadastro, ler_cadastro, ler_producao
from backend.validators.csv_schemas import COLUNAS
from backend.services.tratamento import Periodo, ResultadoTratamento, inferir_periodo, ler_data, tratar


@dataclass
class BaseTratada:
    """Tudo o que será gravado: cadastro, lançamentos tratados e metadados da carga."""

    origem: str
    arquivos: dict[str, str]  # nome do arquivo -> SHA-256 (impressão digital)
    periodo: Periodo
    cadastro: Cadastro
    tratamento: ResultadoTratamento
    realizada_em: datetime | None = None  # quando foi importada (só na base lida do banco)


class RepositorioDeImportacao(Protocol):
    def substituir_base(self, base: BaseTratada) -> int: ...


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


def impressao_digital(pasta: Path) -> dict[str, str]:
    """
    SHA-256 de cada um dos 4 arquivos do dicionário: prova qual base gerou os números. Se um único
    byte mudar, a impressão digital muda. A tela Bases usa a mesma conta para reconhecer a base em uso.
    """
    return {nome: hashlib.sha256((pasta / nome).read_bytes()).hexdigest() for nome in sorted(COLUNAS)}


def processar(pasta: Path, periodo: Periodo | None = None) -> tuple[BaseTratada, dict]:
    """Extrai e transforma, sem gravar nada. Usado pela importação e pelos testes."""
    cadastro = ler_cadastro(pasta)
    arquivos = impressao_digital(pasta)
    entradas = ler_producao(pasta)
    if periodo is None:
        periodo = inferir_periodo([d for d, _ in (ler_data(e.data) for e in entradas) if d])
    tratamento = tratar(entradas, cadastro, periodo)
    fichas = resumir_fichas(tratamento.lancamentos, tratamento.prioridades, periodo)
    return BaseTratada(str(pasta), arquivos, periodo, cadastro, tratamento), fichas


class ImportacaoService:
    def __init__(self, repositorio: RepositorioDeImportacao) -> None:
        self._repositorio = repositorio

    def importar(self, pasta: Path, periodo: Periodo | None = None, origem: str | None = None) -> ResultadoImportacao:
        """origem: de onde veio a base (por padrão, a pasta); a tela informa quem enviou."""
        base, fichas = processar(pasta, periodo)
        if origem:
            base.origem = origem
        lancs = base.tratamento.lancamentos
        id_importacao = self._repositorio.substituir_base(base)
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
        )