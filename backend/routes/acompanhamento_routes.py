"""
acompanhamento_routes.py: rotas das telas de acompanhamento e da importação (ADR-0021).

Camada: ROUTES. Só liga a URL ao controller e diz quem pode abrir cada tela (ADR-0018):
- /produtividade: Acompanhar produtividade (a página inicial);
- /operadores: a lista de nomes; com ?pessoa=..., a tela de uma pessoa;
- /fichas: a situação de cada ficha e quem a encontrou;
- /importar: enviar os 4 CSVs e trocar a base (só o Gestor).
O relatório fica em /relatorios/ (relatorios_routes.py).
"""
from flask import Blueprint

from backend.controllers import acompanhamento_controller, importacao_controller
from backend.server.acesso import exige_permissao
from backend.services.acesso import IMPORTAR, VER_INDICADORES

acompanhamento_bp = Blueprint("acompanhamento", __name__)

acompanhamento_bp.add_url_rule("/produtividade", endpoint="produtividade",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.produtividade))
acompanhamento_bp.add_url_rule("/operadores", endpoint="operadores",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.operadores))
acompanhamento_bp.add_url_rule("/fichas", endpoint="fichas",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.fichas))
acompanhamento_bp.add_url_rule("/importar", endpoint="importar", methods=["GET", "POST"],
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.importar))
