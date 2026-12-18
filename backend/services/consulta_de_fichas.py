"""
consulta_de_fichas.py: os dados da tela Fichas (ADR-0021 e ADR-0023). Sem Flask e sem banco.

As duas visões usam o mesmo cálculo, o percurso de cada ficha (percurso.py):
- no FIM DA BASE (sem dia escolhido): cada ficha com a situação, as tentativas (com a data,
  quem buscou e o resultado de cada uma), a data de distribuição e quando e por quem foi
  encontrada;
- num DIA ESCOLHIDO: as fichas distribuídas ou buscadas naquele dia, com a tentativa do dia,
  quem buscou e a situação no fim do dia. Entram também as que estavam na fila e não foram
  buscadas, desde que o núcleo tenha trabalhado no dia (algum lançamento válido). Um dia útil
  sem nenhum lançamento pode ter sido feriado, e a base não informa feriados (premissa).

Três datas ficam sempre separadas: a da distribuição (DIS), a de cada tentativa (o dia da
busca) e a do achado (o REC conforme, com a hora e o buscador creditado, RN-019).

Abas (filtros da tela): encontradas, pendentes (na fila do próximo dia útil), não encontradas
(encerradas sem localização) e as que chegaram ao limite de tentativas (TENTATIVAS_PARA_PER).
"""
from dataclasses import dataclass
from datetime import date, time

from backend.config import parametros as P
from backend.services.fichas import resumir_fichas
from backend.services.importacao_service import BaseTratada
from backend.services.percurso import (EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA, POR_PER, POR_TENTATIVAS, DiaDeBusca,
                                       Percurso, percursos)

ENCONTRADAS, PENDENTES, NAO_ENCONTRADAS, NO_LIMITE = "encontradas", "pendentes", "nao_encontradas", "no_limite"
FILTROS = (ENCONTRADAS, PENDENTES, NAO_ENCONTRADAS, NO_LIMITE)   # na ordem das abas


@dataclass(frozen=True)
class FichaNaTela:
    """Uma ficha como estava no fim da data de referência (o fim da base ou o dia escolhido)."""
    id_ficha: str
    urgente: bool
    percurso: Percurso                  # tentativas, distribuição e encerramento, até a referência
    data_achado: date | None
    hora_achado: time | None            # None: o REC conforme não tem hora (RN-020)
    quem_encontrou: str | None          # id do buscador; None: não encontrada ou buscador não identificado
    nome_de_quem_encontrou: str | None

    @property
    def situacao(self) -> str:          # ENCONTRADA, NAO_LOCALIZADA ou EM_ABERTO (percurso.py)
        return self.percurso.situacao

    @property
    def encontrada(self) -> bool:
        return self.situacao == ENCONTRADA

    @property
    def em_busca(self) -> bool:
        """Pendente: continua na fila do próximo dia útil."""
        return self.situacao == EM_ABERTO

    @property
    def nao_localizada(self) -> bool:
        """Encerrada sem localização: na última tentativa ou pelo PER."""
        return self.situacao == NAO_LOCALIZADA

    @property
    def tentativas(self) -> int:
        return len(self.percurso.tentativas)


@dataclass(frozen=True)
class FichaNoDia:
    """Uma ficha na visão de um dia: o que aconteceu com ela no dia e como ficou no fim dele."""
    ficha: FichaNaTela                  # a situação no fim do dia
    distribuida_no_dia: bool            # a DIS foi nesse dia
    busca: DiaDeBusca | None            # a busca do dia (numero None: depois do encerramento, não conta)
    per_no_dia: bool
    encerrada_no_dia: bool
    sem_busca: bool                     # estava na fila e não foi buscada (só num dia em que o núcleo trabalhou)


@dataclass(frozen=True)
class ResumoDoDia:
    distribuidas: int                   # com a DIS no dia
    buscadas: int                       # com uma tentativa no dia
    encontradas: int                    # encontradas no dia
    encerradas_sem_localizacao: int     # na última tentativa ou pelo PER, no dia
    na_fila: int                        # pendentes no fim do dia: a fila do próximo dia útil
    buscas_apos_encerramento: int       # buscas no dia de fichas já encerradas (RN-025)


def dias_com_lancamento(base: BaseTratada) -> list[date]:
    """Os dias do período em que o núcleo registrou algo (lançamentos válidos), em ordem."""
    return sorted({l.data for l in base.tratamento.validos() if l.data and base.periodo.contem(l.data)})


def consultar_fichas(base: BaseTratada, ate: date | None = None) -> list[FichaNaTela]:
    """
    As fichas como estavam no fim do dia `ate` (sem `ate`, no fim do período importado), em ordem
    de número. Entram as que têm pelo menos um lançamento válido até essa data.
    """
    fim = ate or base.periodo.fim
    lancamentos = [l for l in base.tratamento.lancamentos if l.data is not None and l.data <= fim]
    caminhos = percursos(lancamentos)
    resumos = resumir_fichas(lancamentos, {f: base.tratamento.prioridades[f] for f in caminhos}, base.periodo)
    pessoas = base.cadastro.colaboradores
    fichas = []
    for ficha, caminho in caminhos.items():
        r = resumos[ficha]
        quem = r.quem_encontrou
        fichas.append(FichaNaTela(
            id_ficha=ficha, urgente=r.prioridade == P.PRIORIDADE_URGENTE, percurso=caminho,
            data_achado=r.data_achado, hora_achado=r.hora_achado if r.data_achado else None,
            quem_encontrou=quem, nome_de_quem_encontrou=pessoas[quem].nome if quem in pessoas else None,
        ))
    return fichas


def fichas_do_dia(fichas_ate_o_dia: list[FichaNaTela], dia: date, com_expediente: bool) -> list[FichaNoDia]:
    """
    As fichas do dia escolhido: distribuídas (DIS), buscadas ou registradas como não localizadas
    (PER) no dia; e as que estavam na fila sem busca, se o núcleo trabalhou no dia.
    `fichas_ate_o_dia` são as de consultar_fichas(base, dia).
    """
    do_dia = []
    for f in fichas_ate_o_dia:
        p = f.percurso
        busca, distribuida, per = p.dia(dia), p.distribuida_em == dia, p.per_em == dia
        sem_busca = com_expediente and p.na_fila and busca is None and not distribuida
        if busca or distribuida or per or sem_busca:
            do_dia.append(FichaNoDia(f, distribuida, busca, per, p.encerrada_em == dia, sem_busca))
    return do_dia


def resumo_do_dia(fichas_ate_o_dia: list[FichaNaTela], dia: date) -> ResumoDoDia:
    caminhos = [f.percurso for f in fichas_ate_o_dia]
    buscas = [p.dia(dia) for p in caminhos]
    return ResumoDoDia(
        distribuidas=sum(p.distribuida_em == dia for p in caminhos),
        buscadas=sum(b is not None and b.numero is not None for b in buscas),
        encontradas=sum(f.encontrada and f.data_achado == dia for f in fichas_ate_o_dia),
        encerradas_sem_localizacao=sum(p.encerrada_em == dia and p.encerramento.motivo in (POR_TENTATIVAS, POR_PER)
                                       for p in caminhos),
        na_fila=sum(p.na_fila for p in caminhos),
        buscas_apos_encerramento=sum(b is not None and b.numero is None for b in buscas),
    )


def na_aba(ficha: FichaNaTela, filtro: str | None) -> bool:
    """Se a ficha aparece na aba (filtro None: Todas)."""
    if filtro == ENCONTRADAS:
        return ficha.encontrada
    if filtro == PENDENTES:
        return ficha.em_busca
    if filtro == NAO_ENCONTRADAS:
        return ficha.nao_localizada
    if filtro == NO_LIMITE:
        return ficha.tentativas >= P.TENTATIVAS_PARA_PER
    return True


def tem_o_numero(id_ficha: str, busca: str | None) -> bool:
    """A busca pelo número: parte do número, sem diferença de maiúsculas (em branco, todas)."""
    return not busca or busca.strip().upper() in id_ficha.upper()


def _ficha(item: FichaNaTela | FichaNoDia) -> FichaNaTela:
    return item.ficha if isinstance(item, FichaNoDia) else item


def filtrar(itens: list, situacao: str | None, busca: str | None) -> list:
    """
    Filtra fichas (FichaNaTela) ou fichas do dia (FichaNoDia). situacao: uma das FILTROS ou None
    (todas); busca: parte do número (tem_o_numero).
    """
    return [i for i in itens if tem_o_numero(_ficha(i).id_ficha, busca) and na_aba(_ficha(i), situacao)]
