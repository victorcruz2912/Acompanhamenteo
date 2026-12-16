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
  6. registra as rotas (Blueprints).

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
from backend.config.parametros import MINUTOS_DE_INATIVIDADE
from backend.routes.acesso_routes import acesso_bp
from backend.routes.saude_routes import saude_bp
from backend.server.acesso import registrar_controle_de_acesso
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
    )

    engine = criar_engine(configuracao.database_url)
    app.extensions[CHAVE_FABRICA] = criar_fabrica_de_sessoes(engine)
    app.teardown_appcontext(fechar_sessao)

    registrar_controle_de_acesso(app)
    app.register_blueprint(saude_bp)
    app.register_blueprint(acesso_bp)

    return app
