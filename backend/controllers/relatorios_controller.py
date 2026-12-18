"""
relatorios_controller.py: atende a tela Relatório, o PDF, a impressão e o CSV (ADR-0019 e ADR-0027).

Camada: CONTROLLER. Sem regra de negócio. A tela Relatório só monta o pedido (filtros e assuntos);
o relatório nunca aparece embaixo do formulário (ADR-0027). Os dois botões do formulário levam a:
- baixar(): o relatório em PDF, entregue como arquivo para salvar no computador;
- ver(): a página do relatório, para imprimir. O botão "Imprimir relatório" a abre numa nova aba,
  já com a janela de impressão (imprimir.js); os links "Ver o cálculo no relatório" das outras
  telas também a usam, sem imprimir.

Para cada pedido:
  1. lê os filtros e os assuntos marcados da URL e confere o formato (validators/filtros_schemas.py);
  2. confere a permissão de cada assunto pedido (ADR-0018): um assunto proibido dá 403,
     mesmo digitado direto no endereço;
  3. pede o relatório ao RelatoriosService (o MESMO para o PDF e para a página);
  4. com um filtro inválido ou sem base, volta ao formulário com o motivo, e nenhum número.

O repositório dos indicadores vem de app.extensions (controllers/apoio.py).
"""
from datetime import datetime

from flask import Response, abort, g, render_template, request

from backend.controllers.apoio import HTTP_PEDIDO_INVALIDO, indicadores, ler_entrada, preenchidos
from backend.controllers.apoio import pode as _pode
from backend.server.acesso import verificar_permissao
from backend.services import acesso
from backend.services.indicadores_service import FiltroInvalido, SemBaseImportada
from backend.services.relatorio_pdf import TIPO_DO_ARQUIVO, gerar_pdf, nome_do_arquivo
from backend.services.relatorios import SECOES
from backend.services.relatorios_service import Filtros, RelatorioGerado, RelatoriosService
from backend.validators.filtros_schemas import ROTULOS, FiltrosEntrada

CAMPOS_DE_FILTRO = ("inicio", "fim", "atividade", "equipe", "pessoa")
PEDIU_A_IMPRESSAO = "imprimir"   # o botão "Imprimir relatório": a página abre a janela de impressão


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


def _formulario(servico: RelatoriosService, erro: str | None = None, sem_base: str | None = None):
    """
    A tela Relatório: só o formulário. Volta preenchida com as escolhas do endereço (um link de
    outra tela, um favorito ou um pedido recusado); sem escolhas, com os assuntos de sempre marcados.
    """
    secoes = servico.secoes(_pode)
    escolheu = "secao" in request.args
    marcadas = set(request.args.getlist("secao")) if escolheu else {s.nome for s in secoes if s.marcada}
    opcoes = None
    try:
        opcoes = servico.opcoes()
    except SemBaseImportada as falta:
        sem_base = sem_base or str(falta)
    status = HTTP_PEDIDO_INVALIDO if erro else 200
    return render_template("gerador.html", secoes=secoes, marcadas=marcadas, opcoes=opcoes, erro=erro,
                           sem_base=sem_base, args=_filtros_preenchidos()), status


def _relatorio_pedido() -> tuple[RelatorioGerado | None, object]:
    """O relatório do pedido, ou (None, o formulário com o motivo da recusa)."""
    filtros, erro = _ler_filtros()
    if erro is None:
        for nome in filtros.secoes:
            if nome in SECOES:
                verificar_permissao(SECOES[nome].permissao)
    servico = _servico()
    sem_base = None
    if erro is None:
        try:
            return servico.gerar(filtros, _pode), None
        except SemBaseImportada as falta:
            sem_base = str(falta)
        except FiltroInvalido as invalido:
            erro = str(invalido)
    return None, _formulario(servico, erro, sem_base)


def gerar():
    """GET /relatorios/: a tela Relatório (o formulário, sem relatório embaixo)."""
    return _formulario(_servico())


def baixar():
    """GET /relatorios/baixar: o relatório em PDF, como arquivo para salvar no computador."""
    gerado, recusa = _relatorio_pedido()
    if gerado is None:
        return recusa
    emitido_em = datetime.now().astimezone()
    conteudo = gerar_pdf(gerado, emitido_em, g.usuario.login)
    return Response(conteudo, mimetype=TIPO_DO_ARQUIVO,
                    headers={"Content-Disposition": f'attachment; filename="{nome_do_arquivo(emitido_em)}"'})


def ver():
    """GET /relatorios/ver: a página do relatório, para ler e imprimir (com ?imprimir=1, imprime ao abrir)."""
    gerado, recusa = _relatorio_pedido()
    if gerado is None:
        return recusa
    return render_template("relatorio.html", gerado=gerado, args=_filtros_preenchidos(),
                           secoes_pedidas=request.args.getlist("secao"),
                           imprimir=PEDIU_A_IMPRESSAO in request.args, pode_exportar=_pode(acesso.EXPORTAR))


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
