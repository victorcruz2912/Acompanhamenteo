"""
Testes do service das telas (backend/services/acompanhamento_service.py, ADR-0021 a ADR-0023):
os atalhos de período, os filtros recusados, a permissão de ver a comparação com os colegas, o
dia escolhido na tela Fichas e o sino de alertas.
"""
from datetime import date

import pytest

from backend.services.acesso import VER_DISPARIDADE, VER_INDICADORES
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


@pytest.mark.parametrize("dia, mensagem", [
    (date(2026, 3, 7), "07/03/2026 cai num fim de semana, sem expediente"),
    (date(2026, 3, 16), "O dia 16/03/2026 está fora da base importada"),
])
def test_dia_fora_da_base_ou_no_fim_de_semana_e_recusado(dia, mensagem):
    with pytest.raises(FiltroInvalido, match=mensagem):
        _servico().fichas(None, None, dia)


def test_dia_util_sem_lancamento_avisa_e_nao_inventa_busca():
    # 06/03 (sexta) não tem lançamento na base pequena: pode ter sido feriado. F3 continua na fila,
    # mas não aparece como "sem busca" nem gera alerta, e nada conta como tentativa.
    tela = _servico().fichas(None, None, date(2026, 3, 6))
    assert "pode ter sido feriado" in tela.aviso
    assert tela.linhas == [] and tela.alertas.principais == [] and tela.alertas.informativos == []
    assert [(d.rotulo, d.valor) for d in tela.resumo][3] == ("Na fila", "1")


def test_opcoes_de_dia_sao_os_dias_com_lancamento_do_mais_recente_para_o_mais_antigo():
    opcoes = _servico().opcoes_de_dia(date(2026, 3, 3))
    assert [(o.valor, o.atual) for o in opcoes] == [
        ("2026-03-05", False), ("2026-03-04", False), ("2026-03-03", True), ("2026-03-02", False)]
    assert opcoes[0].texto == "05/03/2026 (qui)"


def test_sino_de_fichas_para_todos_e_de_produtividade_so_para_quem_ve_a_comparacao():
    consulta = _servico().sino(_consulta)
    assert consulta.produtividade is None and consulta.fichas.dia == "05/03/2026"   # o último dia com lançamento
    gestor = _servico().sino(_gestor)
    assert gestor.produtividade.periodo == "02/03/2026 a 15/03/2026"              # sempre o período todo da base
    assert gestor.fichas.dia == "05/03/2026"
    # Na base pequena, em 05/03, F3 (urgente) estava na fila e não foi buscada: alerta urgente.
    assert [(a.id_ficha, a.nivel) for a in gestor.fichas.alertas] == [("F3", "urgente")]
    assert gestor.quantidade == 1


def test_sem_permissao_de_ver_os_indicadores_nao_ha_alertas_de_fichas():
    assert _servico().sino(lambda permissao: permissao not in (VER_INDICADORES, VER_DISPARIDADE)) is None


def test_sem_base_importada_nao_ha_sino():
    servico = AcompanhamentoService(IndicadoresService(RepositorioFalso(None)))
    assert servico.sino(_gestor) is None
    assert servico.sino(_consulta) is None


def test_sem_a_permissao_a_comparacao_com_os_colegas_nao_aparece():
    servico = _servico()
    assert servico.produtividade(None, None, _gestor).pessoas.padrao is not None
    assert servico.produtividade(None, None, _consulta).pessoas.padrao is None
    assert servico.operador("B1", None, None, _gestor).comparacao is not None
    assert servico.operador("B1", None, None, _consulta).comparacao is None
