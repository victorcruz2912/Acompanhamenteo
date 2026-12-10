"""
ambiente.py: lê a configuração da aplicação a partir das variáveis de ambiente.

Por que existe: senhas e endereços NUNCA ficam escritos no código (ADR-0004).
Eles ficam no arquivo .env (fora do Git), que este módulo carrega.
Todo o resto do sistema pede a configuração a este módulo, em vez de ler
variáveis de ambiente por conta própria: assim existe um único ponto de leitura.
"""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

AMBIENTES_VALIDOS = {"desenvolvimento", "teste", "producao"}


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

    return Configuracao(
        ambiente=ambiente,
        secret_key=_obrigatoria("SECRET_KEY"),
        database_url=_obrigatoria("DATABASE_URL"),
    )
