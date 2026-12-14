"""
Testes UNITÁRIOS da leitura dos CSVs (etapa Extrair).

Usam a fixture tmp_path do pytest: uma pasta temporária, criada e apagada a cada
teste. Importam: a base de verificação da comissão pode ter problemas também nas
tabelas de apoio, e eles não podem derrubar a importação.
"""
import shutil
from pathlib import Path

import pytest

from backend.services.leitura_csv import ErroDeImportacao, ler_cadastro

BASE = Path(__file__).resolve().parents[2] / "database" / "dados"


@pytest.fixture
def pasta(tmp_path):
    for arquivo in BASE.glob("*.csv"):
        shutil.copy(arquivo, tmp_path / arquivo.name)
    return tmp_path


def _acrescentar(pasta, arquivo, linha):
    with (pasta / arquivo).open("a", encoding="utf-8") as f:
        f.write("\n" + linha)


def test_base_fornecida_e_lida_sem_avisos(pasta):
    cadastro = ler_cadastro(pasta)
    assert (len(cadastro.colaboradores), len(cadastro.tipos), len(cadastro.ausencias)) == (11, 7, 18)
    assert cadastro.avisos == []


def test_arquivo_ausente_interrompe_com_mensagem_clara(pasta):
    (pasta / "colaboradores.csv").unlink()
    with pytest.raises(ErroDeImportacao, match="não encontrado"):
        ler_cadastro(pasta)


def test_coluna_ausente_interrompe_com_mensagem_clara(pasta):
    (pasta / "ausencias.csv").write_text("id_colaborador;data\nC01;2026-03-03\n", encoding="utf-8")
    with pytest.raises(ErroDeImportacao, match="colunas ausentes"):
        ler_cadastro(pasta)


def test_colaborador_com_expediente_invertido_e_mantido_sem_horarios(pasta):
    """ADR-0014, P3: o expediente é desconsiderado, mas a pessoa continua no cadastro."""
    _acrescentar(pasta, "colaboradores.csv", "C99;Fulano;Buscador;Equipe 1;17:00;08:00;12:00;8;terça;2024-01-01")
    colaborador = ler_cadastro(pasta).colaboradores["C99"]
    assert (colaborador.horario_inicio, colaborador.horario_fim, colaborador.inicio_almoco) == (None, None, None)
    assert colaborador.funcao == "Buscador"


def test_um_horario_ilegivel_desconsidera_o_expediente_inteiro(pasta):
    _acrescentar(pasta, "colaboradores.csv", "C99;Fulano;Buscador;Equipe 1;oito horas;17:00;12:00;8;terça;2024-01-01")
    cadastro = ler_cadastro(pasta)
    assert cadastro.colaboradores["C99"].horario_fim is None  # o conjunto inteiro
    assert any("o restante da linha foi mantido" in aviso for aviso in cadastro.avisos)


def test_colaborador_com_data_de_inicio_ilegivel_e_mantido_sem_a_data(pasta):
    _acrescentar(pasta, "colaboradores.csv", "C99;Fulano;Buscador;Equipe 1;08:00;17:00;12:00;8;terça;ontem")
    colaborador = ler_cadastro(pasta).colaboradores["C99"]
    assert colaborador.data_inicio is None and colaborador.horario_inicio is not None


def test_colaborador_sem_identificador_e_ignorado(pasta):
    _acrescentar(pasta, "colaboradores.csv", ";Fulano;Buscador;Equipe 1;08:00;17:00;12:00;8;terça;2024-01-01")
    cadastro = ler_cadastro(pasta)
    assert len(cadastro.colaboradores) == 11 and any("ignorada" in aviso for aviso in cadastro.avisos)


def test_tipo_de_atividade_com_ordem_ilegivel_e_mantido(pasta):
    """Sem o P3, um ordem_etapa inválido apagaria o tipo, e todos os lançamentos dele seriam descartados."""
    _acrescentar(pasta, "tipos_atividade.csv", "XYZ;Teste;Líder de equipe;teste;três")
    tipo = ler_cadastro(pasta).tipos["XYZ"]
    assert tipo.ordem_etapa is None and tipo.responsavel == "Líder de equipe"


def test_ausencia_sem_data_e_ignorada(pasta):
    _acrescentar(pasta, "ausencias.csv", "C01;;folga")
    cadastro = ler_cadastro(pasta)
    assert len(cadastro.ausencias) == 18 and any("ignorada" in aviso for aviso in cadastro.avisos)


def test_codigo_de_atividade_fora_do_formato_vira_aviso(pasta):
    _acrescentar(pasta, "tipos_atividade.csv", "RECX;Teste;Líder de equipe;teste;3")
    cadastro = ler_cadastro(pasta)
    assert "RECX" not in cadastro.tipos and any("codigo" in aviso for aviso in cadastro.avisos)


def test_codigo_de_atividade_minusculo_e_aceito_e_padronizado(pasta):
    _acrescentar(pasta, "tipos_atividade.csv", " xyz ;Teste;Líder de equipe;teste;3")
    assert "XYZ" in ler_cadastro(pasta).tipos


def test_funcao_responsavel_que_ninguem_tem_vira_aviso(pasta):
    _acrescentar(pasta, "tipos_atividade.csv", "XYZ;Teste;Lider de equipe;teste;3")  # sem acento
    assert any("Lider de equipe" in aviso for aviso in ler_cadastro(pasta).avisos)


def test_colaborador_repetido_mantem_o_primeiro(pasta):
    _acrescentar(pasta, "colaboradores.csv", "C01;Outra Pessoa;Buscador;Equipe 2;08:00;17:00;12:00;8;terça;2024-01-01")
    cadastro = ler_cadastro(pasta)
    assert cadastro.colaboradores["C01"].nome == "Ana Ribeiro"
    assert any("C01 repetido" in aviso for aviso in cadastro.avisos)


def test_ausencia_de_colaborador_inexistente_vira_aviso(pasta):
    _acrescentar(pasta, "ausencias.csv", "C77;2026-03-04;folga")
    cadastro = ler_cadastro(pasta)
    assert ("C77",) not in {(k[0],) for k in cadastro.ausencias}
    assert any("C77" in aviso for aviso in cadastro.avisos)


def test_ausencia_repetida_mantem_a_primeira(pasta):
    _acrescentar(pasta, "ausencias.csv", "C01;2026-03-03;ferias")
    cadastro = ler_cadastro(pasta)
    assert len(cadastro.ausencias) == 18
    assert any("repetida" in aviso for aviso in cadastro.avisos)