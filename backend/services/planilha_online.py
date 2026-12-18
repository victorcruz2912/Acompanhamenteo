"""
planilha_online.py: a planilha do Google Planilhas como base do sistema (ADR-0026). Sem Flask e sem banco.

A planilha segue o padrão da base: 4 abas com os nomes dos arquivos do dicionário (colaboradores,
tipos_atividade, producao e ausencias), cada uma com o cabeçalho na linha 1 e as mesmas colunas dos
CSVs. O caminho é o mesmo de uma base em pasta:

    baixar o .xlsx -> cada aba vira o texto de um CSV -> a impressão digital mudou?
    -> se mudou: ImportacaoService.importar (as mesmas regras de tratamento)

- extrair_id(link): o identificador da planilha, tirado do link de compartilhamento;
- planilha_para_csv(conteudo): as 4 abas viram CSVs no formato do dicionário. O Google entrega
  datas e horas já como datas (o que ele reconhece): elas voltam ao formato da base (aaaa-mm-dd e
  hh:mm). O que ele não reconhece chega como texto e passa pelas mesmas regras;
- PlanilhaOnlineService: conectar, sincronizar (conferir se mudou e importar) e desconectar.
  "Em uso" quer dizer que a base em uso é a última versão importada da planilha (mesma impressão
  digital): se o Gestor escolhe outra base, a sincronização para sozinha.
"""
import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from backend.config import parametros as P
from backend.services.importacao_service import (
    ImportacaoService, ResultadoImportacao, gravar_conteudo, impressao_dos_textos,
)
from backend.services.leitura_csv import ErroDeImportacao
from backend.validators.csv_schemas import COLUNAS

LINK = re.compile(r"^https://docs\.google\.com/spreadsheets/(?:u/\d+/)?d/([A-Za-z0-9_-]{20,100})(?:[/?#].*)?$")
IDENTIFICADOR = re.compile(r"^[A-Za-z0-9_-]{20,100}$")
ABAS = {nome.removesuffix(".csv"): nome for nome in sorted(COLUNAS)}   # "producao" -> "producao.csv"
LINK_INVALIDO = ("O link não é de uma planilha do Google Planilhas. No Google Planilhas, clique em Compartilhar > "
                 "Copiar link e cole aqui (o endereço começa com https://docs.google.com/spreadsheets/d/).")


class ErroDaPlanilha(Exception):
    """A planilha não pôde ser baixada ou lida. A mensagem é para a tela (sem o link)."""


def extrair_id(link: str) -> str | None:
    texto = (link or "").strip()
    encontrado = LINK.match(texto)
    if encontrado:
        return encontrado.group(1)
    return texto if IDENTIFICADOR.match(texto) else None


def mascarar(id_planilha: str) -> str:
    """Para mostrar na tela sem entregar o acesso: só o começo e o fim do identificador."""
    return f"{id_planilha[:4]}…{id_planilha[-4:]}" if len(id_planilha) > 8 else "…"


def _texto(valor) -> str:
    """Um valor da célula como o texto que estaria no CSV."""
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.date().isoformat() if valor.time() == time(0, 0) else valor.strftime("%Y-%m-%d %H:%M")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, time):
        return valor.strftime("%H:%M:%S" if valor.second else "%H:%M")
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def _aba_para_csv(aba) -> str:
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    largura = None
    for linha in aba.iter_rows(values_only=True):
        textos = [_texto(v) for v in linha]
        if largura is None:                       # o cabeçalho: sem as colunas vazias do fim
            textos = [t.strip() for t in textos]
            while textos and not textos[-1]:
                textos.pop()
            largura = len(textos)
        else:
            textos = (textos + [""] * largura)[:largura]
            if not any(t.strip() for t in textos):    # linha vazia (formatada, mas sem dados)
                continue
        escritor.writerow(textos)
    return "\ufeff" + saida.getvalue()          # com BOM, como os CSVs da base


def planilha_para_csv(conteudo: bytes) -> dict[str, str]:
    """O texto dos 4 CSVs, um por aba. As abas são achadas pelo nome, sem diferença de maiúsculas."""
    try:
        livro = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    except Exception:   # zip corrompido, formato desconhecido...: a mensagem é a mesma
        raise ErroDaPlanilha("O arquivo baixado não é uma planilha válida.") from None
    try:
        abas = {nome.strip().lower(): nome for nome in livro.sheetnames}
        faltam = [aba for aba in ABAS if aba not in abas]
        if faltam:
            raise ErroDaPlanilha(f"Faltam abas na planilha: {', '.join(faltam)}. Ela precisa das 4 abas, com os "
                                 f"nomes dos arquivos do dicionário: {', '.join(ABAS)}.")
        return {arquivo: _aba_para_csv(livro[abas[aba]]) for aba, arquivo in ABAS.items()}
    finally:
        livro.close()


@dataclass(frozen=True)
class Sincronizacao:
    situacao: str     # sem-planilha | fora-de-uso | cedo | sem-mudanca | atualizada | erro
    mensagem: str
    resultado: ResultadoImportacao | None = None


@dataclass(frozen=True)
class SituacaoDaPlanilha:
    """O que a tela Bases mostra da planilha conectada."""

    identificador: str            # mascarado
    em_uso: bool
    conectada_por: str
    conectada_em: datetime
    verificada_em: datetime | None
    atualizada_em: datetime | None
    erro: str | None


class PlanilhaOnlineService:
    """
    repositorio: carregar(), arquivos_em_uso(), conectar(), desconectar() e registrar()
    (repositories/planilha_online_repository.py); baixar: id -> bytes do .xlsx
    (repositories/google_planilhas.py); importacao: o ImportacaoService de sempre.
    """

    def __init__(self, repositorio, baixar, importacao: ImportacaoService, agora=None) -> None:
        self._repositorio = repositorio
        self._baixar = baixar
        self._importacao = importacao
        self._agora = agora or (lambda: datetime.now().astimezone())

    def _em_uso(self, planilha) -> bool:
        return bool(planilha.arquivos) and dict(planilha.arquivos) == (self._repositorio.arquivos_em_uso() or {})

    def situacao(self) -> SituacaoDaPlanilha | None:
        planilha = self._repositorio.carregar()
        if planilha is None:
            return None
        return SituacaoDaPlanilha(mascarar(planilha.id_planilha), self._em_uso(planilha), planilha.conectada_por,
                                  planilha.conectada_em, planilha.verificada_em, planilha.atualizada_em, planilha.erro)

    def conectar(self, link: str, login: str) -> Sincronizacao:
        """Baixa ANTES de gravar: um link errado ou fechado não muda nada."""
        id_planilha = extrair_id(link)
        if id_planilha is None:
            raise ErroDaPlanilha(LINK_INVALIDO)
        textos = planilha_para_csv(self._baixar(id_planilha))
        planilha = self._repositorio.conectar(id_planilha, login, self._agora())
        return self._importar(planilha, textos)

    def desconectar(self) -> None:
        """A base em uso continua a mesma (os dados ficam); só a conferência automática para."""
        self._repositorio.desconectar()

    def sincronizar(self, forcar: bool = False) -> Sincronizacao:
        """
        Sem forcar (a conferência automática das telas): só com a planilha em uso, no máximo uma
        vez a cada meio intervalo, e só importa se a impressão digital mudou.
        Com forcar ("Sincronizar agora" e "Usar esta base"): baixa e importa de qualquer jeito.
        """
        planilha = self._repositorio.carregar()
        if planilha is None:
            return Sincronizacao("sem-planilha", "Nenhuma planilha online conectada.")
        if not forcar and not self._em_uso(planilha):
            return Sincronizacao("fora-de-uso", "A base em uso não é a planilha online.")
        agora = self._agora()
        if (not forcar and planilha.verificada_em is not None
                and (agora - planilha.verificada_em).total_seconds() < P.SEGUNDOS_ENTRE_VERIFICACOES / 2):
            return Sincronizacao("cedo", "A planilha foi conferida há poucos segundos.")
        try:
            textos = planilha_para_csv(self._baixar(planilha.id_planilha))
        except ErroDaPlanilha as erro:
            self._repositorio.registrar(planilha, verificada_em=agora, erro=str(erro))
            return Sincronizacao("erro", str(erro))
        if not forcar and impressao_dos_textos(textos) == dict(planilha.arquivos):
            self._repositorio.registrar(planilha, verificada_em=agora, erro=None)
            return Sincronizacao("sem-mudanca", "A planilha não mudou desde a última conferência.")
        return self._importar(planilha, textos)

    def _importar(self, planilha, textos: dict[str, str]) -> Sincronizacao:
        agora = self._agora()
        try:
            with TemporaryDirectory() as temporaria:
                gravar_conteudo(textos, Path(temporaria))
                resultado = self._importacao.importar(
                    Path(temporaria), None, origem=f"planilha online (Google Planilhas), conectada por {planilha.conectada_por}")
        except (ErroDeImportacao, ValueError, csv.Error) as erro:   # ValueError: nenhuma data válida
            mensagem = f"A planilha não pôde ser usada: {erro} A base em uso não mudou."
            self._repositorio.registrar(planilha, verificada_em=agora, erro=mensagem)
            return Sincronizacao("erro", mensagem)
        self._repositorio.registrar(planilha, verificada_em=agora, atualizada_em=agora,
                                    arquivos=impressao_dos_textos(textos), erro=None)
        return Sincronizacao("atualizada", "A planilha foi lida e agora é a base em uso.", resultado)
