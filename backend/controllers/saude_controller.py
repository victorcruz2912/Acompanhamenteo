"""
saude_controller.py: atende a requisição GET /saude.

Camada: CONTROLLER. Segue a regra de ouro (ADR-0002): não contém regra de negócio.
Ele só:
  1. monta as dependências (sessão → repository → service);
  2. pede ao service o resultado;
  3. traduz o resultado em resposta HTTP.

Montar as dependências aqui, em vez de o service criá-las sozinho, é chamado
de "injeção de dependência". É o que permite trocar o repositório real por um
falso nos testes.
"""
from flask import jsonify

from backend.repositories.saude_repository import SaudeRepository
from backend.server.sessao import obter_sessao
from backend.services.saude_service import SaudeService

HTTP_OK = 200
HTTP_SERVICO_INDISPONIVEL = 503


def verificar():
    service = SaudeService(SaudeRepository(obter_sessao()))
    resultado = service.verificar()

    status = HTTP_OK if resultado.saudavel else HTTP_SERVICO_INDISPONIVEL
    return jsonify(aplicacao=resultado.aplicacao, banco=resultado.banco), status
