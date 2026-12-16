"""
relatorios_controller.py: atende o gerador de relatório e o CSV (ADR-0019).

Camada: CONTROLLER. Sem regra de negócio. Para cada requisição:
  1. lê os filtros e os assuntos marcados da URL e confere o formato (validators/filtros_schemas.py);
  2. confere a permissão de cada assunto pedido (ADR-0018): um assunto proibido dá 403,
     mesmo digitado direto no endereço;
  3. pede o relatório ao RelatoriosService;
  4. escolhe a resposta: a página (formulário + relatório), o arquivo CSV ou a mensagem de erro.

O repositório dos indicadores vem de app.extensions (CHAVE_REPOSITORIO_DE_INDICADORES):
na aplicação, é o do banco; nos testes de rota, pode ser um que lê os CSVs, sem banco.
"""
from flask import Response, abort, current_app, g, render_template, request
from pydantic import ValidationError

from backend.server.acesso import verificar_permissao
from backend.server.sessao import obter_sessao
from backend.services import acesso
from backend.services.indicadores_service import FiltroInvalido, IndicadoresService, SemBaseImportada
from backend.services.relatorios import SECOES
from backend.services.relatorios_service import Filtros, RelatoriosService
from backend.validators.filtros_schemas import ROTULOS, FiltrosEntrada

CHAVE_REPOSITORIO_DE_INDICADORES = "repositorio_de_indicadores"
HTTP_PEDIDO_INVALIDO = 400
CAMPOS_DE_FILTRO = ("inicio", "fim", "atividade", "equipe", "pessoa")
PEDIU_O_RELATORIO = "gerar"   # campo escondido do formulário: o botão "Gerar relatório" foi usado


def _servico() -> RelatoriosService:
    repositorio = current_app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES](obter_sessao())
    return RelatoriosService(IndicadoresService(repositorio))


def _pode(permissao: str) -> bool:
    return acesso.pode(g.usuario.perfil, permissao)


def _ler_filtros() -> tuple[Filtros, str | None]:
    valores = {campo: request.args.get(campo, "") for campo in CAMPOS_DE_FILTRO}
    try:
        entrada = FiltrosEntrada(**valores, secao=request.args.getlist("secao"))
    except ValidationError as erro:
        campo = str(erro.errors()[0]["loc"][0])
        return Filtros(), f"Valor inválido no filtro \"{ROTULOS.get(campo, campo)}\". Confira o que foi digitado."
    dados = entrada.model_dump()
    return Filtros(secoes=tuple(dados.pop("secao")), **dados), None


def _filtros_preenchidos() -> dict[str, str]:
    """Os filtros da URL, para o formulário voltar preenchido e para os links de CSV."""
    return {campo: request.args[campo] for campo in CAMPOS_DE_FILTRO if request.args.get(campo)}


def gerar():
    pediu = PEDIU_O_RELATORIO in request.args or "secao" in request.args
    filtros, erro = _ler_filtros()
    if pediu and erro is None:
        for nome in filtros.secoes:
            if nome in SECOES:
                verificar_permissao(SECOES[nome].permissao)
    servico = _servico()
    secoes = servico.secoes(_pode)
    marcadas = set(request.args.getlist("secao")) if pediu else {s.nome for s in secoes if s.marcada}
    dados = {"secoes": secoes, "marcadas": marcadas, "gerado": None, "opcoes": None, "erro": erro,
             "sem_base": None, "args": _filtros_preenchidos(), "pode_exportar": _pode(acesso.EXPORTAR)}
    try:
        dados["opcoes"] = servico.opcoes()
        if pediu and erro is None:
            dados["gerado"] = servico.gerar(filtros, _pode)
    except SemBaseImportada as falta:
        dados["sem_base"] = str(falta)
    except FiltroInvalido as invalido:
        dados["erro"] = str(invalido)
    status = HTTP_PEDIDO_INVALIDO if dados["erro"] else 200
    return render_template("gerador.html", **dados), status


def exportar(nome: str, indice: int):
    secao = SECOES.get(nome)
    if secao is None:
        abort(404)
    verificar_permissao(secao.permissao)
    verificar_permissao(acesso.EXPORTAR)
    filtros, erro = _ler_filtros()
    if erro:
        abort(HTTP_PEDIDO_INVALIDO)
    try:
        relatorio = _servico().relatorio(nome, filtros, _pode)
    except (SemBaseImportada, FiltroInvalido):
        abort(HTTP_PEDIDO_INVALIDO)
    if not 0 <= indice < len(relatorio.tabelas):
        abort(404)
    tabela = relatorio.tabelas[indice]
    return Response(tabela.csv(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{secao.nome}-{tabela.nome}.csv"'})
