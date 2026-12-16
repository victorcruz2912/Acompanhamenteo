"""
Testes do IndicadoresService: as regras de USO dos indicadores (filtros e base ausente).
Usa um repositório falso, sem banco (mesmo padrão do SaudeService).
"""
from datetime import date

import pytest

from backend.services.indicadores_service import FiltroInvalido, IndicadoresService, SemBaseImportada
from backend.services.tratamento import Periodo
from tests.fabricas import Linhas


class RepositorioFalso:
    def __init__(self, base):
        self.base, self.leituras = base, 0

    def carregar_base(self):
        self.leituras += 1
        return self.base


def _servico(base="padrao"):
    if base == "padrao":
        base = (Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
                .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme").base())
    return IndicadoresService(RepositorioFalso(base))


def test_sem_base_importada():
    with pytest.raises(SemBaseImportada):
        _servico(base=None).producao()


def test_sem_filtro_vale_o_periodo_da_base():
    assert _servico().periodo() == Periodo(date(2026, 3, 2), date(2026, 3, 15))


def test_data_inicial_depois_da_final_e_recusada():
    with pytest.raises(FiltroInvalido, match="posterior"):
        _servico().periodo(date(2026, 3, 10), date(2026, 3, 5))


def test_periodo_fora_da_base_e_recusado():
    with pytest.raises(FiltroInvalido, match="dentro da base"):
        _servico().producao(inicio=date(2026, 2, 27))


def test_atividade_desconhecida_e_recusada_e_minusculas_sao_aceitas():
    with pytest.raises(FiltroInvalido, match="desconhecido"):
        _servico().producao(atividade="XYZ")
    assert {x.atividade for x in _servico().producao(atividade="rec")} == {"REC conforme"}


def test_comparacao_sem_periodos_usa_semana_1_e_semana_2():
    comparacao = _servico().comparacao()
    assert (comparacao.referencia.fim, comparacao.comparado.inicio) == (date(2026, 3, 8), date(2026, 3, 9))


def test_comparacao_com_periodos_informados():
    comparacao = _servico().comparacao(referencia=(date(2026, 3, 2), date(2026, 3, 4)),
                                       comparado=(date(2026, 3, 9), date(2026, 3, 11)))
    assert comparacao.referencia == Periodo(date(2026, 3, 2), date(2026, 3, 4))
    linha = next(x for x in comparacao.por_pessoa if (x.grupo, x.atividade) == ("B1", "REC conforme"))
    assert (linha.quantidade_referencia, linha.quantidade_comparada, linha.horas_referencia) == (1, 0, 24.0)


def test_comparacao_com_um_periodo_so_e_recusada():
    with pytest.raises(FiltroInvalido, match="dois períodos"):
        _servico().comparacao(referencia=(date(2026, 3, 2), date(2026, 3, 8)))


def test_base_de_uma_semana_so_exige_os_periodos():
    base = Linhas().add("2026-03-02", "08:30", "F1", "RED", "L1", "B1").base()
    base.periodo = Periodo(date(2026, 3, 2), date(2026, 3, 8))
    with pytest.raises(FiltroInvalido, match="uma semana só"):
        IndicadoresService(RepositorioFalso(base)).comparacao()


def test_evolucao_usa_o_periodo_e_a_atividade_do_filtro():
    evolucao = _servico().evolucao(date(2026, 3, 2), date(2026, 3, 15), atividade="rec")
    assert len(evolucao.semanas) == 2
    assert {x.atividade for x in evolucao.comparacoes[0].por_pessoa} == {"REC conforme"}


def test_validar_filtros_confere_periodo_e_atividade():
    assert _servico().validar_filtros(date(2026, 3, 9)) == Periodo(date(2026, 3, 9), date(2026, 3, 15))
    with pytest.raises(FiltroInvalido, match="desconhecido"):
        _servico().validar_filtros(atividade="XYZ")
    with pytest.raises(FiltroInvalido, match="dentro da base"):
        _servico().validar_filtros(fim=date(2026, 4, 1))


def test_a_base_e_lida_uma_vez_por_instancia():
    servico = _servico()
    servico.producao()
    servico.jornada()
    servico.solicitacoes()
    assert servico._repositorio.leituras == 1

def test_disparidade_usa_o_filtro_de_periodo_e_os_parametros_oficiais():
    with pytest.raises(FiltroInvalido):
        _servico().disparidade(date(2026, 3, 1), date(2026, 3, 5))
    d = _servico().disparidade(date(2026, 3, 2), date(2026, 3, 8))
    assert (d.periodo, d.limite_percentual, d.minimo_de_tentativas_da_pessoa, d.minimo_de_tentativas_da_area,
            d.minimo_de_pessoas) == (Periodo(date(2026, 3, 2), date(2026, 3, 8)), 40.0, 10, 10, 3)
    assert d.aviso_do_grupo is not None  # uma ficha só: não há dados para comparar
