"""
main.py: ponto de entrada para rodar a aplicação no computador.

Uso (na raiz do projeto, com o ambiente virtual ativo):
    python -m backend.server.main

Depois, abra http://127.0.0.1:5000/saude no navegador.

Usa o servidor de desenvolvimento do Flask, adequado para o protótipo.
O modo debug (recarrega ao salvar e mostra erros detalhados) só é ligado
no ambiente de desenvolvimento, nunca em produção.
"""
from backend.server.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=app.config["AMBIENTE"] == "desenvolvimento")
