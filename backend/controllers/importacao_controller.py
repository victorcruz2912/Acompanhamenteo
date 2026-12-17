"""
importacao_controller.py: a tela de importação dos dados (ADR-0020).

Camada: CONTROLLER. Faz pela tela o mesmo que o comando `python -m database.seeds.importar`:
recebe os 4 CSVs, grava numa pasta temporária com os nomes do dicionário e chama o
ImportacaoService, que trata os dados e SUBSTITUI a base inteira. Só o perfil Gestor
(permissão `importar`, conferida na rota).

Segurança:
- o nome que vem do navegador é ignorado: cada arquivo é gravado com o nome fixo do campo
  (colaboradores.csv...), então ninguém escolhe onde o arquivo vai parar;
- o tamanho total do envio é limitado (TAMANHO_MAXIMO_DO_ENVIO_MB, no create_app);
- a pasta temporária é apagada logo depois da importação.

O repositório da importação vem de app.extensions (CHAVE_REPOSITORIO_DE_IMPORTACAO): na
aplicação, é o do banco; nos testes de rota, um falso, para não trocar a base do banco de teste.
"""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import current_app, g, render_template, request
from pydantic import ValidationError
from werkzeug.exceptions import RequestEntityTooLarge

from backend.config.parametros import TAMANHO_MAXIMO_DO_ENVIO_MB
from backend.controllers.apoio import HTTP_PEDIDO_INVALIDO
from backend.server.sessao import obter_sessao
from backend.services.importacao_service import ImportacaoService
from backend.services.leitura_csv import ErroDeImportacao
from backend.services.relatorios import SITUACOES_DAS_FICHAS
from backend.services.tratamento import Periodo
from backend.validators.telas_schemas import ImportacaoEntrada

CHAVE_REPOSITORIO_DE_IMPORTACAO = "repositorio_de_importacao"
HTTP_GRANDE_DEMAIS = 413
# Campo do formulário -> nome do arquivo que a importação espera (dicionário de dados).
ARQUIVOS = {
    "colaboradores": "colaboradores.csv",
    "tipos_atividade": "tipos_atividade.csv",
    "producao": "producao.csv",
    "ausencias": "ausencias.csv",
}


def _pagina(status: int = 200, **dados):
    dados.setdefault("erro", None)
    dados.setdefault("resultado", None)
    return render_template("importar.html", arquivos=ARQUIVOS, limite_mb=TAMANHO_MAXIMO_DO_ENVIO_MB,
                           situacoes=SITUACOES_DAS_FICHAS, **dados), status


def importar():
    if request.method == "GET":
        return _pagina()
    try:
        enviados = request.files
        formulario = request.form
    except RequestEntityTooLarge:
        return _pagina(HTTP_GRANDE_DEMAIS, erro=f"Os arquivos passam de {TAMANHO_MAXIMO_DO_ENVIO_MB} MB.")
    faltando = [nome for campo, nome in ARQUIVOS.items() if not enviados.get(campo) or not enviados[campo].filename]
    if faltando:
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"Escolha os 4 arquivos. Faltou: {', '.join(faltando)}.")
    try:
        entrada = ImportacaoEntrada(inicio=formulario.get("inicio", ""), fim=formulario.get("fim", ""))
    except ValidationError as erro:
        mensagem = erro.errors()[0]["msg"].removeprefix("Value error, ")
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"Período inválido: {mensagem}")
    periodo = Periodo(entrada.inicio, entrada.fim) if entrada.inicio else None

    repositorio = current_app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO](obter_sessao())
    try:
        with TemporaryDirectory() as pasta:
            for campo, nome in ARQUIVOS.items():
                enviados[campo].save(Path(pasta) / nome)
            resultado = ImportacaoService(repositorio).importar(Path(pasta), periodo,
                                                                origem=f"enviada pela tela por {g.usuario.login}")
    except ErroDeImportacao as erro:
        return _pagina(HTTP_PEDIDO_INVALIDO, erro=f"A base não foi trocada. {erro}")
    except (UnicodeDecodeError, csv.Error):
        return _pagina(HTTP_PEDIDO_INVALIDO, erro="A base não foi trocada. Os arquivos precisam ser CSV em UTF-8, "
                                                  "separados por ponto e vírgula, como os do dicionário de dados.")
    return _pagina(resultado=resultado)
