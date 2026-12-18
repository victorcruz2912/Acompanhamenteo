"""
acompanhamento_routes.py: rotas das telas de acompanhamento e da importação (ADR-0021).

Camada: ROUTES. Só liga a URL ao controller e diz quem pode abrir cada tela (ADR-0018):
- /produtividade: Acompanhar produtividade (a página inicial);
- /operadores: a lista de nomes; com ?pessoa=..., a tela de uma pessoa;
- /fichas: a situação de cada ficha e quem a encontrou;
- /qualidade: o que o tratamento fez com a planilha da base em uso (ADR-0024); o CSV, só para quem
  pode exportar;
- /bases: quantas bases o sistema tem, qual está em uso e "Usar esta base" (só o Gestor, ADR-0024);
- /importar: enviar os 4 CSVs e trocar a base (só o Gestor); aberto pelo navegador, leva a /bases.
- /fichas/adicionar e /operadores/adicionar: um registro de ficha ou um colaborador adicionado pela
  tela (só o Gestor, ADR-0026);
- /bases/planilha/...: conectar, sincronizar e desconectar a planilha online (só o Gestor, ADR-0026);
  /bases/planilha/verificar: a conferência automática que as telas abertas fazem (os dois perfis).
O relatório fica em /relatorios/ (relatorios_routes.py).
"""
from flask import Blueprint

from backend.controllers import acompanhamento_controller, cadastro_controller, importacao_controller
from backend.server.acesso import exige_permissao
from backend.services.acesso import EXPORTAR, IMPORTAR, VER_INDICADORES

acompanhamento_bp = Blueprint("acompanhamento", __name__)

acompanhamento_bp.add_url_rule("/produtividade", endpoint="produtividade",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.produtividade))
acompanhamento_bp.add_url_rule("/operadores", endpoint="operadores",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.operadores))
acompanhamento_bp.add_url_rule("/fichas", endpoint="fichas",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.fichas))
acompanhamento_bp.add_url_rule("/qualidade", endpoint="qualidade",
                               view_func=exige_permissao(VER_INDICADORES)(acompanhamento_controller.qualidade))
acompanhamento_bp.add_url_rule("/qualidade.csv", endpoint="qualidade_csv",
                               view_func=exige_permissao(EXPORTAR)(acompanhamento_controller.qualidade_csv))
acompanhamento_bp.add_url_rule("/bases", endpoint="bases",
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.bases))
acompanhamento_bp.add_url_rule("/bases/usar", endpoint="usar_base", methods=["POST"],
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.usar_base))
acompanhamento_bp.add_url_rule("/importar", endpoint="importar", methods=["GET", "POST"],
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.importar))
acompanhamento_bp.add_url_rule("/bases/planilha/conectar", endpoint="conectar_planilha", methods=["POST"],
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.conectar_planilha))
acompanhamento_bp.add_url_rule("/bases/planilha/sincronizar", endpoint="sincronizar_planilha", methods=["POST"],
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.sincronizar_planilha))
acompanhamento_bp.add_url_rule("/bases/planilha/desconectar", endpoint="desconectar_planilha", methods=["POST"],
                               view_func=exige_permissao(IMPORTAR)(importacao_controller.desconectar_planilha))
acompanhamento_bp.add_url_rule("/bases/planilha/verificar", endpoint="verificar_planilha", methods=["POST"],
                               view_func=exige_permissao(VER_INDICADORES)(importacao_controller.verificar_planilha))
acompanhamento_bp.add_url_rule("/fichas/adicionar", endpoint="adicionar_ficha", methods=["GET", "POST"],
                               view_func=exige_permissao(IMPORTAR)(cadastro_controller.adicionar_ficha))
acompanhamento_bp.add_url_rule("/operadores/adicionar", endpoint="adicionar_colaborador", methods=["GET", "POST"],
                               view_func=exige_permissao(IMPORTAR)(cadastro_controller.adicionar_colaborador))
