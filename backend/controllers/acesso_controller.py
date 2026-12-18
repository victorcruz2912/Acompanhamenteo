"""
acesso_controller.py: atende as páginas de entrar, sair e início (ADR-0018).

Camada: CONTROLLER. Sem regra de negócio: quem decide se o login vale é o
AcessoService. Aqui só se lê o formulário, chama o service e escolhe a resposta.
"""
from flask import g, redirect, render_template, request, session, url_for
from pydantic import ValidationError

from backend.config import parametros as P
from backend.repositories.usuario_repository import UsuarioRepository
from backend.server.acesso import agora, iniciar_sessao, proxima_segura
from backend.server.sessao import obter_sessao
from backend.services.acesso import AcessoService
from backend.validators.acesso_schemas import LoginEntrada

# Sempre a mesma mensagem: não diz se o login existe, se a senha errou ou se há bloqueio.
MENSAGEM_DE_RECUSA = "Usuário ou senha inválidos."
AVISOS = {
    "expirou": "Sua sessão expirou depois de um tempo sem uso. Entre de novo.",
    "saiu": "Você saiu do sistema.",
}


def _pagina_de_entrada(**dados):
    return render_template("entrar.html", tentativas=P.TENTATIVAS_ANTES_DO_BLOQUEIO,
                           minutos=P.MINUTOS_DE_BLOQUEIO,
                           inatividade=P.MINUTOS_DE_INATIVIDADE, **dados)


def entrar():
    proxima = proxima_segura(request.args.get("proxima"))
    if request.method == "GET":
        if g.usuario is not None:
            return redirect(proxima or url_for("acesso.inicio"))
        return _pagina_de_entrada(aviso=AVISOS.get(request.args.get("motivo", "")))

    try:
        dados = LoginEntrada(login=request.form.get("login", ""), senha=request.form.get("senha", ""))
    except ValidationError:
        conta = None
    else:
        conta = AcessoService(UsuarioRepository(obter_sessao())).entrar(dados.login, dados.senha, agora())

    if conta is None:
        return _pagina_de_entrada(erro=MENSAGEM_DE_RECUSA, login=request.form.get("login", "")[:100])
    iniciar_sessao(conta.id)
    return redirect(proxima or url_for("acesso.inicio"))


def sair():
    session.clear()
    return redirect(url_for("acesso.entrar", motivo="saiu"))


def inicio():
    """A página inicial é Acompanhar produtividade (ADR-0021)."""
    return redirect(url_for("acompanhamento.produtividade"))
