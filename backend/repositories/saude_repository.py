"""
saude_repository.py: verifica se o banco de dados está respondendo.

Camada: REPOSITORY. É a única camada que fala com o banco (ADR-0002, regra 2).
Recebe uma sessão pronta: não sabe de onde ela veio (Flask, script ou teste).
"""
import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class SaudeRepository:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def banco_responde(self) -> bool:
        """Executa a consulta mais simples possível (SELECT 1). True se o banco respondeu."""
        try:
            self._sessao.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            # O detalhe técnico vai para o log; quem chamou recebe só "não respondeu".
            logger.exception("O banco de dados não respondeu à verificação de saúde.")
            return False
