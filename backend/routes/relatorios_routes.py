"""
relatorios_routes.py: rotas dos relatórios (ADR-0019).

Camada: ROUTES. Só liga a URL ao controller.
- /relatorios/: o gerador. Sem assuntos na URL, mostra só o formulário; com eles
  (?secao=producao&secao=jornada...), mostra também o relatório gerado;
- /relatorios/csv/<secao>/<n>: a tabela n de uma seção, em CSV (só quem pode exportar).
Todas exigem login (ADR-0018); a permissão de cada seção é conferida no controller.
"""
from flask import Blueprint

from backend.controllers import relatorios_controller

relatorios_bp = Blueprint("relatorios", __name__, url_prefix="/relatorios")

relatorios_bp.add_url_rule("/", endpoint="gerar", view_func=relatorios_controller.gerar)
relatorios_bp.add_url_rule("/csv/<nome>/<int:indice>", endpoint="csv", view_func=relatorios_controller.exportar)
