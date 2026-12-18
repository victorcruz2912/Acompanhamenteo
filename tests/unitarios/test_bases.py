"""
Testes da lista de bases (backend/services/bases.py, ADR-0024): quantas bases o sistema tem,
qual é a padrão e qual está em uso.

Cada teste monta as pastas que precisa em tmp_path, com cópias dos CSVs da base fornecida: os
números esperados vêm da própria importação (processar), não de valores fixos.
"""
import shutil
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.services import bases as B
from backend.services.importacao_service import impressao_digital, processar
from backend.services.indicadores import qualidade
from backend.services.tratamento import Periodo
from backend.validators.csv_schemas import COLUNAS

RAIZ = Path(__file__).resolve().parents[2]
BASE_FORNECIDA = RAIZ / "database" / "dados"
CSVS = sorted(COLUNAS)


def _copiar_base(destino: Path, leiame: str | None = None, so: list[str] | None = None) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    for nome in so if so is not None else CSVS:
        shutil.copyfile(BASE_FORNECIDA / nome, destino / nome)
    if leiame is not None:
        (destino / B.LEIAME).write_text(leiame, encoding="utf-8")
    return destino


def _mudar_um_byte(pasta: Path, arquivo: str = "ausencias.csv") -> Path:
    with (pasta / arquivo).open("ab") as f:
        f.write(b"\n")
    return pasta


@pytest.fixture
def pasta(tmp_path):
    """
    A pasta das bases: a base padrão (com LEIAME), outra completa sem LEIAME (com um byte a mais,
    para ser outra base), uma incompleta e uma pasta sem CSV.
    """
    raiz = _copiar_base(tmp_path / "dados", leiame="# Base padrão\n\nA base da comissão.\n")
    _mudar_um_byte(_copiar_base(raiz / "outra"))
    _copiar_base(raiz / "incompleta", so=["producao.csv"])
    (raiz / "sem-csv").mkdir()
    return raiz


def _importada(pasta: Path, origem: str | None = None):
    """O que o repositório entrega da base em uso (só os campos que a lista usa)."""
    return SimpleNamespace(arquivos=impressao_digital(pasta), origem=origem or str(pasta),
                           periodo=Periodo(datetime(2026, 3, 2).date(), datetime(2026, 3, 15).date()),
                           realizada_em=datetime(2026, 12, 17, 9, 30))


def test_lista_a_pasta_padrao_e_as_subpastas_com_os_csvs(pasta):
    lista = B.listar_bases(pasta, RAIZ)
    assert [b.chave for b in lista] == [B.CHAVE_DA_PADRAO, "incompleta", "outra"]   # "sem-csv" não é base
    assert [b.padrao for b in lista] == [True, False, False]
    assert [b.completa for b in lista] == [True, False, True]


def test_conta_so_as_bases_que_podem_ser_usadas(pasta):
    bases = B.bases_do_sistema(pasta, RAIZ, None)
    assert bases.quantidade == 2
    assert bases.padrao.chave == B.CHAVE_DA_PADRAO
    assert bases.pela_chave("outra").nome == "outra" and bases.pela_chave("../fora") is None


def test_base_incompleta_diz_o_que_falta(pasta):
    incompleta = B.bases_do_sistema(pasta, RAIZ, None).pela_chave("incompleta")
    assert incompleta.faltam == [n for n in CSVS if n != "producao.csv"]
    assert incompleta.arquivos == {}                              # sem impressão digital: não pode estar em uso


def test_nome_e_descricao_vem_do_leiame(tmp_path):
    pasta = _copiar_base(tmp_path / "b", leiame=(
        "# Minha base\n\nPrimeira `linha` do\nparágrafo, **com destaque**.\n\nOutro parágrafo.\n"))
    base = B.listar_bases(pasta, RAIZ)[0]
    assert (base.nome, base.descricao) == ("Minha base", "Primeira linha do parágrafo, com destaque.")


def test_sem_leiame_o_nome_e_o_da_pasta(pasta):
    outra = B.bases_do_sistema(pasta, RAIZ, None).pela_chave("outra")
    assert (outra.nome, outra.descricao) == ("outra", "")


def test_linhas_e_periodo_iguais_aos_da_importacao(pasta):
    base = B.listar_bases(pasta, RAIZ)[0]
    importada = processar(pasta)[0]
    assert base.linhas_de_producao == qualidade(importada).linhas_do_arquivo
    assert base.periodo == importada.periodo


def test_arquivo_de_producao_ilegivel(tmp_path):
    pasta = _copiar_base(tmp_path / "b")
    (pasta / "producao.csv").write_bytes(b"\xff\xfe\x00 lixo")
    base = B.listar_bases(pasta, RAIZ)[0]
    assert not base.completa and "UTF-8" in base.problema


def test_arquivo_de_producao_sem_a_coluna_data(tmp_path):
    pasta = _copiar_base(tmp_path / "b")
    (pasta / "producao.csv").write_text("a;b\n1;2\n", encoding="utf-8")
    assert B.listar_bases(pasta, RAIZ)[0].problema == "producao.csv sem a coluna data"


def test_pasta_das_bases_que_nao_existe(tmp_path):
    assert B.listar_bases(tmp_path / "nao-existe", RAIZ) == []


# --- A base em uso ---

def test_base_em_uso_e_reconhecida_pela_impressao_digital(pasta):
    bases = B.bases_do_sistema(pasta, RAIZ, _importada(pasta / "outra"))
    assert [b.chave for b in bases.lista if b.em_uso] == ["outra"]
    assert bases.em_uso.nome == "outra" and bases.em_uso.base.chave == "outra"
    assert bases.em_uso.importada_em == datetime(2026, 12, 17, 9, 30)
    assert bases.avisos == []


def test_bases_com_os_mesmos_arquivos_aparecem_as_duas_em_uso(pasta):
    """'copia' tem os mesmos arquivos da base padrão: a mesma impressão digital."""
    _copiar_base(pasta / "copia")
    bases = B.bases_do_sistema(pasta, RAIZ, _importada(pasta))
    assert [b.chave for b in bases.lista if b.em_uso] == [B.CHAVE_DA_PADRAO, "copia"]
    assert bases.em_uso.nome == "Base padrão"                   # o nome da primeira da lista


def test_um_byte_diferente_e_outra_base(pasta, tmp_path):
    alterada = _mudar_um_byte(_copiar_base(tmp_path / "alterada"), "producao.csv")
    bases = B.bases_do_sistema(pasta, RAIZ, _importada(alterada))
    assert not any(b.em_uso for b in bases.lista)
    assert bases.em_uso.base is None and bases.em_uso.nome == "pasta alterada"
    assert bases.avisos and "não está na lista" in bases.avisos[0]


def test_base_enviada_pela_tela_mostra_a_origem_gravada(pasta, tmp_path):
    alterada = _mudar_um_byte(_copiar_base(tmp_path / "alterada"), "producao.csv")
    bases = B.bases_do_sistema(pasta, RAIZ, _importada(alterada, origem="enviada pela tela por chefe"))
    assert bases.em_uso.nome == bases.em_uso.origem == "enviada pela tela por chefe"


def test_sem_base_importada_nenhuma_esta_em_uso(pasta):
    bases = B.bases_do_sistema(pasta, RAIZ, None)
    assert bases.em_uso is None and not any(b.em_uso for b in bases.lista)


# --- Caminhos: a tela nunca mostra o caminho completo do computador ---

def test_caminho_dentro_do_projeto_aparece_relativo():
    assert B.mostrar_caminho(BASE_FORNECIDA, RAIZ) == "database/dados"
    assert B.mostrar_caminho(BASE_FORNECIDA / "base-de-teste", RAIZ) == "database/dados/base-de-teste"


def test_caminho_fora_do_projeto_aparece_so_com_o_nome_da_pasta(tmp_path):
    assert B.mostrar_caminho(tmp_path / "minha-base", RAIZ) == "minha-base"


def test_origem_com_caminho_completo_aparece_sem_ele(pasta):
    bases = B.bases_do_sistema(pasta, RAIZ, _importada(BASE_FORNECIDA))
    assert bases.em_uso.origem == "pasta database/dados"
