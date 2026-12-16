"""
ambiente.py: lê a configuração da aplicação a partir das variáveis de ambiente.

Por que existe: senhas e endereços NUNCA ficam escritos no código (ADR-0004).
Eles ficam no arquivo .env (fora do Git), que este módulo carrega.
Todo o resto do sistema pede a configuração a este módulo, em vez de ler
variáveis de ambiente por conta própria: assim existe um único ponto de leitura.
"""
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

from backend.config.parametros import PERFIL_CONSULTA, PERFIL_GESTOR

AMBIENTES_VALIDOS = {"desenvolvimento", "teste", "producao"}

# Valor de exemplo do .env.example. Quem esquece de trocá-lo usaria uma chave pública,
# e qualquer pessoa poderia forjar uma sessão (ADR-0018). Por isso ele é recusado.
SECRET_KEY_DE_EXEMPLO = "troque-por-uma-chave-aleatoria"

# Usuários criados pelo comando database/seeds/criar_usuarios.py (ADR-0018):
# perfil -> (variável do login, variável da senha).
VARIAVEIS_DOS_USUARIOS = {
    PERFIL_GESTOR: ("GESTOR_LOGIN", "GESTOR_SENHA"),
    PERFIL_CONSULTA: ("CONSULTA_LOGIN", "CONSULTA_SENHA"),
}


class ConfiguracaoInvalida(Exception):
    """Erro lançado quando falta uma variável obrigatória ou ela tem valor inválido."""


@dataclass(frozen=True)
class Configuracao:
    """Valores de configuração. frozen=True: depois de criada, não pode ser alterada."""

    ambiente: str
    secret_key: str
    database_url: str


def _obrigatoria(nome: str) -> str:
    """Devolve a variável de ambiente ou explica claramente o que está faltando."""
    valor = os.getenv(nome, "").strip()
    if not valor:
        raise ConfiguracaoInvalida(
            f"A variável {nome} não foi definida. "
            f"Copie o .env.example para .env e preencha o valor de {nome}."
        )
    return valor


def carregar_configuracao() -> Configuracao:
    """Carrega o .env (se existir) e monta a configuração, validando os valores."""
    load_dotenv()  # não sobrescreve variáveis que já existam no sistema

    ambiente = os.getenv("AMBIENTE", "desenvolvimento").strip()
    if ambiente not in AMBIENTES_VALIDOS:
        raise ConfiguracaoInvalida(
            f"AMBIENTE='{ambiente}' é inválido. Use um de: {sorted(AMBIENTES_VALIDOS)}."
        )

    secret_key = _obrigatoria("SECRET_KEY")
    if secret_key == SECRET_KEY_DE_EXEMPLO:
        raise ConfiguracaoInvalida(
            "A SECRET_KEY do .env ainda é o valor de exemplo. Gere uma chave com: "
            'python -c "import secrets; print(secrets.token_hex(32))" e cole no .env.'
        )

    return Configuracao(
        ambiente=ambiente,
        secret_key=secret_key,
        database_url=_obrigatoria("DATABASE_URL"),
    )


@dataclass(frozen=True)
class UsuarioInicial:
    """Um usuário a criar, lido do .env. A senha só passa pela memória: no banco vai o hash."""

    perfil: str
    login: str
    senha: str = field(repr=False)  # repr=False: a senha nunca aparece num print ou log


def carregar_usuarios_iniciais() -> list[UsuarioInicial]:
    """
    Lê do .env os usuários de cada perfil. Um perfil sem as duas variáveis é pulado;
    com só uma delas, é erro (provavelmente esquecimento). Pelo menos um é obrigatório.
    """
    load_dotenv()
    usuarios = []
    for perfil, (variavel_login, variavel_senha) in VARIAVEIS_DOS_USUARIOS.items():
        login = os.getenv(variavel_login, "").strip()
        senha = os.getenv(variavel_senha, "")  # sem strip: espaços fazem parte da senha
        if not login and not senha:
            continue
        if not login or not senha:
            raise ConfiguracaoInvalida(
                f"Preencha as duas variáveis do perfil {perfil} no .env: {variavel_login} e {variavel_senha}."
            )
        usuarios.append(UsuarioInicial(perfil=perfil, login=login, senha=senha))

    if not usuarios:
        nomes = ", ".join(f"{l} e {s}" for l, s in VARIAVEIS_DOS_USUARIOS.values())
        raise ConfiguracaoInvalida(f"Nenhum usuário definido. Preencha no .env: {nomes}.")
    logins = [u.login.lower() for u in usuarios]
    if len(set(logins)) != len(logins):
        raise ConfiguracaoInvalida("O gestor e a consulta precisam de logins diferentes.")
    return usuarios
