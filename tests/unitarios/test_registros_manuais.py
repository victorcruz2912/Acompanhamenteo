"""
Testes dos registros adicionados pela tela (ADR-0026): o formulário vira uma linha da planilha, a linha
entra no fim do arquivo e passa pelas mesmas regras de tratamento, e a impressão digital da base não muda.
Sem banco: o repositório da importação é um falso, que guarda tudo em listas.
"""
import shutil
from datetime import date, time
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.config import parametros as P
from backend.services import registros_manuais as R
from backend.services.importacao_service import (
    BaseGuardada, ImportacaoService, RegistroManual, chave_da_base, impressao_digital, juntar_registros,
    ler_conteudo, processar,
)
from backend.services.leitura_csv import ErroDeImportacao
from backend.validators.cadastro_schemas import ColaboradorNovo, LancamentoNovo, mensagens
from backend.validators.csv_schemas import COLUNAS

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"


@pytest.fixture(scope="module")
def base():
    return processar(PASTA)[0]


def _colaborador(**mudancas):
    dados = dict(id_colaborador="z90", nome="Pessoa Nova", funcao="Buscador", equipe="Equipe 9",
                 horario_inicio="08:00", horario_fim="17:00", inicio_almoco="12:00", jornada_diaria_h="8",
                 folga_semanal="nenhuma", data_inicio="2024-01-02")
    dados.update(mudancas)
    return ColaboradorNovo(**dados)


def _lancamento(base, **mudancas):
    """Uma busca (RED) de uma ficha nova, no primeiro dia útil do período, por um buscador da base."""
    buscador = next(c.id_colaborador for c in base.cadastro.colaboradores.values() if c.funcao == P.FUNCAO_BUSCADOR)
    lider = next(c.id_colaborador for c in base.cadastro.colaboradores.values() if c.funcao == P.FUNCAO_LIDER)
    dados = dict(data=base.periodo.inicio.isoformat(), hora="09:00", id_ficha="nova-1", prioridade="NORMAL",
                 codigo_atividade=P.RED, id_responsavel=lider, id_buscador=buscador, area="Área 1")
    dados.update(mudancas)
    return LancamentoNovo(**dados)


class RepositorioFalso:
    def __init__(self, guardada=None):
        self.registros, self.substituidas, self.guardada = [], [], guardada

    def registros_da_base(self, chave):
        return [r for c, r in self.registros if c == chave]

    def guardar_registro(self, chave, registro):
        self.registros.append((chave, registro))

    def base_guardada(self):
        return self.guardada

    def substituir_base(self, base):
        self.substituidas.append(base)
        return len(self.substituidas)


# --- Formulários ---------------------------------------------------------------------------
def test_colaborador_codigo_fica_em_maiusculas():
    assert _colaborador().id_colaborador == "Z90"


def test_colaborador_almoco_fora_do_expediente_e_recusado():
    with pytest.raises(ValidationError) as erro:
        _colaborador(inicio_almoco="18:00")
    assert mensagens(erro.value, {}) == ["O início do almoço precisa estar dentro do expediente."]


def test_colaborador_folga_fora_da_lista_e_recusada():
    with pytest.raises(ValidationError):
        _colaborador(folga_semanal="feriado")


def test_campo_vazio_pede_para_preencher():
    with pytest.raises(ValidationError) as erro:
        _colaborador(nome="")
    assert mensagens(erro.value, {"nome": "Nome"}) == ['Preencha o campo "Nome".']


@pytest.mark.parametrize("mudancas, trecho", [
    ({"id_buscador": ""}, "informe o buscador"),                                   # RED é etapa de busca
    ({"codigo_atividade": P.DIS}, "não tem buscador"),                             # DIS não tem buscador
    ({"codigo_atividade": P.REC}, "resultado da conferência"),                     # REC pede o resultado
    ({"resultado_conferencia": P.CONFORME}, "só vale para o recebimento"),
    ({"area": ""}, None),
])
def test_lancamento_segue_os_campos_de_cada_etapa(base, mudancas, trecho):
    with pytest.raises(ValidationError) as erro:
        _lancamento(base, **mudancas)
    if trecho:
        assert trecho in " ".join(mensagens(erro.value, {}))


def test_lancamento_de_recebimento_com_resultado_e_aceito(base):
    e = _lancamento(base, codigo_atividade="rec", resultado_conferencia=P.CONFORME)
    assert e.codigo_atividade == P.REC


# --- O que depende da base -----------------------------------------------------------------
def test_data_fora_do_periodo_da_base_e_recusada(base):
    e = _lancamento(base, data=(base.periodo.fim.replace(year=base.periodo.fim.year + 1)).isoformat())
    assert "dentro do período" in R.conferir_lancamento(e, base)


def test_pessoa_fora_do_cadastro_e_recusada(base):
    e = _lancamento(base, id_buscador="NINGUEM")
    assert "não está no cadastro" in R.conferir_lancamento(e, base)


def test_lancamento_valido_passa(base):
    assert R.conferir_lancamento(_lancamento(base), base) is None


def test_codigo_repetido_e_recusado(base):
    existente = next(iter(base.cadastro.colaboradores))
    assert "Já existe" in R.conferir_colaborador(_colaborador(id_colaborador=existente), base)
    assert R.conferir_colaborador(_colaborador(), base) is None


def test_proximo_id_e_o_maior_mais_um(base):
    maior = max(l.id_lancamento for l in base.tratamento.lancamentos if l.id_lancamento is not None)
    assert R.proximo_id_de_lancamento(base) == str(maior + 1)


def test_valores_seguem_as_colunas_e_o_formato_da_planilha(base):
    valores = R.valores_do_lancamento(_lancamento(base), "999")
    assert list(valores) == COLUNAS["producao.csv"]
    assert valores["data"] == base.periodo.inicio.isoformat() and valores["hora"] == "09:00"
    assert list(R.valores_do_colaborador(_colaborador())) == COLUNAS["colaboradores.csv"]


def test_opcoes_vem_da_propria_base(base):
    opcoes = R.opcoes_do_formulario(base)
    assert {c for c, _ in opcoes.pessoas} == set(base.cadastro.colaboradores)
    assert {c for c, _ in opcoes.etapas} == set(base.cadastro.tipos)
    assert opcoes.areas and opcoes.periodo == base.periodo


# --- A linha entra no fim do arquivo -------------------------------------------------------
def test_juntar_acrescenta_no_fim_com_aspas_quando_precisa(tmp_path):
    origem, destino = tmp_path / "origem", tmp_path / "destino"
    origem.mkdir(), destino.mkdir()
    for nome in COLUNAS:
        shutil.copyfile(PASTA / nome, origem / nome)
    (origem / "ausencias.csv").write_bytes((PASTA / "ausencias.csv").read_bytes().rstrip(b"\r\n"))  # sem quebra no fim
    valores = {c: "" for c in COLUNAS["producao.csv"]} | {"id_lancamento": "999", "observacao": "a;b"}
    juntar_registros(origem, [RegistroManual("producao.csv", valores, "chefe")], destino)
    ultima = (destino / "producao.csv").read_text(encoding="utf-8").splitlines()[-1]
    assert ultima.startswith("999;") and ultima.endswith('"a;b"')
    assert (destino / "ausencias.csv").read_bytes() == (origem / "ausencias.csv").read_bytes()  # sem registro, igual


def test_processar_com_registros_trata_a_linha_nova_e_mantem_a_impressao_digital(base):
    novo = R.valores_do_lancamento(_lancamento(base), R.proximo_id_de_lancamento(base))
    pessoa = R.valores_do_colaborador(_colaborador())
    junta, _ = processar(PASTA, None, [RegistroManual("producao.csv", novo, "chefe"),
                                       RegistroManual("colaboradores.csv", pessoa, "chefe")])
    do_arquivo = [l for l in junta.tratamento.lancamentos if not l.gerado]
    assert len(do_arquivo) == len([l for l in base.tratamento.lancamentos if not l.gerado]) + 1
    assert max(do_arquivo, key=lambda l: l.linha).id_ficha == "NOVA-1"
    assert "Z90" in junta.cadastro.colaboradores
    assert junta.arquivos == impressao_digital(PASTA) and junta.registros_manuais == 2


# --- ImportacaoService.adicionar -----------------------------------------------------------
def test_adicionar_guarda_com_a_base_e_trata_de_novo(base):
    guardada = BaseGuardada("pasta da base", base.arquivos, base.periodo, ler_conteudo(PASTA))
    repositorio = RepositorioFalso(guardada)
    valores = R.valores_do_lancamento(_lancamento(base), R.proximo_id_de_lancamento(base))
    resultado, linha = ImportacaoService(repositorio).adicionar(RegistroManual("producao.csv", valores, "chefe"))
    assert repositorio.registros[0][0] == chave_da_base(base.arquivos)       # fica com a base
    assert resultado.registros_manuais == 1 and repositorio.substituidas[0].origem == "pasta da base"
    assert linha.id_ficha == "NOVA-1" and R.julgamento(linha).situacao in {"entrou", "sinalizada"}


def test_adicionar_sem_base_guardada_avisa(base):
    with pytest.raises(ErroDeImportacao, match="Não há uma base em uso"):
        ImportacaoService(RepositorioFalso(None)).adicionar(RegistroManual("producao.csv", {}, "chefe"))


def test_adicionar_nao_grava_se_a_base_nao_volta_igual(base):
    conteudo = ler_conteudo(PASTA) | {"ausencias.csv": "outro conteúdo"}
    repositorio = RepositorioFalso(BaseGuardada("x", base.arquivos, base.periodo, conteudo))
    with pytest.raises(ErroDeImportacao, match="remontada"):
        ImportacaoService(repositorio).adicionar(RegistroManual("producao.csv", {}, "chefe"))
    assert repositorio.registros == [] and repositorio.substituidas == []


def test_julgamento_de_uma_linha_descartada():
    class Linha:
        descartado, sinalizado = True, False
        ocorrencias = []
    assert R.julgamento(Linha()).situacao == "descartada"
    assert R.julgamento(None) is None
