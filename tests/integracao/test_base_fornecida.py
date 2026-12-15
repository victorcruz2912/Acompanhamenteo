"""
Testes de INTEGRAÇÃO com a base fornecida pela comissão (database/dados), sem banco.

Funcionam como "resultado esperado x resultado obtido": os valores esperados vêm da
análise manual da base, documentada em docs/tratamento-dos-dados.md. Se uma mudança
nas regras alterar algum número, o teste aponta qual.
"""
from datetime import time
from pathlib import Path

import pytest

from backend.services.fichas import verificar_coerencia
from backend.services.importacao_service import processar

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"


@pytest.fixture(scope="module")
def base():
    return processar(PASTA)


def test_periodo_inferido_e_o_do_dicionario(base):
    tratada, _ = base
    assert (tratada.periodo.inicio.isoformat(), tratada.periodo.fim.isoformat()) == ("2026-03-02", "2026-03-15")


def test_quantidade_de_lancamentos(base):
    lancs = base[0].tratamento.lancamentos
    assert sum(not l.gerado for l in lancs) == 695      # linhas do arquivo
    assert sum(l.gerado for l in lancs) == 1             # RED inserida (ADR-0012)
    assert sum(l.descartado for l in lancs) == 15        # 5 cópias + 2 fora do período + 3 fim de semana + 5 redundantes


def test_ocorrencias_por_regra(base):
    from collections import Counter
    contagem = Counter(o.regra for l in base[0].tratamento.lancamentos for o in l.ocorrencias)
    assert dict(contagem) == {
        "RN-001": 5, "RN-002": 4, "RN-003": 5, "RN-004": 2, "RN-005": 3, "RN-010": 2,
        "RN-013": 1, "RN-014": 2, "RN-015": 1, "RN-017": 79, "RN-018": 5, "RN-019": 1,
        "RN-020": 6, "RN-021": 1, "RN-022": 2, "RN-023": 1,
    }


def test_situacao_das_fichas(base):
    from collections import Counter
    _, fichas = base
    assert len(fichas) == 98
    assert Counter(f.situacao for f in fichas.values()) == {"encontrada": 80, "nao_localizada": 6, "em_aberto": 12}


def test_coerencia_toda_ficha_comunicada_esta_encontrada(base):
    assert verificar_coerencia(base[1]) == []


def test_f00008_encontrada_as_16h07_com_credito_a_c02(base):
    tratada, fichas = base
    assert fichas["F00008"].hora_achado == time(16, 7) and fichas["F00008"].tempo_busca_h == 7.62
    rec = [l for l in tratada.tratamento.validos() if l.id_ficha == "F00008" and l.codigo == "REC"]
    assert [(r.buscador, r.buscador_creditado) for r in rec] == [("C12", "C02")]


def test_f00097_encontrada_com_tempo_indeterminado(base):
    ficha = base[1]["F00097"]
    assert ficha.situacao == "encontrada" and ficha.tempo_busca_h is None


def test_f00035_tem_duas_tentativas(base):
    assert base[1]["F00035"].tentativas == 2


def test_f00085_nao_localizada_e_sinalizada(base):
    tratada, fichas = base
    assert fichas["F00085"].situacao == "nao_localizada"
    per = [l for l in tratada.tratamento.validos() if l.id_ficha == "F00085" and l.codigo == "PER"][0]
    assert any(o.regra == "RN-015" for o in per.ocorrencias)