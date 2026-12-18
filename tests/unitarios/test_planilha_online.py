"""
Testes da planilha online (ADR-0026), sem internet: a planilha é montada aqui com o openpyxl, do jeito
que o Google a exporta (datas e horas como datas, números como números), e a função que baixa é falsa.

O teste principal: a base fornecida, colocada numa planilha e lida de volta, dá EXATAMENTE o mesmo
resultado dos CSVs (esperado x obtido).
"""
import csv
import io
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from openpyxl import Workbook

from backend.repositories.google_planilhas import servidor_permitido
from backend.services.importacao_service import ImportacaoService, gravar_conteudo, impressao_dos_textos, processar
from backend.services.planilha_online import (
    ABAS, ErroDaPlanilha, PlanilhaOnlineService, _texto, extrair_id, mascarar, planilha_para_csv,
)

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"
ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz_0123456789-ab"


def _como_o_google_guarda(texto: str):
    try:
        return date.fromisoformat(texto)
    except ValueError:
        pass
    try:
        return datetime.strptime(texto, "%H:%M").time()
    except ValueError:
        pass
    return int(texto) if texto.isdigit() and not texto.startswith("0") else texto


def planilha_da_pasta(pasta: Path = PASTA, sem_aba: str | None = None, extra: list | None = None) -> bytes:
    """O .xlsx com as 4 abas, montado a partir dos CSVs de uma pasta."""
    livro = Workbook()
    livro.remove(livro.active)
    for aba, arquivo in ABAS.items():
        if aba == sem_aba:
            continue
        folha = livro.create_sheet(aba.upper() if aba == "producao" else aba)   # o nome da aba não diferencia maiúsculas
        with open(pasta / arquivo, encoding="utf-8-sig", newline="") as f:
            for i, linha in enumerate(csv.reader(f, delimiter=";")):
                folha.append(linha if i == 0 else [_como_o_google_guarda(v) for v in linha])
        if aba == "producao" and extra:
            folha.append(extra)
        folha.append([None] * 3)   # uma linha vazia no fim, como as que o Google exporta
    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()


def _resumo(base, fichas):
    lancs = base.tratamento.lancamentos
    return (len(lancs), sum(l.descartado for l in lancs), sum(l.sinalizado for l in lancs),
            Counter(o.regra for l in lancs for o in l.ocorrencias), Counter(r.situacao for r in fichas.values()),
            base.periodo, sorted(base.cadastro.colaboradores))


# --- Link e endereço -------------------------------------------------------------------------
@pytest.mark.parametrize("link", [
    f"https://docs.google.com/spreadsheets/d/{ID}/edit?usp=sharing",
    f"https://docs.google.com/spreadsheets/d/{ID}/edit#gid=0",
    f"https://docs.google.com/spreadsheets/u/0/d/{ID}/edit",
    f"  https://docs.google.com/spreadsheets/d/{ID}  ",
    ID,
])
def test_extrai_o_identificador_do_link(link):
    assert extrair_id(link) == ID


@pytest.mark.parametrize("link", [
    "", "http://docs.google.com/spreadsheets/d/" + ID, "https://docs.google.com.site-falso.com/spreadsheets/d/" + ID,
    "https://site-falso.com/spreadsheets/d/" + ID, "https://docs.google.com/spreadsheets/d/e/2PACX/pubhtml",
    "javascript:alert(1)", "curto", ID + "/../../outro",
])
def test_recusa_o_que_nao_e_planilha_do_google(link):
    assert extrair_id(link) is None


@pytest.mark.parametrize("endereco, permitido", [
    ("https://docs.google.com/spreadsheets/d/x/export", True),
    ("https://doc-0s-1c-sheets.googleusercontent.com/export/x", True),
    ("http://docs.google.com/x", False),                       # sem HTTPS
    ("https://google.com.site-falso.com/x", False),
    ("https://site-falso.com/?docs.google.com", False),
    ("https://127.0.0.1/x", False),
])
def test_so_segue_para_servidores_do_google(endereco, permitido):
    assert servidor_permitido(endereco) is permitido


def test_mascara_nao_mostra_o_identificador_inteiro():
    assert mascarar(ID) == "1AbC…9-ab" and ID not in mascarar(ID)


# --- Planilha -> CSV -------------------------------------------------------------------------
@pytest.mark.parametrize("valor, texto", [
    (None, ""), (date(2026, 3, 2), "2026-03-02"), (datetime(2026, 3, 2), "2026-03-02"),
    (datetime(2026, 3, 2, 8, 30), "2026-03-02 08:30"), (time(8, 0), "08:00"), (time(8, 0, 5), "08:00:05"),
    (8.0, "8"), (8.5, "8.5"), (7, "7"), ("C01", "C01"),
])
def test_cada_celula_volta_ao_formato_do_csv(valor, texto):
    assert _texto(valor) == texto


def test_base_pela_planilha_da_o_mesmo_resultado_dos_csvs():
    textos = planilha_para_csv(planilha_da_pasta())
    with TemporaryDirectory() as pasta:
        gravar_conteudo(textos, Path(pasta))
        online = processar(Path(pasta))
    assert _resumo(*online) == _resumo(*processar(PASTA))


def test_aba_faltando_avisa_quais_faltam():
    with pytest.raises(ErroDaPlanilha, match="Faltam abas na planilha: ausencias"):
        planilha_para_csv(planilha_da_pasta(sem_aba="ausencias"))


def test_arquivo_que_nao_e_planilha_avisa():
    with pytest.raises(ErroDaPlanilha, match="não é uma planilha válida"):
        planilha_para_csv(b"<html>entrar na conta</html>")


# --- Sincronização ---------------------------------------------------------------------------
class Planilha:
    def __init__(self):
        self.id_planilha, self.conectada_por = ID, "chefe"
        self.conectada_em = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
        self.verificada_em = self.atualizada_em = self.arquivos = self.erro = None


class RepositorioDaPlanilha:
    def __init__(self):
        self.planilha, self.em_uso_agora = None, None

    def carregar(self):
        return self.planilha

    def arquivos_em_uso(self):
        return self.em_uso_agora

    def conectar(self, id_planilha, login, agora):
        self.planilha = Planilha()
        return self.planilha

    def desconectar(self):
        self.planilha = None

    def registrar(self, planilha, **campos):
        for campo, valor in campos.items():
            setattr(planilha, campo, valor)


class Importacao:
    """O ImportacaoService de verdade, com um repositório que só guarda a base recebida."""

    def __init__(self, repositorio_da_planilha):
        self.recebidas, self._rp = [], repositorio_da_planilha

    def registros_da_base(self, chave):
        return []

    def substituir_base(self, base):
        self.recebidas.append(base)
        self._rp.em_uso_agora = base.arquivos     # a base importada passa a ser a base em uso
        return len(self.recebidas)


class Relogio:
    def __init__(self):
        self.agora = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.agora


@pytest.fixture
def cenario():
    repositorio, relogio = RepositorioDaPlanilha(), Relogio()
    importacao = Importacao(repositorio)
    conteudo = {"atual": planilha_da_pasta()}

    def baixar(id_planilha):
        assert id_planilha == ID
        if isinstance(conteudo["atual"], Exception):
            raise conteudo["atual"]
        return conteudo["atual"]

    servico = PlanilhaOnlineService(repositorio, baixar, ImportacaoService(importacao), agora=relogio)
    return servico, repositorio, importacao, relogio, conteudo


def test_conectar_importa_e_passa_a_ser_a_base_em_uso(cenario):
    servico, repositorio, importacao, _, _ = cenario
    resultado = servico.conectar(f"https://docs.google.com/spreadsheets/d/{ID}/edit", "chefe")
    assert resultado.situacao == "atualizada" and len(importacao.recebidas) == 1
    assert importacao.recebidas[0].origem.startswith("planilha online")
    assert servico.situacao().em_uso and repositorio.planilha.erro is None


def test_conectar_com_link_invalido_nao_grava_nada(cenario):
    servico, repositorio, importacao, _, _ = cenario
    with pytest.raises(ErroDaPlanilha, match="não é de uma planilha"):
        servico.conectar("https://site-falso.com/planilha", "chefe")
    assert repositorio.planilha is None and importacao.recebidas == []


def test_sem_mudanca_nao_importa_de_novo(cenario):
    servico, _, importacao, relogio, _ = cenario
    servico.conectar(ID, "chefe")
    relogio.agora += timedelta(minutes=1)
    assert servico.sincronizar().situacao == "sem-mudanca"
    assert len(importacao.recebidas) == 1


def test_linha_nova_na_planilha_atualiza_a_base(cenario):
    servico, _, importacao, relogio, conteudo = cenario
    servico.conectar(ID, "chefe")
    antes = len(importacao.recebidas[0].tratamento.lancamentos)
    inicio = importacao.recebidas[0].periodo.inicio
    conteudo["atual"] = planilha_da_pasta(extra=[9999, inicio, time(9, 0), "F-NOVA", "NORMAL", "DIS", "", "", "Área 1", "", ""])
    relogio.agora += timedelta(minutes=1)
    resultado = servico.sincronizar()
    assert resultado.situacao == "atualizada" and len(importacao.recebidas) == 2
    assert len(importacao.recebidas[1].tratamento.lancamentos) >= antes + 1


def test_confere_no_maximo_uma_vez_a_cada_meio_intervalo(cenario):
    servico, _, _, relogio, _ = cenario
    servico.conectar(ID, "chefe")
    relogio.agora += timedelta(seconds=1)
    assert servico.sincronizar().situacao == "cedo"
    assert servico.sincronizar(forcar=True).situacao == "atualizada"   # "Sincronizar agora" não espera


def test_erro_ao_baixar_mantem_a_base_e_guarda_o_motivo(cenario):
    servico, repositorio, importacao, relogio, conteudo = cenario
    servico.conectar(ID, "chefe")
    conteudo["atual"] = ErroDaPlanilha("sem internet")
    relogio.agora += timedelta(minutes=1)
    assert servico.sincronizar().situacao == "erro"
    assert len(importacao.recebidas) == 1 and repositorio.planilha.erro == "sem internet"


def test_planilha_sem_uma_coluna_nao_troca_a_base(cenario):
    servico, repositorio, importacao, relogio, conteudo = cenario
    servico.conectar(ID, "chefe")
    conteudo["atual"] = planilha_da_pasta(sem_aba="tipos_atividade")
    relogio.agora += timedelta(minutes=1)
    resultado = servico.sincronizar()
    assert resultado.situacao == "erro" and "Faltam abas" in resultado.mensagem
    assert len(importacao.recebidas) == 1


def test_com_outra_base_em_uso_a_conferencia_automatica_para(cenario):
    servico, repositorio, importacao, relogio, _ = cenario
    servico.conectar(ID, "chefe")
    repositorio.em_uso_agora = {"producao.csv": "outra base"}           # o Gestor escolheu outra base
    relogio.agora += timedelta(minutes=1)
    assert servico.sincronizar().situacao == "fora-de-uso"
    assert servico.sincronizar(forcar=True).situacao == "atualizada"    # "Usar esta base" volta para a planilha


def test_desconectar_para_a_sincronizacao(cenario):
    servico, _, _, _, _ = cenario
    servico.conectar(ID, "chefe")
    servico.desconectar()
    assert servico.situacao() is None and servico.sincronizar().situacao == "sem-planilha"


def test_impressao_dos_textos_e_a_dos_arquivos_gravados(tmp_path):
    textos = planilha_para_csv(planilha_da_pasta())
    gravar_conteudo(textos, tmp_path)
    from backend.services.importacao_service import impressao_digital
    assert impressao_dos_textos(textos) == impressao_digital(tmp_path)
