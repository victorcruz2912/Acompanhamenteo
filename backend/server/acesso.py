"""
acesso.py (server): liga as regras de acesso (services/acesso.py) ao Flask (ADR-0018).

Fica em server/ porque depende do Flask, como o sessao.py. O que ele faz:

1. Antes de cada requisição (carregar_usuario):
   - se a sessão está parada há mais de 30 minutos, ela é encerrada (expirou);
   - se não, carrega do banco quem está logado (um usuário apagado perde o acesso na hora);
   - NEGAR É O PADRÃO: toda rota exige login, menos as de ROTAS_PUBLICAS. Uma rota nova,
     criada na Meta 07, já nasce protegida, mesmo que alguém esqueça de protegê-la.
2. @exige_permissao("..."): protege as rotas que só um perfil pode ver (403 para os outros).
3. Depois de cada resposta, acrescenta cabeçalhos de segurança (cabecalhos_de_seguranca).
4. Deixa "usuario" e "pode(...)" disponíveis nas páginas, para as telas mostrarem só o permitido.

A sessão do Flask é um cookie ASSINADO com a SECRET_KEY: o navegador consegue ler o
conteúdo, mas não alterar (a assinatura deixaria de bater). Por isso ela guarda só o
id do usuário e a hora do último acesso, nunca a senha nem o perfil.
"""
from datetime import datetime, timezone
from functools import wraps
from urllib.parse import urlsplit

from flask import Flask, abort, g, redirect, render_template, request, session, url_for

from backend.repositories.usuario_repository import UsuarioRepository
from backend.server.sessao import obter_sessao
from backend.services import acesso
from backend.services.acesso import AcessoService

CHAVE_USUARIO = "id_usuario"
CHAVE_ULTIMO_ACESSO = "ultimo_acesso"
ROTAS_PUBLICAS = {"acesso.entrar", "saude.verificar", "static"}
# Chamadas automáticas da própria tela, sem ninguém clicar (ADR-0026: a conferência da planilha
# online). Não contam como atividade: uma tela esquecida aberta expira do mesmo jeito.
ROTAS_SEM_ATIVIDADE = {"acompanhamento.verificar_planilha"}
HTTP_PROIBIDO = 403

# Content-Security-Policy: o navegador só carrega scripts, estilos e imagens do próprio
# sistema, e a página não pode ser aberta dentro de outro site (evita "clickjacking").
POLITICA_DE_CONTEUDO = "default-src 'self'; frame-ancestors 'none'; form-action 'self'"


def agora() -> datetime:
    return datetime.now(timezone.utc)


def iniciar_sessao(id_usuario: int) -> None:
    """Chamada depois de um login aceito. Começa uma sessão nova, sem restos da anterior."""
    session.clear()
    session[CHAVE_USUARIO] = id_usuario
    session[CHAVE_ULTIMO_ACESSO] = agora().timestamp()
    session.permanent = True  # o cookie expira junto (PERMANENT_SESSION_LIFETIME)


def proxima_segura(destino: str | None) -> str | None:
    """
    Endereço para onde voltar depois do login, só se for uma página DESTE sistema.
    Sem isso, um link como /entrar?proxima=https://site-falso levaria a pessoa, já
    logada, para outro site ("redirecionamento aberto").
    """
    if not destino or not destino.startswith("/"):
        return None
    # O navegador trata "\\" como "/" e ignora tabs e quebras de linha: "/\\site" e
    # "/<tab>/site" virariam "//site", um endereço de OUTRO servidor.
    if "\\" in destino or any(ord(c) < 32 for c in destino):
        return None
    partes = urlsplit(destino)
    if partes.scheme or partes.netloc:  # netloc: "//site-falso.com" aponta outro servidor
        return None
    return destino


def carregar_usuario():
    g.usuario = None
    id_usuario = session.get(CHAVE_USUARIO)
    expirou = False

    if id_usuario is not None and request.endpoint != "static":
        ultimo = session.get(CHAVE_ULTIMO_ACESSO)
        if ultimo is None or acesso.sessao_expirada(datetime.fromtimestamp(ultimo, timezone.utc), agora()):
            session.clear()
            expirou = True
        else:
            g.usuario = AcessoService(UsuarioRepository(obter_sessao())).conta(id_usuario)
            if g.usuario is None:
                session.clear()
            elif request.endpoint not in ROTAS_SEM_ATIVIDADE:
                session[CHAVE_ULTIMO_ACESSO] = agora().timestamp()

    if g.usuario is None and request.endpoint is not None and request.endpoint not in ROTAS_PUBLICAS:
        destino = request.full_path.rstrip("?") if request.method == "GET" else None
        return redirect(url_for("acesso.entrar", proxima=destino, motivo="expirou" if expirou else None))
    return None


def verificar_permissao(permissao: str) -> None:
    """Interrompe a requisição com 403 se quem está logado não tem a permissão."""
    usuario = g.get("usuario")
    if usuario is None or not acesso.pode(usuario.perfil, permissao):
        abort(HTTP_PROIBIDO)


def exige_permissao(permissao: str):
    """Decorador: a rota só abre para os perfis que têm esta permissão."""
    def decorador(view):
        @wraps(view)
        def protegida(*args, **kwargs):
            verificar_permissao(permissao)
            return view(*args, **kwargs)
        return protegida
    return decorador


def pagina_proibida(_erro):
    return render_template("proibido.html"), HTTP_PROIBIDO


def cabecalhos_de_seguranca(resposta):
    resposta.headers.setdefault("Content-Security-Policy", POLITICA_DE_CONTEUDO)
    resposta.headers.setdefault("X-Content-Type-Options", "nosniff")  # não "adivinha" o tipo do arquivo
    resposta.headers.setdefault("X-Frame-Options", "DENY")             # o mesmo que frame-ancestors, p/ navegadores antigos
    resposta.headers.setdefault("Referrer-Policy", "same-origin")      # o endereço não vaza para outros sites
    if request.endpoint != "static":
        # Páginas com dados de pessoas não ficam guardadas no navegador: depois de sair,
        # o botão "voltar" não mostra os relatórios.
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


def dados_para_as_paginas():
    usuario = g.get("usuario")
    return {
        "usuario": usuario,
        "pode": lambda permissao: usuario is not None and acesso.pode(usuario.perfil, permissao),
    }


def registrar_controle_de_acesso(app: Flask) -> None:
    app.before_request(carregar_usuario)
    app.after_request(cabecalhos_de_seguranca)
    app.context_processor(dados_para_as_paginas)
    app.register_error_handler(HTTP_PROIBIDO, pagina_proibida)
