"""
Integração com o banco de teste (ADR-0026):
- os registros adicionados pela tela FICAM COM A BASE: somem quando outra base é usada e voltam quando
  a base em que foram adicionados é usada de novo (nada se perde);
- a planilha online está "em uso" só enquanto a base em uso for a última versão lida dela.
Cada teste roda numa transação desfeita no fim (fixture sessao).
"""
from pathlib import Path

from backend.repositories.importacao_repository import ImportacaoRepository
from backend.repositories.indicadores_repository import IndicadoresRepository
from backend.repositories.planilha_online_repository import PlanilhaOnlineRepository
from backend.services import registros_manuais as R
from backend.services.importacao_service import ImportacaoService, RegistroManual, ler_conteudo
from backend.services.planilha_online import PlanilhaOnlineService
from backend.validators.cadastro_schemas import ColaboradorNovo, LancamentoNovo
from tests.unitarios.test_planilha_online import ID, planilha_da_pasta

PASTA = Path(__file__).resolve().parents[2] / "database" / "dados"
OUTRA = PASTA / "base-de-teste"


def _base(sessao):
    return IndicadoresRepository(sessao).carregar_base()


def test_registros_ficam_com_a_base_e_voltam_com_ela(sessao):
    servico = ImportacaoService(ImportacaoRepository(sessao))
    servico.importar(PASTA)
    base = _base(sessao)
    assert ImportacaoRepository(sessao).base_guardada().conteudo == ler_conteudo(PASTA)

    pessoa = ColaboradorNovo(id_colaborador="N99", nome="Pessoa Nova", funcao="Buscador", equipe="Equipe 1",
                             horario_inicio="08:00", horario_fim="17:00", inicio_almoco="12:00",
                             jornada_diaria_h=8, folga_semanal="nenhuma", data_inicio="2024-01-02")
    servico.adicionar(RegistroManual("colaboradores.csv", R.valores_do_colaborador(pessoa), "chefe"))
    lider = next(c for c, p in base.cadastro.colaboradores.items() if p.funcao == "Líder de equipe")
    busca = LancamentoNovo(data=base.periodo.inicio, hora="09:00", id_ficha="F-TELA-9", prioridade="NORMAL",
                           codigo_atividade="RED", id_responsavel=lider, id_buscador="N99", area="Área 1")
    resultado, linha = servico.adicionar(
        RegistroManual("producao.csv", R.valores_do_lancamento(busca, R.proximo_id_de_lancamento(_base(sessao))), "chefe"))
    assert resultado.registros_manuais == 2 and linha.buscador_creditado == "N99"

    def tem_os_registros():
        atual = _base(sessao)
        return "N99" in atual.cadastro.colaboradores and any(l.id_ficha == "F-TELA-9" for l in atual.tratamento.lancamentos)

    assert tem_os_registros()
    servico.importar(OUTRA)            # outra base em uso: os registros não aparecem nela
    assert not tem_os_registros()
    servico.importar(PASTA)            # a base de antes, de novo: eles voltam
    assert tem_os_registros()


def test_planilha_em_uso_so_enquanto_a_base_for_a_dela(sessao):
    repositorio = PlanilhaOnlineRepository(sessao)
    importacao = ImportacaoService(ImportacaoRepository(sessao))
    servico = PlanilhaOnlineService(repositorio, lambda id_planilha: planilha_da_pasta(), importacao)
    assert servico.conectar(ID, "chefe").situacao == "atualizada"
    assert repositorio.em_uso() and repositorio.carregar().id_planilha == ID
    importacao.importar(OUTRA)         # o Gestor escolheu outra base
    assert not repositorio.em_uso()
    assert servico.sincronizar().situacao == "fora-de-uso"
    servico.desconectar()
    assert repositorio.carregar() is None
