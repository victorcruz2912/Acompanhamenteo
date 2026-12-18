"""
Testes das ROTAS de "Adicionar ficha", "Adicionar colaborador" e da planilha online (ADR-0026):
quem pode, as mensagens, o registro guardado com a base e a conferência automática.

A base vem dos CSVs fornecidos (RepositorioFixo); a importação usa o repositório falso dos outros
testes de rota, e a planilha é montada aqui, sem internet. As requisições confirmam no banco de
teste, então a tabela planilha_online é limpa antes e depois de cada teste.
"""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete

from backend.config import parametros as P
from backend.controllers.apoio import CHAVE_REPOSITORIO_DA_PLANILHA, CHAVE_REPOSITORIO_DE_INDICADORES
from backend.controllers.importacao_controller import CHAVE_BAIXAR_PLANILHA, CHAVE_REPOSITORIO_DE_IMPORTACAO
from backend.models import PlanilhaOnline
from backend.server.acesso import CHAVE_ULTIMO_ACESSO
from backend.services.importacao_service import BaseGuardada, chave_da_base, ler_conteudo
from tests.rotas.conftest import PASTA_DA_BASE, RepositorioFixo
from tests.rotas.test_acompanhamento_rotas import ImportacaoFalsa
from tests.unitarios.test_planilha_online import ID, planilha_da_pasta


@pytest.fixture
def app(app, base_fornecida, banco):
    app.extensions[CHAVE_REPOSITORIO_DE_INDICADORES] = lambda sessao: RepositorioFixo(base_fornecida)
    app.extensions[CHAVE_REPOSITORIO_DE_IMPORTACAO] = ImportacaoFalsa
    app.extensions[CHAVE_BAIXAR_PLANILHA] = lambda id_planilha: planilha_da_pasta()
    ImportacaoFalsa.recebidas, ImportacaoFalsa.registros = [], []
    ImportacaoFalsa.guardada = BaseGuardada("Base fornecida", base_fornecida.arquivos, base_fornecida.periodo,
                                            ler_conteudo(PASTA_DA_BASE))
    banco(lambda sessao: sessao.execute(delete(PlanilhaOnline)))
    yield app
    banco(lambda sessao: sessao.execute(delete(PlanilhaOnline)))


def _html(resposta):
    return resposta.get_data(as_text=True)


def _registro_de_busca(base, **mudancas):
    pessoas = base.cadastro.colaboradores.values()
    dados = {
        "data": base.periodo.inicio.isoformat(), "hora": "09:00", "id_ficha": "F-TELA-1", "prioridade": "NORMAL",
        "codigo_atividade": P.RED, "area": "Área 1",
        "id_responsavel": next(c.id_colaborador for c in pessoas if c.funcao == P.FUNCAO_LIDER),
        "id_buscador": next(c.id_colaborador for c in pessoas if c.funcao == P.FUNCAO_BUSCADOR),
    }
    return dados | mudancas


# --- Quem pode ---------------------------------------------------------------------------
@pytest.mark.parametrize("metodo, url", [
    ("get", "/fichas/adicionar"), ("post", "/fichas/adicionar"), ("get", "/operadores/adicionar"),
    ("post", "/bases/planilha/conectar"), ("post", "/bases/planilha/sincronizar"), ("post", "/bases/planilha/desconectar"),
])
def test_consulta_nao_adiciona_nem_mexe_na_planilha(consulta, metodo, url):
    assert getattr(consulta, metodo)(url).status_code == 403


def test_so_o_gestor_ve_os_botoes_de_adicionar(gestor, cliente, entrar):
    assert 'href="/fichas/adicionar"' in _html(gestor.get("/fichas"))
    assert 'href="/operadores/adicionar"' in _html(gestor.get("/operadores"))


def test_consulta_nao_ve_os_botoes(consulta):
    assert "/fichas/adicionar" not in _html(consulta.get("/fichas"))
    assert "/operadores/adicionar" not in _html(consulta.get("/operadores"))


# --- Adicionar ficha -----------------------------------------------------------------------
def test_formulario_de_ficha_usa_as_listas_e_o_periodo_da_base(gestor, base_fornecida):
    html = _html(gestor.get("/fichas/adicionar"))
    for codigo in base_fornecida.cadastro.tipos:
        assert f'value="{codigo}"' in html
    assert f'min="{base_fornecida.periodo.inicio.isoformat()}"' in html


def test_registro_invalido_volta_com_a_mensagem_e_os_valores(gestor, base_fornecida):
    resposta = gestor.post("/fichas/adicionar", data=_registro_de_busca(base_fornecida, id_buscador=""))
    assert resposta.status_code == 400
    assert "informe o buscador" in _html(resposta) and 'value="F-TELA-1"' in _html(resposta)
    assert ImportacaoFalsa.registros == []


def test_registro_valido_fica_com_a_base_e_a_base_e_tratada_de_novo(gestor, base_fornecida):
    resposta = gestor.post("/fichas/adicionar", data=_registro_de_busca(base_fornecida))
    assert resposta.status_code == 200
    assert "Registro da ficha F-TELA-1" in _html(resposta)
    chave, registro = ImportacaoFalsa.registros[0]
    assert chave == chave_da_base(base_fornecida.arquivos) and registro.adicionado_por == "chefe-teste"
    assert ImportacaoFalsa.recebidas[0].registros_manuais == 1


def test_data_fora_do_periodo_e_recusada(gestor, base_fornecida):
    depois = (base_fornecida.periodo.fim + timedelta(days=30)).isoformat()
    resposta = gestor.post("/fichas/adicionar", data=_registro_de_busca(base_fornecida, data=depois))
    assert resposta.status_code == 400 and "dentro do período" in _html(resposta)


# --- Adicionar colaborador -----------------------------------------------------------------
def _pessoa(**mudancas):
    return {"id_colaborador": "N01", "nome": "Pessoa Nova", "funcao": "Buscador", "equipe": "Equipe 1",
            "horario_inicio": "08:00", "horario_fim": "17:00", "inicio_almoco": "12:00", "jornada_diaria_h": "8",
            "folga_semanal": "nenhuma", "data_inicio": "2025-01-06"} | mudancas


def test_colaborador_novo_e_guardado(gestor):
    resposta = gestor.post("/operadores/adicionar", data=_pessoa())
    assert resposta.status_code == 200 and "Colaborador N01 (Pessoa Nova)" in _html(resposta)
    assert ImportacaoFalsa.registros[0][1].arquivo == "colaboradores.csv"


def test_colaborador_com_codigo_repetido_e_recusado(gestor, base_fornecida):
    existente = next(iter(base_fornecida.cadastro.colaboradores))
    resposta = gestor.post("/operadores/adicionar", data=_pessoa(id_colaborador=existente))
    assert resposta.status_code == 400 and "Já existe" in _html(resposta)


# --- Com a planilha online em uso ----------------------------------------------------------
class PlanilhaEmUso:
    def __init__(self, sessao):
        pass

    def em_uso(self):
        return True

    def carregar(self):
        return None


def test_com_a_planilha_em_uso_os_botoes_ficam_desligados(app, gestor, base_fornecida):
    app.extensions[CHAVE_REPOSITORIO_DA_PLANILHA] = PlanilhaEmUso
    html = _html(gestor.get("/fichas"))
    assert "disabled" in html and 'href="/fichas/adicionar"' not in html
    assert 'data-verificar-planilha="/bases/planilha/verificar"' in html        # a tela confere sozinha
    resposta = gestor.post("/fichas/adicionar", data=_registro_de_busca(base_fornecida))
    assert resposta.status_code == 409 and "digite os dados na própria planilha" in _html(resposta)
    assert ImportacaoFalsa.registros == []


# --- Planilha online na tela Bases ---------------------------------------------------------
def test_bases_mostra_como_adicionar_uma_base_online(gestor):
    html = _html(gestor.get("/bases"))
    assert "Adicionar uma base online" in html and "nenhuma planilha online" in html
    assert "data-verificar-planilha" not in html                                 # sem planilha em uso, não confere


def test_link_que_nao_e_do_google_e_recusado(gestor):
    resposta = gestor.post("/bases/planilha/conectar", data={"link": "https://site-falso.com/planilha"})
    assert resposta.status_code == 400 and "não é de uma planilha do Google Planilhas" in _html(resposta)
    assert ImportacaoFalsa.recebidas == []


def test_conectar_importa_a_planilha_e_ela_entra_na_contagem(gestor):
    resposta = gestor.post("/bases/planilha/conectar",
                           data={"link": f"https://docs.google.com/spreadsheets/d/{ID}/edit?usp=sharing"})
    html = _html(resposta)
    assert resposta.status_code == 200 and len(ImportacaoFalsa.recebidas) == 1
    assert "Planilha online" in html and "1 planilha online" in html and ID not in html   # o link não aparece
    assert "Sincronizar agora" in html or "Usar esta base" in html


def test_desconectar_volta_a_oferecer_a_base_online(gestor):
    gestor.post("/bases/planilha/conectar", data={"link": ID})
    html = _html(gestor.post("/bases/planilha/desconectar"))
    assert "Adicionar uma base online" in html


def test_verificar_responde_em_json_e_nao_conta_como_atividade(consulta):
    antes = (datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()
    with consulta.session_transaction() as sessao:
        sessao[CHAVE_ULTIMO_ACESSO] = antes
    resposta = consulta.post("/bases/planilha/verificar")
    assert resposta.status_code == 200 and resposta.get_json()["situacao"] == "sem-planilha"
    with consulta.session_transaction() as sessao:
        assert sessao[CHAVE_ULTIMO_ACESSO] == antes
