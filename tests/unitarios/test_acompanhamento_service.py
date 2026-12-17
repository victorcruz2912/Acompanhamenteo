"""
Testes do service das telas (backend/services/acompanhamento_service.py, ADR-0021 e ADR-0022):
os atalhos de período, os filtros recusados, a permissão de ver a comparação com os colegas e
o sino de alertas.
"""
from datetime import date

import pytest

from backend.services.acesso import VER_DISPARIDADE
from backend.services.acompanhamento_service import AcompanhamentoService, Atalho
from backend.services.importacao_service import BaseTratada
from backend.services.indicadores_service import FiltroInvalido, IndicadoresService
from backend.services.tratamento import Periodo, tratar
from tests.fabricas import Linhas, base_de_acompanhamento, cadastro

QUINTA = date(2026, 3, 5)


class RepositorioFalso:
    def __init__(self, base):
        self.base = base

    def carregar_base(self):
        return self.base


def _servico(base=None):
    return AcompanhamentoService(IndicadoresService(RepositorioFalso(base or base_de_acompanhamento())))


def _gestor(permissao):
    return True


def _consulta(permissao):
    return permissao != VER_DISPARIDADE


def test_atalhos_de_periodo():
    # Base de 02/03 a 15/03; a última semana é 09/03 a 15/03; o último dia com lançamento, 05/03.
    assert _servico().atalhos(None, None) == [
        Atalho("Período todo", None, None, True),
        Atalho("Última semana", date(2026, 3, 9), date(2026, 3, 15), False),
        Atalho("Último dia", QUINTA, QUINTA, False)]


def test_atalho_escolhido_fica_marcado():
    atual = [a.rotulo for a in _servico().atalhos(QUINTA, QUINTA) if a.atual]
    assert atual == ["Último dia"]
    # O período todo escrito por extenso também marca "Período todo".
    atual = [a.rotulo for a in _servico().atalhos(date(2026, 3, 2), date(2026, 3, 15)) if a.atual]
    assert atual == ["Período todo"]


def test_base_de_uma_semana_nao_repete_o_atalho():
    # Na base de uma semana só, "Última semana" é o próprio período todo, e não aparece duas vezes.
    semana = Periodo(date(2026, 3, 2), date(2026, 3, 8))
    linhas = Linhas().add("2026-03-04", "08:30", "F1", "RED", "L1", "B1")
    cad = cadastro()
    base = BaseTratada("teste", {}, semana, cad, tratar(linhas.lista, cad, semana))
    assert [a.rotulo for a in _servico(base).atalhos(None, None)] == ["Período todo", "Último dia"]


def test_operador_desconhecido_e_recusado():
    with pytest.raises(FiltroInvalido, match="Operador desconhecido: Z99."):
        _servico().operador("Z99", None, None, _gestor)


def test_situacao_de_ficha_desconhecida_e_recusada():
    with pytest.raises(FiltroInvalido, match="Situação desconhecida: perdidas."):
        _servico().fichas("perdidas", None)


def test_sino_so_para_quem_ve_a_comparacao_com_os_colegas():
    assert _servico().sino(_consulta) is None
    sino = _servico().sino(_gestor)
    assert sino is not None and sino.periodo == "02/03/2026 a 15/03/2026"   # sempre o período todo da base


def test_sem_base_importada_nao_ha_sino():
    servico = AcompanhamentoService(IndicadoresService(RepositorioFalso(None)))
    assert servico.sino(_gestor) is None


def test_sem_a_permissao_a_comparacao_com_os_colegas_nao_aparece():
    servico = _servico()
    assert servico.produtividade(None, None, _gestor).pessoas.padrao is not None
    assert servico.produtividade(None, None, _consulta).pessoas.padrao is None
    assert servico.operador("B1", None, None, _gestor).comparacao is not None
    assert servico.operador("B1", None, None, _consulta).comparacao is None
