"""
Testes de INTEGRAÇÃO da importação com o banco de teste.
Cada teste roda numa transação desfeita ao final (fixture "sessao").
"""
import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from backend.models import Ficha, Importacao, Lancamento, Ocorrencia
from backend.repositories.importacao_repository import ImportacaoRepository
from backend.services.importacao_service import ImportacaoService

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"


def _contar(sessao, modelo):
    return sessao.scalar(select(func.count()).select_from(modelo))


def test_importacao_grava_a_base_tratada(sessao):
    resultado = ImportacaoService(ImportacaoRepository(sessao)).importar(PASTA)
    assert resultado.inconsistencias == []
    assert _contar(sessao, Lancamento) == 696          # 695 do arquivo + 1 gerado
    assert _contar(sessao, Ficha) == 98
    assert _contar(sessao, Ocorrencia) == sum(resultado.ocorrencias_por_regra.values())
    # O registro gerado fica com o NULL do banco (e não com o texto JSON "null").
    assert sessao.scalar(text("select count(*) from lancamento "
                              "where gerado_pelo_tratamento and valores_originais is null")) == 1


def test_nova_importacao_substitui_a_anterior(sessao):
    servico = ImportacaoService(ImportacaoRepository(sessao))
    servico.importar(PASTA)
    servico.importar(PASTA)
    assert _contar(sessao, Importacao) == 1
    assert _contar(sessao, Lancamento) == 696


def test_marcas_gravadas_coincidem_com_as_ocorrencias(sessao):
    """descartado e sinalizado são gravados; este teste prova que coincidem com os motivos."""
    ImportacaoService(ImportacaoRepository(sessao)).importar(PASTA)
    divergentes = sessao.scalar(text("""
        select count(*) from lancamento l
        where l.descartado <> exists (select 1 from ocorrencia o where o.id_lancamento = l.id and o.acao = 'descartado')
           or l.sinalizado <> exists (select 1 from ocorrencia o where o.id_lancamento = l.id
                                      and o.acao in ('imputado', 'inferido', 'sinalizado', 'inserido'))
    """))
    assert divergentes == 0


LINHAS_ESTRANHAS = {
    "producao.csv": "9001;2026-03-04;10:00;F00041;NORMAL;REC;COLABORADOR-COM-NOME-NO-LUGAR-DO-ID;C03;Área 1;conforme;",
    "tipos_atividade.csv": "RECX;Teste;Líder de equipe;teste;3",
}


@pytest.mark.parametrize("arquivo,linha", [
    ("producao.csv", LINHAS_ESTRANHAS["producao.csv"]),                     # texto longo num campo de id
    ("producao.csv", "99999999999;2026-03-04;10:00;F00041;NORMAL;DIS;C11;;Área 1;;"),  # id gigante
    ("tipos_atividade.csv", LINHAS_ESTRANHAS["tipos_atividade.csv"]),       # código com 4 letras
])
def test_linha_estranha_na_base_nao_derruba_a_importacao(sessao, tmp_path, arquivo, linha):
    """A base de verificação da comissão pode trazer valores fora do formato do dicionário."""
    for csv in PASTA.glob("*.csv"):
        shutil.copy(csv, tmp_path / csv.name)
    with (tmp_path / arquivo).open("a", encoding="utf-8") as f:
        f.write("\n" + linha)
    resultado = ImportacaoService(ImportacaoRepository(sessao)).importar(tmp_path)
    assert resultado.inconsistencias == []


def test_colaborador_com_expediente_invertido_continua_com_a_producao_creditada(sessao, tmp_path):
    """ADR-0014, P3: sem ela, a produção inteira de C01 sumia dos indicadores."""
    for csv in PASTA.glob("*.csv"):
        shutil.copy(csv, tmp_path / csv.name)
    arquivo = tmp_path / "colaboradores.csv"
    texto = arquivo.read_text(encoding="utf-8-sig").replace(
        "C01;Ana Ribeiro;Buscador;Equipe 1;08:00;17:00", "C01;Ana Ribeiro;Buscador;Equipe 1;17:00;08:00")
    arquivo.write_text(texto, encoding="utf-8-sig")
    resultado = ImportacaoService(ImportacaoRepository(sessao)).importar(tmp_path)
    assert resultado.sinalizadas == 17                    # igual à base original
    assert any("C01" not in a and "horario" in a for a in resultado.avisos)
    creditados = sessao.scalar(text("select count(*) from lancamento where id_buscador_creditado = 'C01'"))
    assert creditados > 0