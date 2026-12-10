"""
Testes UNITÁRIOS do SaudeService: sem banco e sem servidor (ADR-0008, regra 3).

Em vez do repositório real, usamos um repositório FALSO, que responde o que
quisermos. Isso só é possível porque o service depende de um contrato
(RepositorioDeSaude) e recebe o repositório de fora (injeção de dependência).
"""
from backend.services.saude_service import SaudeService


class RepositorioFalso:
    def __init__(self, responde: bool) -> None:
        self._responde = responde

    def banco_responde(self) -> bool:
        return self._responde


def test_saudavel_quando_o_banco_responde():
    resultado = SaudeService(RepositorioFalso(responde=True)).verificar()

    assert resultado.banco == "ok"
    assert resultado.saudavel is True


def test_nao_saudavel_quando_o_banco_nao_responde():
    resultado = SaudeService(RepositorioFalso(responde=False)).verificar()

    assert resultado.banco == "indisponivel"
    assert resultado.saudavel is False
