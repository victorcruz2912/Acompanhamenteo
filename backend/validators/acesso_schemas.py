"""
acesso_schemas.py: o formato válido do formulário de entrada (ADR-0006 e ADR-0018).

Só confere o FORMATO (campos presentes e com tamanho razoável). Se o login e a senha
estão certos, quem decide é o services/acesso.py. O limite de tamanho da senha impede
que alguém envie um texto enorme para deixar o cálculo do hash lento.
"""
from pydantic import BaseModel, ConfigDict, Field

from backend.config.parametros import TAMANHO_MAXIMO_DA_SENHA


class LoginEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    login: str = Field(min_length=1, max_length=100)
    senha: str = Field(min_length=1, max_length=TAMANHO_MAXIMO_DA_SENHA)
