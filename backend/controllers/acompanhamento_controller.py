"""
acompanhamento_controller.py: atende as telas Acompanhar produtividade, Operadores e Fichas
(ADR-0021).

Camada: CONTROLLER. Sem regra de negócio: lê os campos da URL (validators/telas_schemas.py),
pede a tela ao AcompanhamentoService e escolhe a resposta (a página ou a mensagem de erro).
A permissão de ver os indicadores é conferida nas rotas; a de ver a comparação com os
colegas, dentro do service (por `pode`).
"""
from flask import render_template

from backend.controllers.apoio import HTTP_PEDIDO_INVALIDO, indicadores, ler_entrada, pode, preenchidos
from backend.services.acompanhamento_service import AcompanhamentoService
from backend.services.indicadores_service import FiltroInvalido, SemBaseImportada
from backend.validators.telas_schemas import ROTULOS, FichasEntrada, OperadoresEntrada, PeriodoEntrada


def _responder(pagina: str, entrada, erro: str | None, montar, com_atalhos: bool = False, **dados):
    """Monta a tela com montar(servico, entrada) e trata os erros do mesmo jeito em todas."""
    servico = AcompanhamentoService(indicadores())
    dados.update({"erro": erro, "sem_base": None, "base": None, "atalhos": []})
    try:
        dados["base"] = servico.periodo_da_base()
        if com_atalhos:  # os atalhos aparecem mesmo com um filtro inválido, para a pessoa sair dele
            dados["atalhos"] = servico.atalhos(getattr(entrada, "inicio", None), getattr(entrada, "fim", None))
        if erro is None:
            dados.update(montar(servico, entrada))
    except SemBaseImportada as falta:
        dados["sem_base"] = str(falta)
    except FiltroInvalido as invalido:
        dados["erro"] = str(invalido)
    return render_template(pagina, **dados), HTTP_PEDIDO_INVALIDO if dados["erro"] else 200


def produtividade():
    entrada, erro = ler_entrada(PeriodoEntrada, ROTULOS)
    return _responder("produtividade.html", entrada, erro,
                      lambda servico, e: {"tela": servico.produtividade(e.inicio, e.fim, pode)},
                      com_atalhos=True, tela=None, args=preenchidos(["inicio", "fim"]))


def operadores():
    entrada, erro = ler_entrada(OperadoresEntrada, ROTULOS)
    args = preenchidos(["inicio", "fim", "pessoa"])
    if entrada is not None and entrada.pessoa is None and erro is None:
        return _responder("operadores.html", entrada, None, lambda servico, e: {"lista": servico.operadores()},
                          lista=None, tela=None, args=args)
    return _responder("operadores.html", entrada, erro,
                      lambda servico, e: {"tela": servico.operador(e.pessoa, e.inicio, e.fim, pode)},
                      com_atalhos=True, lista=None, tela=None, args=args)


def fichas():
    entrada, erro = ler_entrada(FichasEntrada, ROTULOS)
    return _responder("fichas.html", entrada, erro,
                      lambda servico, e: {"tela": servico.fichas(e.situacao, e.busca)},
                      tela=None, args=preenchidos(["situacao", "busca"]))
