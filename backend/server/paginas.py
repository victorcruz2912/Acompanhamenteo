"""
paginas.py: o que todas as páginas recebem, além do usuário (ADR-0019).

- emitido_em: data e hora da emissão, para o cabeçalho da impressão.
- sino: os alertas do topo (ADR-0022, controllers/sino_controller.py).
- o filtro "br" nas páginas: escreve um valor no padrão brasileiro (services/formatacao.py).
"""
from datetime import datetime

from flask import Flask

from backend.controllers.sino_controller import dados_do_sino
from backend.services import formatacao


def dados_comuns():
    return {"emitido_em": datetime.now().astimezone()}


def registrar_paginas(app: Flask) -> None:
    app.context_processor(dados_comuns)
    app.context_processor(dados_do_sino)
    app.add_template_filter(formatacao.formatar, "br")
