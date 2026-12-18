"""
bases.py: quantas bases o sistema tem e qual está em uso (ADR-0024). Sem Flask e sem banco.

- Base: uma pasta com os 4 CSVs do dicionário de dados. A pasta das bases
  (parametros.PASTA_DAS_BASES, database/dados) é a BASE PADRÃO do sistema: é a que o comando
  `python -m database.seeds.importar` carrega quando não recebe --pasta. Cada subpasta dela com os
  CSVs é outra base (a base de teste fica em database/dados/base-de-teste).
- Nome e descrição: o título e o primeiro parágrafo do LEIAME.md da pasta; sem ele, o nome da pasta.
- Em uso: a base importada no banco, que todas as telas usam. Ela é reconhecida pela impressão
  digital (SHA-256) dos 4 arquivos, guardada em cada importação desde a Meta 03: se um único byte
  mudou, é outra base. Uma base enviada pela tela fica em uso, mas não entra na lista.

A tela só mostra caminhos dentro do projeto (database/dados/...), nunca o caminho completo do
computador.
"""
import csv
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from backend.services.importacao_service import BaseTratada, impressao_digital
from backend.services.tratamento import Periodo, inferir_periodo, ler_data
from backend.validators.csv_schemas import COLUNAS

LEIAME = "LEIAME.md"
PRODUCAO = "producao.csv"
CHAVE_DA_PADRAO = "."   # a própria pasta das bases, no formulário "Usar esta base"


@dataclass(frozen=True)
class BaseDisponivel:
    chave: str                     # identifica a base no formulário: "." ou o nome da subpasta
    nome: str
    descricao: str
    pasta: str                     # para mostrar: database/dados/base-de-teste
    padrao: bool                   # a base padrão do sistema (a pasta das bases)
    arquivos: dict[str, str]       # nome do arquivo -> SHA-256; vazio se falta algum arquivo
    faltam: list[str]              # arquivos do dicionário que não estão na pasta
    linhas_de_producao: int | None
    periodo: Periodo | None        # inferido como na importação (as semanas com lançamentos)
    problema: str | None = None    # o arquivo de produção não pôde ser lido
    em_uso: bool = False

    @property
    def completa(self) -> bool:
        return not self.faltam and self.problema is None


@dataclass(frozen=True)
class BaseEmUso:
    nome: str                      # o nome da base da lista; fora da lista, a origem gravada
    origem: str                    # de onde veio, como a importação gravou (sem o caminho completo)
    periodo: Periodo
    importada_em: datetime | None
    base: BaseDisponivel | None    # a base da lista com a mesma impressão digital, se houver


@dataclass(frozen=True)
class Bases:
    lista: list[BaseDisponivel]
    em_uso: BaseEmUso | None
    pasta_padrao: str              # o parâmetro do sistema (PASTA_DAS_BASES), para mostrar
    avisos: list[str] = field(default_factory=list)

    @property
    def quantidade(self) -> int:
        """Bases que podem ser usadas (com os 4 arquivos)."""
        return sum(b.completa for b in self.lista)

    @property
    def padrao(self) -> BaseDisponivel | None:
        return next((b for b in self.lista if b.padrao), None)

    def pela_chave(self, chave: str) -> BaseDisponivel | None:
        return next((b for b in self.lista if b.chave == chave), None)


def mostrar_caminho(caminho: Path | str, raiz: Path) -> str:
    """Caminho relativo à raiz do projeto (database/dados); fora dela, só o nome da pasta."""
    caminho = Path(caminho)
    try:
        return caminho.resolve().relative_to(raiz.resolve()).as_posix()
    except ValueError:
        return caminho.name or str(caminho)


def _leiame(pasta: Path) -> tuple[str | None, str]:
    """Título (linha "# ...") e primeiro parágrafo do LEIAME.md, se existir."""
    arquivo = pasta / LEIAME
    if not arquivo.is_file():
        return None, ""
    titulo, paragrafo = None, []
    for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():  # só um texto de apoio
        texto = linha.strip()
        if titulo is None:
            if texto.startswith("# "):
                titulo = texto[2:].strip()
            continue
        if not texto:
            if paragrafo:
                break
            continue
        if texto.startswith(("#", "```", "|", "-")):
            break
        paragrafo.append(texto.replace("`", "").replace("**", ""))
    return titulo, " ".join(paragrafo)


def _producao(arquivo: Path) -> tuple[int | None, Periodo | None, str | None]:
    """Quantas linhas e qual período: a mesma regra da importação, sem tratar a base inteira."""
    try:
        with arquivo.open(encoding="utf-8-sig", newline="") as f:
            leitor = csv.DictReader(f, delimiter=";")
            if "data" not in (leitor.fieldnames or []):
                return None, None, f"{PRODUCAO} sem a coluna data"
            datas = [ler_data(linha.get("data") or "")[0] for linha in leitor]
    except (UnicodeDecodeError, csv.Error, OSError):
        return None, None, f"{PRODUCAO} não pôde ser lido (precisa ser CSV em UTF-8, separado por ponto e vírgula)"
    validas = [d for d in datas if d]
    return len(datas), (inferir_periodo(validas) if validas else None), None


def _base(pasta: Path, chave: str, padrao: bool, raiz: Path) -> BaseDisponivel:
    titulo, descricao = _leiame(pasta)
    faltam = [nome for nome in sorted(COLUNAS) if not (pasta / nome).is_file()]
    linhas, periodo, problema = (None, None, None) if PRODUCAO in faltam else _producao(pasta / PRODUCAO)
    return BaseDisponivel(
        chave=chave, nome=titulo or pasta.name, descricao=descricao, pasta=mostrar_caminho(pasta, raiz),
        padrao=padrao, arquivos={} if faltam else impressao_digital(pasta), faltam=faltam,
        linhas_de_producao=linhas, periodo=periodo, problema=problema,
    )


def listar_bases(pasta_das_bases: Path, raiz: Path) -> list[BaseDisponivel]:
    """A base padrão (a própria pasta) e cada subpasta que tenha pelo menos um dos 4 CSVs."""
    bases = [_base(pasta_das_bases, CHAVE_DA_PADRAO, True, raiz)] if pasta_das_bases.is_dir() else []
    if pasta_das_bases.is_dir():
        for sub in sorted(p for p in pasta_das_bases.iterdir() if p.is_dir()):
            if any((sub / nome).is_file() for nome in COLUNAS):
                bases.append(_base(sub, sub.name, False, raiz))
    return bases


def bases_do_sistema(pasta_das_bases: Path, raiz: Path, importada: BaseTratada | None) -> Bases:
    """A lista de bases, com a que está em uso marcada (pela impressão digital)."""
    lista = listar_bases(pasta_das_bases, raiz)
    em_uso = None
    avisos = []
    if importada is not None:
        lista = [replace(b, em_uso=bool(b.arquivos) and b.arquivos == importada.arquivos) for b in lista]
        igual = next((b for b in lista if b.em_uso), None)
        origem = _origem(importada.origem, raiz)
        em_uso = BaseEmUso(igual.nome if igual else origem, origem, importada.periodo, importada.realizada_em, igual)
        if igual is None:
            avisos.append("A base em uso não está na lista: foi enviada pela tela ou veio de outra pasta, ou os "
                          "arquivos da pasta mudaram depois da importação. Para guardá-la na lista, salve os 4 "
                          f"arquivos numa subpasta de {mostrar_caminho(pasta_das_bases, raiz)}.")
    return Bases(lista, em_uso, mostrar_caminho(pasta_das_bases, raiz), avisos)


def _origem(origem: str, raiz: Path) -> str:
    """A origem gravada na importação, sem o caminho completo do computador."""
    caminho = Path(origem)
    if caminho.is_absolute() or caminho.exists():
        return f"pasta {mostrar_caminho(caminho, raiz)}"
    return origem
