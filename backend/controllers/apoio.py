"""
apoio.py: o que os controllers das telas usam em comum (ADR-0019 e ADR-0020).

- indicadores(): o IndicadoresService da requisição, um só por requisição (guardado em g):
  a tela e o sino do topo (ADR-0022) usam a mesma base, lida do banco uma vez. O repositório
  vem de app.extensions (CHAVE_REPOSITORIO_DE_INDICADORES): na aplicação, é o do banco; nos
  testes de rota, um que lê os CSVs, sem banco;
- pode(): se o usuário logado tem a permissão (ADR-0018);
- ler_entrada(): confere o formato do que veio na URL com um schema Pydantic e devolve a
  mensagem de erro já pronta para a tela;
- pasta_das_bases(): onde ficam as bases (ADR-0024). Vem de app.config (CHAVE_PASTA_DAS_BASES),
  para os testes usarem uma pasta deles; na aplicação, é o parâmetro PASTA_DAS_BASES.
"""
from pathlib import Path

from flask import current_app, g, request
from pydantic import BaseModel, ValidationError

from backend.config import parametros as P
from backend.server.sessao import obter_sessao
from backend.services import acesso
from backend.services.indicadores_service import IndicadoresService

CHAVE_REPOSITORIO_DE_INDICADORES = "repositorio_de_indicadores"
CHAVE_PASTA_DAS_BASES = "PASTA_DAS_BASES"
RAIZ_DO_PROJETO = P.PASTA_DAS_BASES.parents[1]   # os caminhos aparecem na tela a partir daqui
HTTP_PEDIDO_INVALIDO = 400


def pasta_das_bases() -> Path:
    return Path(current_app.config.get(CHAVE_PASTA_DAS_BASES, P.PASTA_DAS_BASES))


def indicadores() -> IndicadoresService:
    if "indicadores" not in g:
        g.indicadores = IndicadoresService(current_app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES](obter_sessao()))
    return g.indicadores


def pode(permissao: str) -> bool:
    return acesso.pode(g.usuario.perfil, permissao)


def ler_entrada(schema: type[BaseModel], rotulos: dict[str, str], **extras):
    """(entrada, None) se o formato está certo; (None, mensagem) se não está."""
    valores = {campo: request.args.get(campo, "") for campo in schema.model_fields if campo not in extras}
    try:
        return schema(**valores, **extras), None
    except ValidationError as erro:
        campo = str(erro.errors()[0]["loc"][0])
        return None, f"Valor inválido no filtro \"{rotulos.get(campo, campo)}\". Confira o que foi digitado."


def preenchidos(campos) -> dict[str, str]:
    """Os campos da URL que vieram preenchidos: o formulário volta com eles e os links os repetem."""
    return {campo: request.args[campo] for campo in campos if request.args.get(campo)}
