"""
paginas.py: o que todas as páginas recebem, além do usuário (ADR-0019).

- emitido_em: data e hora da emissão, para o cabeçalho da impressão.
- sino: os alertas do topo (ADR-0022, controllers/sino_controller.py).
- o filtro "br" nas páginas: escreve um valor no padrão brasileiro (services/formatacao.py).
- planilha_em_uso (ADR-0026): se a base em uso veio da planilha online. Com ela em uso, as telas
  conferem a planilha sozinhas (interface.js) e os botões de adicionar ficam desligados.
"""
from datetime import datetime

from flask import Flask, g

from backend.config import parametros as P
from backend.controllers.apoio import planilha_em_uso
from backend.controllers.sino_controller import dados_do_sino
from backend.services import formatacao


def dados_comuns():
    return {"emitido_em": datetime.now().astimezone()}


def dados_da_planilha():
    em_uso = g.get("usuario") is not None and planilha_em_uso()
    return {"planilha_em_uso": em_uso, "segundos_entre_verificacoes": P.SEGUNDOS_ENTRE_VERIFICACOES}


def registrar_paginas(app: Flask) -> None:
    app.context_processor(dados_comuns)
    app.context_processor(dados_do_sino)
    app.context_processor(dados_da_planilha)
    app.add_template_filter(formatacao.formatar, "br")
