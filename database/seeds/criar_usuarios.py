"""
criar_usuarios.py: cria os usuários do sistema a partir do .env (ADR-0018).

Uso (na raiz do projeto, com o ambiente virtual ativo):
    python -m database.seeds.criar_usuarios

Lê do .env o login e a senha de cada perfil (GESTOR_LOGIN e GESTOR_SENHA;
CONSULTA_LOGIN e CONSULTA_SENHA). No banco vai só o HASH da senha.

- Se o usuário não existe, ele é criado.
- Se já existe, a senha e o perfil são redefinidos e um bloqueio é desfeito.
  É assim que se troca uma senha esquecida: muda-se no .env e roda-se de novo.
- Uma senha fora da regra (8 caracteres, com letra e número) é recusada, e nada é gravado.

Depois de rodar, as senhas podem (e devem) ser apagadas do .env: elas não são mais usadas.
"""
import sys

from backend.config.ambiente import ConfiguracaoInvalida, carregar_configuracao, carregar_usuarios_iniciais
from backend.config.banco import criar_engine, criar_fabrica_de_sessoes
from backend.repositories.usuario_repository import UsuarioRepository
from backend.services.acesso import AcessoService, DadosDoUsuarioInvalidos, normalizar_login


def criar_usuarios(sessao, usuarios) -> list[str]:
    """Grava os usuários na sessão recebida e devolve uma linha de resultado para cada um."""
    servico = AcessoService(UsuarioRepository(sessao))
    linhas = []
    for usuario in usuarios:
        criado = servico.cadastrar(usuario.login, usuario.perfil, usuario.senha)
        acao = "criado" if criado else "atualizado (senha redefinida e desbloqueado)"
        linhas.append(f"Usuário '{normalizar_login(usuario.login)}' {acao}, perfil {usuario.perfil}.")
    return linhas


def main() -> int:
    try:
        configuracao = carregar_configuracao()
        usuarios = carregar_usuarios_iniciais()
        fabrica = criar_fabrica_de_sessoes(criar_engine(configuracao.database_url))
        with fabrica() as sessao, sessao.begin():  # todos ou nenhum: um erro desfaz tudo
            linhas = criar_usuarios(sessao, usuarios)
    except (ConfiguracaoInvalida, DadosDoUsuarioInvalidos) as erro:
        print(f"ERRO: {erro}")
        print("Nenhum usuário foi gravado.")
        return 1

    for linha in linhas:
        print(linha)
    print("Pronto. As senhas já estão guardadas como hash no banco: apague GESTOR_SENHA e "
          "CONSULTA_SENHA do .env, se quiser (elas só são usadas por este comando).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
