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
  5. registra as rotas (Blueprints).
"""
from pathlib import Path

from flask import Flask

from backend.config.ambiente import Configuracao, carregar_configuracao
from backend.config.banco import criar_engine, criar_fabrica_de_sessoes
from backend.routes.saude_routes import saude_bp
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

    engine = criar_engine(configuracao.database_url)
    app.extensions[CHAVE_FABRICA] = criar_fabrica_de_sessoes(engine)
    app.teardown_appcontext(fechar_sessao)

    app.register_blueprint(saude_bp)

    return app
