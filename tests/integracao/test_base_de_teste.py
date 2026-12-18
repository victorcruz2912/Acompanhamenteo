"""
Base de teste (ADR-0024): esperado x obtido.

O ESPERADO vem da simulação que gerou a base (database/seeds/gerar_base_de_teste.py), sem usar
nenhum cálculo do sistema: a simulação sabe em que dia cada ficha foi achada, quais linhas
receberam um erro de propósito e qual regra deve tratá-lo. O OBTIDO vem da importação de verdade
(leitura dos CSVs e tratamento), a mesma da tela e do comando.

A base de teste tem outros valores (outra equipe, 3 semanas, outros códigos) e inconsistências
diferentes das da base fornecida, ao menos uma por regra de tratamento.
"""
import csv
import inspect
import re
from collections import defaultdict

import pytest

from backend.config import parametros as P
from backend.services import indicadores as calc
from backend.services import tratamento
from backend.services.importacao_service import processar
from database.seeds.gerar_base_de_teste import ARQUIVOS, gerar

PASTA = P.PASTA_DAS_BASES / "base-de-teste"


@pytest.fixture(scope="module")
def gerada():
    return gerar()


@pytest.fixture(scope="module")
def importada():
    return processar(PASTA)


def _ocorrencias_por_linha(base) -> dict[int, set[tuple[str, str]]]:
    por_linha = defaultdict(set)
    for l in base.tratamento.lancamentos:
        if l.linha:
            por_linha[l.linha].update((o.regra, o.acao) for o in l.ocorrencias)
    return por_linha


def _esperado_por_linha(gerada) -> dict[int, tuple[set, str]]:
    numero = {id(l): n for n, l in enumerate(gerada.linhas, start=2)}  # linha 1 = cabeçalho
    return {numero[id(linha)]: (set(conjunto), erro.o_que)
            for erro in gerada.erros for linha, conjunto in erro.esperado}


def test_os_arquivos_sao_os_que_o_gerador_produz(gerada):
    """A base gravada não foi editada à mão: o LEIAME e este teste descrevem exatamente ela."""
    for nome in ARQUIVOS:
        with (PASTA / nome).open(encoding="utf-8-sig", newline="") as f:
            assert list(csv.DictReader(f, delimiter=";")) == gerada.tabelas[nome], nome


def test_o_periodo_inferido_e_o_da_simulacao(gerada, importada):
    periodo = importada[0].periodo
    assert (periodo.inicio, periodo.fim, periodo.informado) == (gerada.inicio, gerada.fim, False)


def test_cada_inconsistencia_plantada_recebe_o_tratamento_esperado(gerada, importada):
    obtido = _ocorrencias_por_linha(importada[0])
    diferencas = [(n, o_que, sorted(esperado), sorted(obtido.get(n, set())))
                  for n, (esperado, o_que) in sorted(_esperado_por_linha(gerada).items())
                  if obtido.get(n, set()) != esperado]
    assert diferencas == []
    assert len(gerada.erros) >= 30


def test_nenhuma_outra_linha_tem_problema(gerada, importada):
    """Fora das linhas plantadas, só a cobertura do chefe (RN-017), que é uma situação válida."""
    plantadas = _esperado_por_linha(gerada)
    inesperadas = {n: sorted(ocorrencias) for n, ocorrencias in _ocorrencias_por_linha(importada[0]).items()
                   if n not in plantadas and any(acao not in P.ACOES_SEM_PROBLEMA for _, acao in ocorrencias)}
    assert inesperadas == {}


def test_a_red_apagada_e_inserida_pelo_tratamento(gerada, importada):
    geradas = {(l.id_ficha, l.data): {(o.regra, o.acao) for o in l.ocorrencias}
               for l in importada[0].tratamento.lancamentos if l.gerado}
    assert geradas == {e.gerado: {("RN-021", "inserido")} for e in gerada.erros if e.gerado}


def test_a_situacao_de_cada_ficha_e_a_da_simulacao(gerada, importada):
    fichas = importada[1]
    obtido = {f: (r.situacao, r.encerrada_em) for f, r in fichas.items()}
    assert obtido == gerada.esperado
    assert len(obtido) == 145


def test_avisos_das_tabelas_de_apoio(gerada, importada):
    avisos = importada[0].cadastro.avisos
    assert len(avisos) == len(gerada.avisos_esperados)
    for esperado in gerada.avisos_esperados:
        assert sum(a.startswith(esperado) for a in avisos) == 1, esperado


def test_dia_util_sem_registro_vem_da_folga_com_a_data_em_outro_formato(gerada, importada):
    """A folga escrita em dd/mm/aaaa é ignorada (com aviso): a pessoa aparece sem registro no dia."""
    base = importada[0]
    obtido = {(d.id_colaborador, d.data) for d in calc.dias_sem_registro(base, base.periodo)}
    assert obtido == gerada.dias_sem_registro


def test_a_base_exercita_todas_as_regras_de_tratamento(importada):
    """Toda regra que o tratamento sabe aplicar aparece pelo menos uma vez na base de teste."""
    previstas = set(re.findall(r'"(RN-\d{3})"', inspect.getsource(tratamento)))
    aplicadas = {o.regra for l in importada[0].tratamento.lancamentos for o in l.ocorrencias}
    assert aplicadas == previstas
    assert len(previstas) == 19
