"""
Testes das RESTRIÇÕES do banco (UNIQUE e CHECK) definidas nos modelos.

Cada teste tenta gravar algo incoerente e confere que o PRÓPRIO BANCO recusa,
independentemente do código Python. Também protegem contra uma limitação do
Alembic: o autogenerate não detecta mudanças em restrições CHECK, então, se a
lista de ações em parametros.py mudar sem uma migration nova, o primeiro teste falha.
"""
from datetime import date, datetime, time

import pytest
from sqlalchemy.exc import IntegrityError

from backend.config.parametros import ACOES_DE_OCORRENCIA, PERFIS
from backend.models import Colaborador, Ficha, Importacao, Lancamento, Ocorrencia, TipoAtividade, Usuario


@pytest.fixture
def base_minima(sessao):
    """Uma importação, uma ficha e uma etapa: o mínimo para gravar lançamentos."""
    sessao.add_all([
        Importacao(realizada_em=datetime.now().astimezone(), origem="teste", arquivos={},
                   periodo_inicio=date(2026, 3, 2), periodo_fim=date(2026, 3, 15), periodo_informado=True),
        Ficha(id_ficha="F1", prioridade="NORMAL"),
        TipoAtividade(codigo="DIS", descricao="d", responsavel="Chefe do núcleo", momento_do_registro="", ordem_etapa=1),
    ])
    sessao.flush()
    return sessao.query(Importacao).one().id


def _lancamento(id_importacao, **campos):
    valores = dict(id_importacao=id_importacao, linha_arquivo=2, valores_originais={"id_lancamento": "1"},
                   data=date(2026, 3, 2), id_ficha="F1", codigo_atividade="DIS", area="Área 1")
    valores.update(campos)
    return Lancamento(**valores)


def test_banco_aceita_todas_as_acoes_dos_parametros_e_recusa_outras(sessao, base_minima):
    lancamento = _lancamento(base_minima)
    sessao.add(lancamento)
    sessao.flush()
    for n, acao in enumerate(ACOES_DE_OCORRENCIA):
        sessao.add(Ocorrencia(id_lancamento=lancamento.id, regra=f"RN-{n:03d}", acao=acao, descricao="ok"))
    sessao.flush()  # todas aceitas
    sessao.add(Ocorrencia(id_lancamento=lancamento.id, regra="RN-999", acao="inventada", descricao="x"))
    with pytest.raises(IntegrityError, match="acao_valida"):
        sessao.flush()


def test_mesma_regra_duas_vezes_no_mesmo_lancamento_e_recusada(sessao, base_minima):
    lancamento = _lancamento(base_minima)
    sessao.add(lancamento)
    sessao.flush()
    sessao.add_all([Ocorrencia(id_lancamento=lancamento.id, regra="RN-001", acao="corrigido", descricao="a"),
                    Ocorrencia(id_lancamento=lancamento.id, regra="RN-001", acao="corrigido", descricao="b")])
    with pytest.raises(IntegrityError, match="uq_ocorrencia_id_lancamento_regra"):
        sessao.flush()


def test_registro_gerado_com_linha_do_arquivo_e_recusado(sessao, base_minima):
    sessao.add(_lancamento(base_minima, gerado_pelo_tratamento=True))  # gerado, mas com linha e originais
    with pytest.raises(IntegrityError, match="origem_coerente"):
        sessao.flush()


def test_registro_valido_sem_data_e_recusado(sessao, base_minima):
    sessao.add(_lancamento(base_minima, data=None))
    with pytest.raises(IntegrityError, match="valido_tem_campos_essenciais"):
        sessao.flush()


def test_registro_descartado_sem_data_e_aceito(sessao, base_minima):
    sessao.add(_lancamento(base_minima, data=None, descartado=True))  # RN-024: descartado pode faltar campo
    sessao.flush()


def test_descartado_e_sinalizado_ao_mesmo_tempo_e_recusado(sessao, base_minima):
    sessao.add(_lancamento(base_minima, descartado=True, sinalizado=True))
    with pytest.raises(IntegrityError, match="descartado_nao_sinalizado"):
        sessao.flush()


def test_hora_imputada_vazia_e_recusada(sessao, base_minima):
    sessao.add(_lancamento(base_minima, hora=None, hora_imputada=True))
    with pytest.raises(IntegrityError, match="hora_imputada_tem_hora"):
        sessao.flush()


def test_mesma_linha_do_arquivo_duas_vezes_na_importacao_e_recusada(sessao, base_minima):
    sessao.add_all([_lancamento(base_minima), _lancamento(base_minima)])
    with pytest.raises(IntegrityError, match="uq_lancamento_id_importacao_linha_arquivo"):
        sessao.flush()


def test_colaborador_com_expediente_invertido_e_recusado(sessao):
    sessao.add(Colaborador(id_colaborador="X1", nome="X", funcao="Buscador", equipe="Equipe 1",
                           horario_inicio=time(17, 0), horario_fim=time(8, 0), inicio_almoco=time(12, 0),
                           jornada_diaria_h=8, folga_semanal="nenhuma", data_inicio=date(2025, 1, 1)))
    with pytest.raises(IntegrityError, match="expediente_coerente"):
        sessao.flush()


def test_colaborador_com_expediente_vazio_e_aceito(sessao):
    """ADR-0014, P3: expediente desconhecido é permitido (os três horários vazios)."""
    sessao.add(Colaborador(id_colaborador="X2", nome="X", funcao="Buscador", equipe="Equipe 1",
                           horario_inicio=None, horario_fim=None, inicio_almoco=None,
                           jornada_diaria_h=8, folga_semanal="nenhuma", data_inicio=date(2025, 1, 1)))
    sessao.flush()


def test_colaborador_com_expediente_pela_metade_e_recusado(sessao):
    sessao.add(Colaborador(id_colaborador="X3", horario_inicio=time(8, 0), horario_fim=None, inicio_almoco=None))
    with pytest.raises(IntegrityError, match="expediente_coerente"):
        sessao.flush()


# --- Usuários (ADR-0018) ---

def test_banco_aceita_os_perfis_dos_parametros_e_recusa_outros(sessao):
    for n, perfil in enumerate(PERFIS):
        sessao.add(Usuario(login=f"u{n}", perfil=perfil, senha_hash="h"))
    sessao.flush()  # todos aceitos
    sessao.add(Usuario(login="admin", perfil="administrador", senha_hash="h"))
    with pytest.raises(IntegrityError, match="perfil_valido"):
        sessao.flush()


def test_login_repetido_e_recusado(sessao):
    sessao.add_all([Usuario(login="chefe", perfil=PERFIS[0], senha_hash="h"),
                    Usuario(login="chefe", perfil=PERFIS[1], senha_hash="h")])
    with pytest.raises(IntegrityError, match="uq_usuario_login"):
        sessao.flush()


def test_falhas_negativas_sao_recusadas(sessao):
    sessao.add(Usuario(login="chefe", perfil=PERFIS[0], senha_hash="h", falhas_seguidas=-1))
    with pytest.raises(IntegrityError, match="falhas_nao_negativas"):
        sessao.flush()
