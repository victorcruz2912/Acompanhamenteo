"""
relatorios_controller.py: atende o gerador de relatório e o CSV (ADR-0019).

Camada: CONTROLLER. Sem regra de negócio. Para cada requisição:
  1. lê os filtros e os assuntos marcados da URL e confere o formato (validators/filtros_schemas.py);
  2. confere a permissão de cada assunto pedido (ADR-0018): um assunto proibido dá 403,
     mesmo digitado direto no endereço;
  3. pede o relatório ao RelatoriosService;
  4. escolhe a resposta: a página (formulário + relatório), o arquivo CSV ou a mensagem de erro.

O repositório dos indicadores vem de app.extensions (controllers/apoio.py).
"""
from flask import Response, abort, render_template, request

from backend.controllers.apoio import HTTP_PEDIDO_INVALIDO, indicadores, ler_entrada, preenchidos
from backend.controllers.apoio import pode as _pode
from backend.server.acesso import verificar_permissao
from backend.services import acesso
from backend.services.indicadores_service import FiltroInvalido, SemBaseImportada
from backend.services.relatorios import SECOES
from backend.services.relatorios_service import Filtros, RelatoriosService
from backend.validators.filtros_schemas import ROTULOS, FiltrosEntrada

CAMPOS_DE_FILTRO = ("inicio", "fim", "atividade", "equipe", "pessoa")
PEDIU_O_RELATORIO = "gerar"   # campo escondido do formulário: o botão "Gerar relatório" foi usado


def _servico() -> RelatoriosService:
    return RelatoriosService(indicadores())


def _ler_filtros() -> tuple[Filtros, str | None]:
    entrada, erro = ler_entrada(FiltrosEntrada, ROTULOS, secao=request.args.getlist("secao"))
    if erro:
        return Filtros(), erro
    dados = entrada.model_dump()
    return Filtros(secoes=tuple(dados.pop("secao")), **dados), None


def _filtros_preenchidos() -> dict[str, str]:
    return preenchidos(CAMPOS_DE_FILTRO)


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
