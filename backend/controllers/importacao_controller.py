"""
importacao_controller.py: a tela Bases (ADR-0020 e ADR-0024).

Camada: CONTROLLER. Três ações, todas só do perfil Gestor (permissão `importar`, conferida na rota):
- bases(): quantas bases o sistema tem, qual está em uso e qual é a padrão (o parâmetro
  PASTA_DAS_BASES), com o formulário de envio;
- usar_base(): importa uma base da lista, que passa a ser a base em uso. É a mesma importação do
  comando `python -m database.seeds.importar --pasta ...`: trata os dados e SUBSTITUI a base inteira;
- importar(): recebe os 4 CSVs pela tela (ADR-0020), grava numa pasta temporária com os nomes do
  dicionário e chama o ImportacaoService. GET /importar leva à tela Bases.

Segurança:
- "Usar esta base" recebe só a CHAVE de uma base da lista (o nome da subpasta), conferida contra a
  lista montada pelo próprio servidor: ninguém escolhe um caminho qualquer do computador;
- no envio, o nome que vem do navegador é ignorado: cada arquivo é gravado com o nome fixo do campo
  (colaboradores.csv...), então ninguém escolhe onde o arquivo vai parar;
- o tamanho total do envio é limitado (TAMANHO_MAXIMO_DO_ENVIO_MB, no create_app);
- a pasta temporária é apagada logo depois da importação.

O repositório da importação vem de app.extensions (CHAVE_REPOSITORIO_DE_IMPORTACAO): na aplicação,
é o do banco; nos testes de rota, um falso, para não trocar a base do banco de teste. A pasta das
bases vem de apoio.pasta_das_bases(), que os testes trocam por uma pasta deles.

Planilha online (ADR-0026):
- conectar_planilha(), sincronizar_planilha() e desconectar_planilha(): só o Gestor (IMPORTAR, na
  rota). Recebem só o link (conectar); o servidor monta o endereço de download sozinho;
- verificar_planilha(): a conferência automática que as telas abertas fazem (interface.js), em JSON.
  Aberta aos dois perfis: não recebe nada de quem chama, só confere a planilha que o Gestor
  conectou. Não conta como atividade: a sessão expira do mesmo jeito (server/acesso.py).
A função que baixa a planilha vem de app.extensions (CHAVE_BAIXAR_PLANILHA): na aplicação, a que usa
a internet (repositories/google_planilhas.py); nos testes, uma falsa.
"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import current_app, g, jsonify, redirect, render_template, request, url_for
from pydantic import ValidationError
from werkzeug.exceptions import RequestEntityTooLarge

from backend.config import parametros as P
from backend.controllers.apoio import HTTP_PEDIDO_INVALIDO, RAIZ_DO_PROJETO, indicadores, pasta_das_bases, planilha
from backend.server.sessao import obter_sessao
from backend.services.bases import Bases, bases_do_sistema
from backend.services.importacao_service import ImportacaoService
from backend.services.indicadores_service import SemBaseImportada
from backend.services.leitura_csv import FORMATO, ErroDeImportacao
from backend.services.planilha_online import ABAS, ErroDaPlanilha, PlanilhaOnlineService
from backend.services.relatorios import SITUACOES_DAS_FICHAS
from backend.services.tratamento import Periodo
from backend.validators.telas_schemas import ImportacaoEntrada

CHAVE_REPOSITORIO_DE_IMPORTACAO = "repositorio_de_importacao"
CHAVE_BAIXAR_PLANILHA = "baixar_planilha"
HTTP_GRANDE_DEMAIS = 413
ARQUIVOS_ILEGIVEIS = f"Os arquivos precisam ser {FORMATO}."
# Campo do formulário -> nome do arquivo que a importação espera (dicionário de dados).
ARQUIVOS = {
    "colaboradores": "colaboradores.csv",
    "tipos_atividade": "tipos_atividade.csv",
    "producao": "producao.csv",
    "ausencias": "ausencias.csv",
}


def _bases() -> Bases:
    """A lista de bases, com a em uso marcada. Lida depois da importação, já mostra a nova base."""
    try:
        importada = indicadores().base()
    except SemBaseImportada:
        importada = None
    return bases_do_sistema(pasta_das_bases(), RAIZ_DO_PROJETO, importada)


def _pagina(status: int = 200, **dados):
    dados.setdefault("erro", None)
    dados.setdefault("resultado", None)
    dados.setdefault("usada", None)
    dados.setdefault("sincronizacao", None)
    return render_template("bases.html", arquivos=ARQUIVOS, limite_mb=P.TAMANHO_MAXIMO_DO_ENVIO_MB,
                           situacoes=SITUACOES_DAS_FICHAS, bases=_bases(), planilha=_planilha().situacao(),
                           abas_da_planilha=list(ABAS),
                           **dados), status


def _importacao() -> ImportacaoService:
    return ImportacaoService(current_app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO](obter_sessao()))


def _importar(pasta: Path, periodo: Periodo | None, origem: str):
    return _importacao().importar(pasta, periodo, origem=origem)


def _planilha() -> PlanilhaOnlineService:
    return PlanilhaOnlineService(planilha(), current_app.extensions[CHAVE_BAIXAR_PLANILHA], _importacao())


def _base_mudou() -> None:
    """Depois de uma importação, as peças desta resposta (tela, sino) leem a base nova."""
    g.pop("indicadores", None)
    g.pop("planilha_em_uso", None)


def bases():
    return _pagina()


def usar_base():
    chave = request.form.get("base", "")
    escolhida = bases_do_sistema(pasta_das_bases(), RAIZ_DO_PROJETO, None).pela_chave(chave)
    if escolhida is None:
        return _pagina(HTTP_PEDIDO_INVALIDO, erro="Essa base não está na lista. Escolha uma das bases abaixo.")
    if not escolhida.completa:
        falta = ", ".join(escolhida.faltam) or escolhida.problema
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A base \"{escolhida.nome}\" não pode ser usada: {falta}.")
    pasta = pasta_das_bases() if escolhida.padrao else pasta_das_bases() / escolhida.chave
    try:
        resultado = _importar(pasta, None, f"{escolhida.nome}, escolhida na tela Bases por {g.usuario.login}")
    except (UnicodeDecodeError, csv.Error):
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A base não foi trocada. {ARQUIVOS_ILEGIVEIS}")
    except (ErroDeImportacao, ValueError) as erro:  # ValueError: nenhuma data válida para o período
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A base não foi trocada. {erro}")
    return _pagina(resultado=resultado, usada=escolhida.nome)


def importar():
    if request.method == "GET":
        return redirect(url_for("acompanhamento.bases"))
    try:
        enviados = request.files
        formulario = request.form
    except RequestEntityTooLarge:
        return _pagina(HTTP_GRANDE_DEMAIS, erro=f"Os arquivos passam de {P.TAMANHO_MAXIMO_DO_ENVIO_MB} MB.")
    faltando = [nome for campo, nome in ARQUIVOS.items() if not enviados.get(campo) or not enviados[campo].filename]
    if faltando:
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"Escolha os 4 arquivos. Faltou: {', '.join(faltando)}.")
    try:
        entrada = ImportacaoEntrada(inicio=formulario.get("inicio", ""), fim=formulario.get("fim", ""))
    except ValidationError as erro:
        mensagem = erro.errors()[0]["msg"].removeprefix("Value error, ")
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"Período inválido: {mensagem}")
    periodo = Periodo(entrada.inicio, entrada.fim) if entrada.inicio else None

    try:
        with TemporaryDirectory() as pasta:
            for campo, nome in ARQUIVOS.items():
                enviados[campo].save(Path(pasta) / nome)
            resultado = _importar(Path(pasta), periodo, f"enviada pela tela por {g.usuario.login}")
    except (UnicodeDecodeError, csv.Error):  # antes do ValueError, do qual o UnicodeDecodeError é um tipo
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A base não foi trocada. {ARQUIVOS_ILEGIVEIS}")
    except (ErroDeImportacao, ValueError) as erro:  # ValueError: nenhuma data válida para o período
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A base não foi trocada. {erro}")
    return _pagina(resultado=resultado)


# --- Planilha online (ADR-0026) ------------------------------------------------------------
def _resposta_da_sincronizacao(sincronizacao):
    if sincronizacao.situacao == "atualizada":
        _base_mudou()
        return _pagina(resultado=sincronizacao.resultado, usada="Planilha online", sincronizacao=sincronizacao)
    status = HTTP_PEDIDO_INVALIDO if sincronizacao.situacao == "erro" else 200
    return _pagina(status, sincronizacao=sincronizacao)


def conectar_planilha():
    try:
        sincronizacao = _planilha().conectar(request.form.get("link", ""), g.usuario.login)
    except ErroDaPlanilha as erro:
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A planilha não foi conectada. {erro}")
    return _resposta_da_sincronizacao(sincronizacao)


def sincronizar_planilha():
    """'Sincronizar agora' e 'Usar esta base': baixa e importa, mesmo sem mudança."""
    return _resposta_da_sincronizacao(_planilha().sincronizar(forcar=True))


def desconectar_planilha():
    _planilha().desconectar()
    _base_mudou()
    return _pagina()


def verificar_planilha():
    """A conferência automática (JSON). 'atualizada' faz a tela aberta recarregar."""
    sincronizacao = _planilha().sincronizar(forcar=False)
    return jsonify({"situacao": sincronizacao.situacao, "mensagem": sincronizacao.mensagem})
