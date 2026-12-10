"""
saude_service.py: decide se a aplicação está saudável.

Camada: SERVICE (regra de negócio). Não conhece o Flask nem o SQLAlchemy.

O service não depende da classe SaudeRepository diretamente, e sim de um
"contrato" (Protocol): qualquer objeto com o método banco_responde() serve.
Isso permite testar este service com um repositório falso, sem banco
(ver tests/unitarios/test_saude_service.py e a regra 3 da ADR-0008).
"""
from dataclasses import dataclass
from typing import Protocol


class RepositorioDeSaude(Protocol):
    """Contrato do que este service precisa do repositório."""

    def banco_responde(self) -> bool: ...


@dataclass(frozen=True)
class ResultadoSaude:
    aplicacao: str
    banco: str

    @property
    def saudavel(self) -> bool:
        """Regra: a aplicação só está saudável se TODAS as partes estiverem ok."""
        return self.aplicacao == "ok" and self.banco == "ok"


class SaudeService:
    def __init__(self, repositorio: RepositorioDeSaude) -> None:
        self._repositorio = repositorio

    def verificar(self) -> ResultadoSaude:
        banco = "ok" if self._repositorio.banco_responde() else "indisponivel"
        return ResultadoSaude(aplicacao="ok", banco=banco)
