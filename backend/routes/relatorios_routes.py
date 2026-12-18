"""
relatorios_routes.py: rotas dos relatórios (ADR-0019 e ADR-0027).

Camada: ROUTES. Só liga a URL ao controller.
- /relatorios/: a tela Relatório. Mostra só o formulário (filtros e assuntos), nunca o relatório;
- /relatorios/baixar: o relatório em PDF, para salvar no computador (?secao=producao&secao=jornada...);
- /relatorios/ver: a página do relatório, para imprimir (com ?imprimir=1, a impressão abre sozinha);
- /relatorios/csv/<secao>/<n>: a tabela n de uma seção, em CSV (só quem pode exportar).
Todas exigem login (ADR-0018); a permissão de cada seção é conferida no controller.
"""
from flask import Blueprint

from backend.controllers import relatorios_controller

relatorios_bp = Blueprint("relatorios", __name__, url_prefix="/relatorios")

relatorios_bp.add_url_rule("/", endpoint="gerar", view_func=relatorios_controller.gerar)
relatorios_bp.add_url_rule("/baixar", endpoint="baixar", view_func=relatorios_controller.baixar)
relatorios_bp.add_url_rule("/ver", endpoint="ver", view_func=relatorios_controller.ver)
relatorios_bp.add_url_rule("/csv/<nome>/<int:indice>", endpoint="csv", view_func=relatorios_controller.exportar)
