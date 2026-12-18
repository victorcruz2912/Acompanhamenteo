"""
app.py: monta a aplicação Flask (padrão "application factory", ADR-0003).

create_app() é uma FUNÇÃO que cria e devolve uma aplicação nova, em vez de uma
aplicação global criada na importação. Vantagem: cada teste cria a sua, com a
própria configuração (ex.: apontando para o banco de teste).

Passos:
  1. carrega a configuração (ou usa a recebida, no caso dos testes);
  2. cria o Flask, indicando onde ficam as páginas e os arquivos estáticos;
  3. conecta ao banco e guarda a fábrica de sessões;
  4. registra o fechamento automático da sessão ao fim de cada requisição;
  5. configura o cookie de sessão e o controle de acesso (ADR-0018);
  6. registra as rotas (Blueprints): relatórios (ADR-0019), painéis e importação (ADR-0020).

Cookie de sessão (ADR-0018):
- HttpOnly: um script na página não consegue ler o cookie;
- SameSite=Lax: o navegador não envia o cookie quando OUTRO site manda um formulário
  para cá, o que impede esse site de agir em nome de quem está logado;
- Secure em produção: o cookie só trafega por HTTPS (no computador local, é HTTP);
- expira depois de MINUTOS_DE_INATIVIDADE sem uso.
"""
from datetime import timedelta
from pathlib import Path

from flask import Flask

from backend.config.ambiente import Configuracao, carregar_configuracao
from backend.config.banco import criar_engine, criar_fabrica_de_sessoes
from backend.config.parametros import MINUTOS_DE_INATIVIDADE, TAMANHO_MAXIMO_DO_ENVIO_MB
from backend.controllers.apoio import CHAVE_REPOSITORIO_DA_PLANILHA, CHAVE_REPOSITORIO_DE_INDICADORES
from backend.controllers.importacao_controller import CHAVE_BAIXAR_PLANILHA, CHAVE_REPOSITORIO_DE_IMPORTACAO
from backend.repositories import google_planilhas
from backend.repositories.importacao_repository import ImportacaoRepository
from backend.repositories.indicadores_repository import IndicadoresRepository
from backend.repositories.planilha_online_repository import PlanilhaOnlineRepository
from backend.routes.acesso_routes import acesso_bp
from backend.routes.acompanhamento_routes import acompanhamento_bp
from backend.routes.relatorios_routes import relatorios_bp
from backend.routes.saude_routes import saude_bp
from backend.server.acesso import registrar_controle_de_acesso
from backend.server.paginas import registrar_paginas
from backend.server.sessao import CHAVE_FABRICA, fechar_sessao

RAIZ_DO_PROJETO = Path(__file__).resolve().parents[2]
PASTA_FRONTEND = RAIZ_DO_PROJETO / "frontend"


def create_app(configuracao: Configuracao | None = None) -> Flask:
    configuracao = configuracao or carregar_configuracao()

    app = Flask(
        __name__,
        template_folder=str(PASTA_FRONTEND / "paginas"),
        static_folder=str(PASTA_FRONTEND),     # /static/css/... e /static/javascript/...
        static_url_path="/static",
    )
    app.config["SECRET_KEY"] = configuracao.secret_key
    app.config["AMBIENTE"] = configuracao.ambiente
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=configuracao.ambiente == "producao",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=MINUTOS_DE_INATIVIDADE),
        MAX_CONTENT_LENGTH=TAMANHO_MAXIMO_DO_ENVIO_MB * 1024 * 1024,  # envio de arquivos (ADR-0020)
    )

    engine = criar_engine(configuracao.database_url)
    app.extensions[CHAVE_FABRICA] = criar_fabrica_de_sessoes(engine)
    app.teardown_appcontext(fechar_sessao)
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = IndicadoresRepository  # trocável nos testes
    app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO] = ImportacaoRepository    # idem
    app.extensions[CHAVE_REPOSITORIO_DA_PLANILHA] = PlanilhaOnlineRepository  # idem (ADR-0026)
    app.extensions[CHAVE_BAIXAR_PLANILHA] = google_planilhas.baixar           # o único acesso à internet

    registrar_controle_de_acesso(app)
    registrar_paginas(app)
    app.register_blueprint(saude_bp)
    app.register_blueprint(acesso_bp)
    app.register_blueprint(relatorios_bp)
    app.register_blueprint(acompanhamento_bp)

    return app
