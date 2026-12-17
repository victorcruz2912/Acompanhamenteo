"""
Testes da tela Fichas (backend/services/consulta_de_fichas.py, ADR-0021), com a base pequena
de tests/fabricas.py. A situação é a do fim do período, com as regras de fichas.py.

Base dos testes (_base):
- F1: encontrada por B1 em 02/03 às 10:00;
- F2 (urgente): em busca no fim do período;
- F3: dada como não localizada (PER do chefe CH);
- F4: encontrada em 03/03, sem buscador identificado (RN-019);
- F5: encontrada por B2 em 04/03, mas o REC não tem hora (RN-020: a hora fica desconhecida);
- F6: só tem um lançamento num sábado, descartado (RN-005): não aparece.
"""
from datetime import date, time

from backend.services import consulta_de_fichas as C
from backend.services.fichas import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA
from tests.fabricas import Linhas


def _base():
    return (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
            .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme")
            .add("2026-03-02", "09:00", "F2", "RED", "L1", "B2", prioridade="URGENTE")
            .add("2026-03-02", "09:30", "F3", "RED", "L1", "B1")
            .add("2026-03-02", "11:00", "F3", "DEV", "L1", "B1")
            .add("2026-03-02", "16:00", "F3", "PER", "CH")
            .add("2026-03-03", "08:30", "F4", "RED", "L1", "")
            .add("2026-03-03", "10:00", "F4", "REC", "L1", "", resultado="conforme")
            .add("2026-03-04", "08:30", "F5", "RED", "L1", "B2")
            .add("2026-03-04", "", "F5", "REC", "L1", "B2", resultado="conforme")
            .add("2026-03-07", "09:00", "F6", "RED", "L1", "B1")
            .base())


def _por_id():
    return {f.id_ficha: f for f in C.consultar_fichas(_base())}


def test_lista_todas_as_fichas_validas_em_ordem_de_numero():
    assert [f.id_ficha for f in C.consultar_fichas(_base())] == ["F1", "F2", "F3", "F4", "F5"]


def test_ficha_encontrada_mostra_quando_e_quem_encontrou():
    f1 = _por_id()["F1"]
    assert (f1.situacao, f1.encontrada, f1.em_busca, f1.nao_localizada) == (ENCONTRADA, True, False, False)
    assert (f1.data_achado, f1.hora_achado) == (date(2026, 3, 2), time(10, 0))
    assert (f1.quem_encontrou, f1.nome_de_quem_encontrou) == ("B1", "Pessoa B1")


def test_fichas_nao_encontradas_separam_em_busca_e_nao_localizada():
    fichas = _por_id()
    f2, f3 = fichas["F2"], fichas["F3"]
    assert (f2.situacao, f2.em_busca, f2.urgente) == (EM_ABERTO, True, True)
    assert (f3.situacao, f3.nao_localizada, f3.urgente) == (NAO_LOCALIZADA, True, False)
    for f in (f2, f3):
        assert (f.encontrada, f.data_achado, f.hora_achado, f.quem_encontrou) == (False, None, None, None)


def test_encontrada_sem_buscador_identificado_nao_tem_nome():
    f4 = _por_id()["F4"]
    assert f4.encontrada and f4.data_achado == date(2026, 3, 3)
    assert (f4.quem_encontrou, f4.nome_de_quem_encontrou) == (None, None)


def test_encontrada_com_rec_sem_hora_tem_so_a_data():
    f5 = _por_id()["F5"]
    assert (f5.data_achado, f5.hora_achado, f5.quem_encontrou) == (date(2026, 3, 4), None, "B2")


def test_filtrar_por_situacao():
    fichas = C.consultar_fichas(_base())
    assert [f.id_ficha for f in C.filtrar(fichas, C.ENCONTRADAS, None)] == ["F1", "F4", "F5"]
    assert [f.id_ficha for f in C.filtrar(fichas, C.NAO_ENCONTRADAS, None)] == ["F2", "F3"]
    assert C.filtrar(fichas, None, None) == fichas


def test_busca_pelo_numero_ignora_maiusculas_e_espacos_e_combina_com_a_situacao():
    fichas = C.consultar_fichas(_base())
    assert [f.id_ficha for f in C.filtrar(fichas, None, " f2 ")] == ["F2"]
    assert [f.id_ficha for f in C.filtrar(fichas, C.ENCONTRADAS, "f2")] == []
    assert [f.id_ficha for f in C.filtrar(fichas, C.NAO_ENCONTRADAS, "F")] == ["F2", "F3"]
    assert C.filtrar(fichas, None, "X99") == []
