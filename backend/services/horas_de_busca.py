"""
horas_de_busca.py: quanto tempo cada pessoa passou buscando processos (perguntas 5 e 6).

A base registra MOMENTOS (a hora de cada etapa), e não durações. A única atividade que
tem começo e fim registrados é a busca: ela começa quando a pessoa recebe a ficha (RED)
e termina no próximo evento da mesma ficha, no mesmo dia (ADR-0015):

    RED ........ início: a pessoa recebeu a ficha
    REC ........ fim: entregou um processo (conforme ou divergente)
    DEV ........ fim: devolveu a ficha sem encontrar o processo
    outra RED .. fim: a ficha foi repassada a outra pessoa ("repasse")

Regras do cálculo:
1. Uma pessoa costuma estar com várias fichas ao mesmo tempo. As horas em busca do dia
   são o tempo em que ela estava com PELO MENOS UMA ficha (a união dos intervalos), e não
   a soma: somar contaria o mesmo minuto várias vezes.
2. A hora de almoço (inicio_almoco + 1 hora) não conta, e os intervalos são limitados
   ao expediente da pessoa.
3. Para dividir as horas pelo resultado da busca (pergunta 6), cada minuto é dividido
   igualmente entre as fichas que a pessoa tinha naquele minuto. Assim, a soma das
   partes é exatamente igual às horas em busca: nenhum minuto é contado duas vezes.
4. Se algum evento de busca da ficha no dia está sem hora (RN-020), a sequência daquele
   dia não pode ser montada: a busca da ficha naquele dia fica "indeterminada", não entra
   nas horas e é contada à parte. O mesmo vale para uma RED sem fechamento no dia ou sem
   buscador identificado.
5. Pessoa sem expediente conhecido no cadastro (ADR-0014, P3): horas não calculáveis.

Os minutos são somados como frações exatas (Fraction) e só arredondados na exibição,
para que a soma das partes nunca difira do total por erro de arredondamento.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, time
from fractions import Fraction

from backend.config import parametros as P
from backend.services.leitura_csv import Cadastro
from backend.services.tratamento import LancamentoTratado

# Como uma busca terminou (pergunta 6)
REC_CONFORME = "rec_conforme"
REC_DIVERGENTE = "rec_divergente"
REC_SEM_RESULTADO = "rec_sem_resultado"
DEVOLUCAO = "dev"
REPASSE = "repasse"
FECHAMENTOS = (REC_CONFORME, REC_DIVERGENTE, REC_SEM_RESULTADO, DEVOLUCAO, REPASSE)


@dataclass(frozen=True)
class IntervaloDeBusca:
    """Tempo em que uma pessoa ficou com uma ficha, num dia."""

    id_colaborador: str
    data: date
    id_ficha: str
    inicio: time
    fim: time
    fechamento: str


@dataclass(frozen=True)
class BuscaIndeterminada:
    """Busca cujo tempo não pode ser calculado (regra 4)."""

    id_colaborador: str | None
    data: date
    id_ficha: str
    motivo: str


@dataclass
class HorasDoDia:
    """Resultado de uma pessoa num dia, em MINUTOS exatos."""

    em_busca: Fraction
    por_fechamento: dict[str, Fraction]


def _fechamento(evento: LancamentoTratado) -> str:
    if evento.codigo == P.RED:
        return REPASSE
    if evento.codigo == P.DEV:
        return DEVOLUCAO
    if evento.resultado == P.CONFORME:
        return REC_CONFORME
    if evento.resultado == P.DIVERGENTE:
        return REC_DIVERGENTE
    return REC_SEM_RESULTADO


def montar_intervalos(lancamentos: list[LancamentoTratado]) -> tuple[list[IntervaloDeBusca], list[BuscaIndeterminada]]:
    """Percorre cada ficha, dia a dia, e monta os intervalos de busca de cada pessoa."""
    grupos: dict[tuple[str, date], list[LancamentoTratado]] = defaultdict(list)
    for l in lancamentos:
        if not l.descartado and l.codigo in P.ETAPAS_DE_BUSCA:
            grupos[(l.id_ficha, l.data)].append(l)

    intervalos: list[IntervaloDeBusca] = []
    indeterminadas: list[BuscaIndeterminada] = []
    for (ficha, dia), grupo in sorted(grupos.items()):
        if any(x.hora is None for x in grupo):  # regra 4
            pessoas = sorted({x.buscador_creditado for x in grupo if x.codigo == P.RED and x.buscador_creditado})
            for pessoa in pessoas or [None]:
                indeterminadas.append(BuscaIndeterminada(pessoa, dia, ficha, "evento de busca sem hora no dia"))
            continue

        aberta: LancamentoTratado | None = None  # a RED que iniciou a busca em andamento
        for evento in sorted(grupo, key=lambda x: (x.hora, x.posicao)):
            if aberta is not None:
                if aberta.buscador_creditado:
                    intervalos.append(IntervaloDeBusca(aberta.buscador_creditado, dia, ficha,
                                                       aberta.hora, evento.hora, _fechamento(evento)))
                else:
                    indeterminadas.append(BuscaIndeterminada(None, dia, ficha, "RED sem buscador identificado"))
            aberta = evento if evento.codigo == P.RED else None
        if aberta is not None:
            indeterminadas.append(BuscaIndeterminada(aberta.buscador_creditado, dia, ficha,
                                                     "RED sem REC, DEV ou repasse no mesmo dia"))
    return intervalos, indeterminadas


def _minutos(hora: time) -> int:
    return hora.hour * 60 + hora.minute


def horas_por_dia(intervalos: list[IntervaloDeBusca], cadastro: Cadastro) -> dict[tuple[str, date], HorasDoDia]:
    """
    Junta os intervalos de cada pessoa em cada dia (regras 1 a 3).
    Pessoas sem expediente conhecido ficam de fora do resultado (regra 5).
    """
    por_dia: dict[tuple[str, date], list[IntervaloDeBusca]] = defaultdict(list)
    for intervalo in intervalos:
        por_dia[(intervalo.id_colaborador, intervalo.data)].append(intervalo)

    resultado = {}
    for (pessoa, dia), lista in sorted(por_dia.items()):
        colaborador = cadastro.colaboradores.get(pessoa)
        if colaborador is None or colaborador.horario_inicio is None:
            continue
        entrada, saida = _minutos(colaborador.horario_inicio), _minutos(colaborador.horario_fim)
        almoco = (_minutos(colaborador.inicio_almoco), _minutos(colaborador.inicio_almoco) + P.MINUTOS_DE_ALMOCO)

        trechos = []  # (início, fim, fechamento), já limitados ao expediente
        for i in lista:
            inicio, fim = max(_minutos(i.inicio), entrada), min(_minutos(i.fim), saida)
            if inicio < fim:
                trechos.append((inicio, fim, i.fechamento))

        # Pontos onde algo muda: começo ou fim de uma busca, e começo ou fim do almoço.
        pontos = sorted({p for inicio, fim, _ in trechos for p in (inicio, fim)} | set(almoco))
        em_busca = Fraction(0)
        partes = {f: Fraction(0) for f in FECHAMENTOS}
        for a, b in zip(pontos, pontos[1:]):
            if almoco[0] <= a and b <= almoco[1]:
                continue  # regra 2: o almoço não conta
            ativas = [fechamento for inicio, fim, fechamento in trechos if inicio <= a and b <= fim]
            if not ativas:
                continue  # a pessoa não estava com nenhuma ficha neste trecho
            em_busca += b - a                                  # regra 1: o trecho conta uma vez
            for fechamento in ativas:
                partes[fechamento] += Fraction(b - a, len(ativas))  # regra 3: dividido igualmente
        resultado[(pessoa, dia)] = HorasDoDia(em_busca, partes)
    return resultado