"""
saude_routes.py: rotas de verificação de saúde da aplicação.

Camada: ROUTES. Só liga a URL à função do controller (ADR-0003, regra 3).
Nenhuma lógica aqui: se for preciso decidir algo, isso pertence ao service.

/saude serve para conferir, com um acesso, se a aplicação está no ar e se
consegue falar com o banco. É a primeira coisa a testar após a instalação.
"""
from flask import Blueprint

from backend.controllers import saude_controller

saude_bp = Blueprint("saude", __name__)

saude_bp.add_url_rule("/saude", view_func=saude_controller.verificar, methods=["GET"])
