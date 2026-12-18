"""
sino_controller.py: os alertas do sino, no topo de todas as telas (ADR-0022).

Camada: CONTROLLER. Sem regra de negócio: pede os alertas ao AcompanhamentoService e os
entrega a todas as páginas (é um "context processor", registrado em server/paginas.py).
Quem decide se há sino é o service: só o perfil que vê a comparação com os colegas
(ADR-0018) e só com uma base importada. Sem ninguém logado (página de entrada), nem pergunta.
"""
from flask import g

from backend.controllers.apoio import indicadores, pode
from backend.services.acompanhamento_service import AcompanhamentoService


def dados_do_sino() -> dict:
    if g.get("usuario") is None:
        return {"sino": None}
    return {"sino": AcompanhamentoService(indicadores()).sino(pode)}
