"""
percurso.py: o caminho de cada ficha, dia a dia, e a fila do próximo dia útil (ADR-0023).

A regra das tentativas fica neste módulo, e só nele. Usam este cálculo:
- a situação das fichas (fichas.py), que alimenta os indicadores, o painel e o relatório;
- a tela Fichas (consulta_de_fichas.py), no fim da base ou num dia escolhido;
- os alertas de fichas (alertas.py), na tela Fichas e no sino;
- a importação, que sinaliza a busca registrada depois do encerramento (RN-025, tratamento.py)
  e confere o não localizado registrado antes do previsto (RN-015).
Assim a tela, o sino e os números nunca discordam.

Tentativa (regra 5 do dicionário): um dia em que a ficha foi buscada, com RED, REC ou DEV
válidos. Vários registros no mesmo dia são uma tentativa só, e a conferência divergente também
conta. Só contam os dias que têm registro de busca da ficha: fim de semana (esses registros já
foram descartados pela RN-005), folga, feriado ou dia sem busca não viram tentativa, e nenhum
dia de trabalho é inventado.

Encerramento: a ficha sai da fila
- no dia do REC conforme: encontrada (regra 7);
- na 5ª tentativa sem REC conforme: não encontrada após 5 dias de busca (fluxo, item 7), mesmo
  que o chefe ainda não tenha registrado o PER (ADR-0023, decisão 1);
- no dia do PER, se ele vier antes da 5ª tentativa: vale o registro do chefe (decisão 3).
Até lá, a ficha não encontrada no dia volta para a fila do próximo dia útil.

Depois do encerramento, nada conta como tentativa e a ficha não volta para a fila (decisão 2).
Uma exceção: o REC conforme depois de um encerramento SEM localização torna a ficha encontrada,
porque é a regra 7 que define "encontrada"; ainda assim, esse dia não conta como tentativa.

O 5 vem de TENTATIVAS_PARA_PER (parametros.py). Só entram os lançamentos válidos (os
descartados ficam de fora). Sem Flask e sem banco: recebe os lançamentos tratados (qualquer
objeto com data, hora, código, resultado, buscador creditado e posição) e devolve dados.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, time

from backend.config import parametros as P

# Situação da ficha. São os mesmos valores de antes da ADR-0023, usados pelos indicadores.
ENCONTRADA, NAO_LOCALIZADA, EM_ABERTO = "encontrada", "nao_localizada", "em_aberto"

# Como a ficha foi encerrada.
POR_ACHADO, POR_TENTATIVAS, POR_PER = "achado", "tentativas", "per"

# Como terminou um dia de busca.
ACHOU, DIVERGENTE, DEVOLVIDA, SEM_FECHAMENTO = "achou", "divergente", "devolvida", "sem_fechamento"

MOTIVOS = {   # o encerramento por extenso, para as mensagens
    POR_ACHADO: "encontrada",
    POR_TENTATIVAS: f"não encontrada após {P.TENTATIVAS_PARA_PER} dias de busca",
    POR_PER: "registrada como não localizada (PER)",
}


@dataclass(frozen=True)
class DiaDeBusca:
    """Um dia em que a ficha foi buscada."""
    data: date
    buscadores: tuple[str | None, ...]   # na ordem do dia; mais de um: houve repasse. None: não identificado (RN-019)
    resultado: str                        # ACHOU, DIVERGENTE, DEVOLVIDA ou SEM_FECHAMENTO
    numero: int | None                    # a tentativa (1 a 5); None: depois do encerramento, não conta


@dataclass(frozen=True)
class Encerramento:
    data: date
    motivo: str                           # POR_ACHADO, POR_TENTATIVAS ou POR_PER


@dataclass
class Percurso:
    id_ficha: str
    distribuida_em: date | None           # a DIS (chefe -> equipe); None: sem DIS válida
    per_em: date | None                   # o PER (não localizado); None: sem PER
    dias: list[DiaDeBusca] = field(default_factory=list)            # todos os dias de busca, em ordem
    encerramentos: list[Encerramento] = field(default_factory=list)  # 0 ou 1; 2 só na exceção da regra 7

    @property
    def tentativas(self) -> list[DiaDeBusca]:
        """Os dias que contam como tentativa: os do começo da busca até o encerramento."""
        return [d for d in self.dias if d.numero is not None]

    @property
    def buscas_apos_encerramento(self) -> list[DiaDeBusca]:
        """Os dias de busca registrados depois do encerramento (RN-025): não contam."""
        return [d for d in self.dias if d.numero is None]

    @property
    def encerramento(self) -> Encerramento | None:
        return self.encerramentos[-1] if self.encerramentos else None

    @property
    def situacao(self) -> str:
        if self.encerramento is None:
            return EM_ABERTO
        return ENCONTRADA if self.encerramento.motivo == POR_ACHADO else NAO_LOCALIZADA

    @property
    def encerrada_em(self) -> date | None:
        return self.encerramento.data if self.encerramento else None

    @property
    def na_fila(self) -> bool:
        """Pendente: volta para a fila do próximo dia útil."""
        return self.encerramento is None

    @property
    def falta_per(self) -> bool:
        """Encerrada na última tentativa sem localização, e o chefe ainda não registrou o PER."""
        return self.encerramento is not None and self.encerramento.motivo == POR_TENTATIVAS and self.per_em is None

    def dia(self, data: date) -> DiaDeBusca | None:
        """A busca da ficha nesse dia, contada ou não; None se ela não foi buscada no dia."""
        return next((d for d in self.dias if d.data == data), None)

    def encerramento_antes_de(self, data: date) -> Encerramento | None:
        """O encerramento que valia no começo do dia (o último anterior a ele)."""
        anteriores = [e for e in self.encerramentos if e.data < data]
        return anteriores[-1] if anteriores else None


def _resultado(busca) -> str:
    """Como terminou o dia: o REC conforme vale mais que tudo (regra 7); depois, a divergência e a devolução."""
    if any(l.codigo == P.REC and l.resultado == P.CONFORME for l in busca):
        return ACHOU
    if any(l.codigo == P.REC and l.resultado == P.DIVERGENTE for l in busca):
        return DIVERGENTE
    if any(l.codigo == P.DEV for l in busca):
        return DEVOLVIDA
    return SEM_FECHAMENTO


def _buscadores(busca) -> tuple[str | None, ...]:
    """Quem buscou no dia, na ordem dos registros (um repasse acrescenta a segunda pessoa)."""
    ordem: list[str | None] = []
    for l in sorted(busca, key=lambda x: (x.hora or time.max, x.posicao)):
        if l.buscador_creditado not in ordem:
            ordem.append(l.buscador_creditado)
    return tuple(ordem)


def _validos(lancamentos, ate: date | None) -> list:
    return [l for l in lancamentos if not l.descartado and l.data is not None and (ate is None or l.data <= ate)]


def percurso(id_ficha: str, lancamentos, ate: date | None = None) -> Percurso:
    """
    O percurso de UMA ficha com os lançamentos dela até o fim do dia `ate` (sem `ate`, todos).
    É assim que se vê como a ficha estava num dia escolhido (modelo de dados, decisão 5).
    """
    validos = _validos(lancamentos, ate)
    por_dia: dict[date, list] = defaultdict(list)
    for l in validos:
        por_dia[l.data].append(l)
    p = Percurso(id_ficha,
                 distribuida_em=min((l.data for l in validos if l.codigo == P.DIS), default=None),
                 per_em=min((l.data for l in validos if l.codigo == P.PER), default=None))
    contadas = 0
    for data in sorted(por_dia):
        do_dia = por_dia[data]
        busca = [l for l in do_dia if l.codigo in P.ETAPAS_DE_BUSCA]
        if busca:
            resultado = _resultado(busca)
            if p.encerramento is not None:
                # Já encerrada: o dia não conta como tentativa e a ficha não volta para a fila.
                p.dias.append(DiaDeBusca(data, _buscadores(busca), resultado, None))
                if resultado == ACHOU and p.encerramento.motivo != POR_ACHADO:
                    p.encerramentos.append(Encerramento(data, POR_ACHADO))   # exceção: a regra 7 vale
                continue
            contadas += 1
            p.dias.append(DiaDeBusca(data, _buscadores(busca), resultado, contadas))
            if resultado == ACHOU:
                p.encerramentos.append(Encerramento(data, POR_ACHADO))
            elif contadas >= P.TENTATIVAS_PARA_PER:
                p.encerramentos.append(Encerramento(data, POR_TENTATIVAS))
        if p.encerramento is None and any(l.codigo == P.PER for l in do_dia):
            p.encerramentos.append(Encerramento(data, POR_PER))
    return p


def percursos(lancamentos, ate: date | None = None) -> dict[str, Percurso]:
    """O percurso de cada ficha com pelo menos um lançamento válido até o fim do dia `ate`, em ordem de número."""
    por_ficha: dict[str, list] = defaultdict(list)
    for l in _validos(lancamentos, ate):
        por_ficha[l.id_ficha].append(l)
    return {ficha: percurso(ficha, ls) for ficha, ls in sorted(por_ficha.items())}


def fila(percursos_ate_o_dia: dict[str, Percurso]) -> list[str]:
    """A fila do próximo dia útil: as fichas pendentes no fim do dia (os percursos calculados até ele)."""
    return [ficha for ficha, p in percursos_ate_o_dia.items() if p.na_fila]
