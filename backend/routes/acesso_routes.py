"""
acesso_routes.py: rotas de entrar, sair e da página inicial (ADR-0018).

Camada: ROUTES. Só liga a URL ao controller.
- /entrar: GET mostra o formulário; POST confere login e senha. É a única rota pública
  além de /saude (ver ROTAS_PUBLICAS em server/acesso.py).
- /sair: só POST (um botão de formulário), para que um link ou uma imagem de outro
  site não consiga encerrar a sessão de ninguém.
"""
from flask import Blueprint

from backend.controllers import acesso_controller

acesso_bp = Blueprint("acesso", __name__)

acesso_bp.add_url_rule("/entrar", view_func=acesso_controller.entrar, methods=["GET", "POST"])
acesso_bp.add_url_rule("/sair", view_func=acesso_controller.sair, methods=["POST"])
acesso_bp.add_url_rule("/", endpoint="inicio", view_func=acesso_controller.inicio, methods=["GET"])
