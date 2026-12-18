"""
fabricas.py: "fábricas" de dados para os testes unitários.

Em vez de ler os CSVs reais, cada teste monta só os lançamentos de que precisa,
com um cadastro pequeno e conhecido. Assim, cada teste mostra a REGRA, sem ruído.

Cadastro fictício dos testes:
    B1, B2, B3 ... buscadores (B2 de folga em 03/03; B3 só entra em 05/03)
    L1, L2 ....... líderes (L2 de férias em 04/03)
    CH ........... chefe do núcleo
Período: 02/03/2026 (segunda) a 15/03/2026 (domingo).
"""
from datetime import date, time

from backend.services.importacao_service import BaseTratada
from backend.services.leitura_csv import Cadastro
from backend.services.tratamento import Periodo, tratar
from backend.validators.csv_schemas import AusenciaEntrada, ColaboradorEntrada, LancamentoEntrada, TipoAtividadeEntrada

PERIODO = Periodo(date(2026, 3, 2), date(2026, 3, 15))


def _colaborador(id_, funcao, equipe, almoco, inicio=date(2025, 1, 1)):
    return ColaboradorEntrada(
        id_colaborador=id_, nome=f"Pessoa {id_}", funcao=funcao, equipe=equipe,
        horario_inicio=time(8, 0), horario_fim=time(17, 0), inicio_almoco=almoco,
        jornada_diaria_h=8, folga_semanal="nenhuma", data_inicio=inicio,
    )


def cadastro() -> Cadastro:
    colaboradores = [
        _colaborador("B1", "Buscador", "Equipe 1", time(11, 0)),
        _colaborador("B2", "Buscador", "Equipe 1", time(12, 0)),
        _colaborador("B3", "Buscador", "Equipe 1", time(12, 0), inicio=date(2026, 3, 5)),
        _colaborador("L1", "Líder de equipe", "Equipe 1", time(13, 0)),
        _colaborador("L2", "Líder de equipe", "Equipe 2", time(13, 0)),
        _colaborador("CH", "Chefe do núcleo", "Núcleo", time(12, 0)),
    ]
    tipos = [
        ("DIS", "Chefe do núcleo", 1), ("RED", "Líder de equipe", 2), ("REC", "Líder de equipe", 3),
        ("DEV", "Líder de equipe", 3), ("ENC", "Líder de equipe", 4), ("COM", "Chefe do núcleo", 5),
        ("PER", "Chefe do núcleo", 6),
    ]
    ausencias = [
        AusenciaEntrada(id_colaborador="B2", data=date(2026, 3, 3), tipo="folga"),
        AusenciaEntrada(id_colaborador="L2", data=date(2026, 3, 4), tipo="ferias"),
    ]
    return Cadastro(
        colaboradores={c.id_colaborador: c for c in colaboradores},
        tipos={c: TipoAtividadeEntrada(codigo=c, descricao=c, responsavel=r, momento_do_registro="", ordem_etapa=o)
               for c, r, o in tipos},
        ausencias={(a.id_colaborador, a.data): a for a in ausencias},
    )


class Linhas:
    """Monta lançamentos numerando as linhas automaticamente (a partir da 2, como no arquivo)."""

    def __init__(self):
        self.lista: list[LancamentoEntrada] = []

    def add(self, data, hora, ficha, codigo, responsavel, buscador="", area="Área 1",
            resultado="", observacao="", id_lancamento=None, prioridade="NORMAL"):
        linha = len(self.lista) + 2
        self.lista.append(LancamentoEntrada(
            linha=linha, id_lancamento=str(id_lancamento if id_lancamento is not None else linha),
            data=data, hora=hora, id_ficha=ficha, prioridade=prioridade, codigo_atividade=codigo,
            id_responsavel=responsavel, id_buscador=buscador, area=area,
            resultado_conferencia=resultado, observacao=observacao,
        ))
        return self

    def tratar(self):
        return tratar(self.lista, cadastro(), PERIODO)

    def base(self) -> BaseTratada:
        """A base completa (cadastro + lançamentos tratados), no formato que a importação produz."""
        cad = cadastro()
        return BaseTratada("teste", {}, PERIODO, cad, tratar(self.lista, cad, PERIODO))


def ocorrencias(lancamento, regra=None):
    return [o for o in lancamento.ocorrencias if regra is None or o.regra == regra]

def base_de_acompanhamento() -> BaseTratada:
    """
    A base das telas de acompanhamento (test_acompanhamento.py e test_telas.py), com lançamentos
    de 02/03 (segunda) a 05/03 (quinta). Quem registra é o líder L1:
    - F1: B1 busca e encontra na segunda, das 08:30 às 10:00 (1,5 h), na Área 1;
    - F2 (urgente, Área 2): B2 busca na segunda e devolve (DEV); B1 encontra na terça às 10:30
      (de 02/03 08:30 a 03/03 10:30: 26 h);
    - F3 (urgente, Área 1): começa na terça e fica em busca até o fim;
    - F4 (Área 2): B2 busca na quarta, devolve, e o chefe CH registra PER (não localizada);
    - F5 (Área 1): encontrada na quinta, das 08:30 às 10:00 (1,5 h), sem buscador identificado.
    """
    return (Linhas()
            .add("2026-03-02", "08:30", "F1", "RED", "L1", "B1")
            .add("2026-03-02", "10:00", "F1", "REC", "L1", "B1", resultado="conforme")
            .add("2026-03-02", "08:30", "F2", "RED", "L1", "B2", area="Área 2", prioridade="URGENTE")
            .add("2026-03-02", "11:00", "F2", "DEV", "L1", "B2", area="Área 2", prioridade="URGENTE")
            .add("2026-03-03", "08:30", "F2", "RED", "L1", "B1", area="Área 2", prioridade="URGENTE")
            .add("2026-03-03", "10:30", "F2", "REC", "L1", "B1", area="Área 2", resultado="conforme",
                 prioridade="URGENTE")
            .add("2026-03-03", "09:00", "F3", "RED", "L1", "B1", prioridade="URGENTE")
            .add("2026-03-04", "08:30", "F4", "RED", "L1", "B2", area="Área 2")
            .add("2026-03-04", "11:00", "F4", "DEV", "L1", "B2", area="Área 2")
            .add("2026-03-04", "16:00", "F4", "PER", "CH")
            .add("2026-03-05", "08:30", "F5", "RED", "L1", "")
            .add("2026-03-05", "10:00", "F5", "REC", "L1", "", resultado="conforme")
            .base())
