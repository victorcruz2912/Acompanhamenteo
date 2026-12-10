"""
sessao.py: fornece UMA sessão de banco por requisição web.

- obter_sessao(): abre a sessão na primeira vez que alguém pede, durante a requisição,
  e guarda em flask.g (um "armário" que existe só enquanto a requisição dura).
  Pedidos seguintes na mesma requisição recebem a mesma sessão.
- fechar_sessao(): ao fim da requisição, confirma (commit) se tudo deu certo ou
  desfaz (rollback) se houve erro, e então fecha. Registrada em create_app().

Fica em server/ porque depende do Flask; os repositories só recebem a sessão pronta.
"""
from flask import current_app, g
from sqlalchemy.orm import Session

CHAVE_FABRICA = "fabrica_de_sessoes"


def obter_sessao() -> Session:
    if "sessao" not in g:
        fabrica = current_app.extensions[CHAVE_FABRICA]
        g.sessao = fabrica()
    return g.sessao


def fechar_sessao(erro: BaseException | None) -> None:
    sessao: Session | None = g.pop("sessao", None)
    if sessao is None:
        return
    try:
        if erro is None:
            sessao.commit()
        else:
            sessao.rollback()
    finally:
        sessao.close()
