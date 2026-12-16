"""
Indicadores lidos do BANCO: o mesmo resultado que os calculados direto dos CSVs.

Prova que gravar e ler de volta não muda nenhum número (requisito de cálculos
reproduzíveis): o repository remonta exatamente a base que a importação tratou.
Cada teste roda numa transação desfeita ao final (fixture "sessao").
"""
from datetime import date
from pathlib import Path

import pytest

from backend.repositories.importacao_repository import ImportacaoRepository
from backend.repositories.indicadores_repository import IndicadoresRepository
from backend.services.importacao_service import ImportacaoService, processar
from backend.services.indicadores_service import IndicadoresService, SemBaseImportada

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"


class RepositorioDosCSVs:
    def carregar_base(self):
        return processar(PASTA)[0]


def test_sem_importacao_nao_ha_base(sessao):
    assert IndicadoresRepository(sessao).carregar_base() is None
    with pytest.raises(SemBaseImportada):
        IndicadoresService(IndicadoresRepository(sessao)).qualidade()


@pytest.mark.parametrize("inicio, fim", [(None, None), (date(2026, 3, 2), date(2026, 3, 8))])
def test_indicadores_do_banco_sao_iguais_aos_dos_csvs(sessao, inicio, fim):
    ImportacaoService(ImportacaoRepository(sessao)).importar(PASTA)
    do_banco = IndicadoresService(IndicadoresRepository(sessao))
    dos_csvs = IndicadoresService(RepositorioDosCSVs())

    for pergunta in ("producao", "disparidade", "jornada", "dias_sem_registro", "solicitacoes"):
        assert getattr(do_banco, pergunta)(inicio, fim) == getattr(dos_csvs, pergunta)(inicio, fim), pergunta
    assert do_banco.comparacao() == dos_csvs.comparacao()
    assert do_banco.qualidade() == dos_csvs.qualidade()


def test_base_lida_do_banco_tem_os_mesmos_registros(sessao):
    ImportacaoService(ImportacaoRepository(sessao)).importar(PASTA)
    base = IndicadoresRepository(sessao).carregar_base()
    assert len(base.tratamento.lancamentos) == 696          # 695 do arquivo + 1 gerado
    assert sum(l.descartado for l in base.tratamento.lancamentos) == 15
    assert sum(l.sinalizado for l in base.tratamento.lancamentos) == 17
    assert (base.periodo.inicio, base.periodo.fim, base.periodo.informado) == (date(2026, 3, 2), date(2026, 3, 15), False)