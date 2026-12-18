"""
alertas.py: os alertas de fichas de um dia (ADR-0023). Sem Flask e sem banco.

Usam o mesmo percurso da tela Fichas (percurso.py), calculado até o fim do dia: o alerta e a
linha da ficha na tela nunca discordam. Cada ficha gera no máximo UM alerta no dia, o mais
grave, com uma mensagem que diz o que aconteceu, em que tentativa e o que vem depois.

Níveis, do mais grave para o menos grave:
- URGENTE: ficha urgente que não foi encontrada no dia, vai para a última tentativa, foi
  encerrada sem localização, ficou na fila sem busca ou foi distribuída e não buscada. A que vai
  para a última tentativa vem primeiro: é a de atenção máxima;
- ATENÇÃO: ficha normal que vai para a última tentativa ou foi encerrada sem localização; e os
  registros fora da regra: PER antes da última tentativa, falta do PER depois dela, ficha na fila
  sem busca num dia de trabalho e busca depois do encerramento (RN-025);
- INFORMATIVO: ficha normal não encontrada nas primeiras tentativas (volta para a fila), ficha
  normal distribuída e ainda não buscada, e ficha encontrada no dia (mesmo urgente: a busca
  acabou bem).
Dentro do nível: o tipo mais grave primeiro (ORDEM_DOS_TIPOS), depois quem tem mais tentativas,
depois o número da ficha.

Feriados: a base não os informa. Por isso as mensagens dizem "no próximo dia útil", sem prever
a data, e um dia sem nenhum lançamento no núcleo não gera o alerta de ficha sem busca.
O número de tentativas vem de TENTATIVAS_PARA_PER (parametros.py).
"""
from dataclasses import dataclass
from datetime import date

from backend.config import parametros as P
from backend.services import formatacao as F
from backend.services.consulta_de_fichas import FichaNaTela
from backend.services.percurso import ACHOU, DEVOLVIDA, DIVERGENTE, MOTIVOS, POR_ACHADO, POR_PER, POR_TENTATIVAS

URGENTE, ATENCAO, INFORMATIVO = "urgente", "atencao", "informativo"
NIVEIS = (URGENTE, ATENCAO, INFORMATIVO)

ULTIMA_TENTATIVA = "ultima_tentativa"         # não encontrada na penúltima: a próxima é a última
ENCERRADA = "encerrada"                       # não encontrada na última tentativa
PER_ANTES = "per_antes_da_ultima"             # encerrada pelo PER antes da última tentativa
FALTA_PER = "falta_per"                       # encerrada antes do dia, e o PER ainda não foi registrado
SEM_BUSCA = "sem_busca"                       # estava na fila e não foi buscada
BUSCA_APOS = "busca_apos_encerramento"        # RN-025
NAO_ENCONTRADA = "nao_encontrada"             # não encontrada no dia, volta para a fila
DISTRIBUIDA = "distribuida"                   # distribuída no dia, sem busca
ENCONTRADA_NO_DIA = "encontrada"
ORDEM_DOS_TIPOS = (ULTIMA_TENTATIVA, ENCERRADA, PER_ANTES, FALTA_PER, SEM_BUSCA, BUSCA_APOS, NAO_ENCONTRADA,
                   DISTRIBUIDA, ENCONTRADA_NO_DIA)

N = P.TENTATIVAS_PARA_PER
LIDER = P.FUNCAO_LIDER.lower()
PROXIMO_DIA = "Disponível para nova distribuição no próximo dia útil."
RESULTADOS = {DIVERGENTE: "conferência divergente", DEVOLVIDA: "devolvida sem localizar",
              ACHOU: "encontrada (conferência conforme)"}
SEM_FECHAMENTO_NO_DIA = "sem devolução registrada"


@dataclass(frozen=True)
class AlertaDeFicha:
    id_ficha: str
    urgente: bool
    nivel: str                                # URGENTE, ATENCAO ou INFORMATIVO
    tipo: str                                 # um de ORDEM_DOS_TIPOS
    titulo: str
    campos: tuple[tuple[str, str], ...] = ()  # o formato das urgentes: Ficha, Situação, Tentativa, Próxima ação
    detalhes: tuple[str, ...] = ()            # frases de apoio, nos demais níveis
    tentativas: int = 0


def resultado_por_extenso(resultado: str) -> str:
    return RESULTADOS.get(resultado, SEM_FECHAMENTO_NO_DIA)


def _data(dia: date) -> str:
    return f"{dia:%d/%m/%Y}"


def _nome(f: FichaNaTela) -> str:
    """Nas frases dos níveis Atenção e Informativo, a prioridade vem escrita, e não só na cor."""
    return f"Ficha urgente {f.id_ficha}" if f.urgente else f"Ficha {f.id_ficha}"


def _alerta(f: FichaNaTela, nivel: str, tipo: str, titulo: str, campos=(), detalhes=()) -> AlertaDeFicha:
    return AlertaDeFicha(f.id_ficha, f.urgente, nivel, tipo, titulo, tuple(campos), tuple(detalhes), f.tentativas)


# --- Um alerta por situação ------------------------------------------------------------

def _encontrada(f: FichaNaTela, numero: int) -> AlertaDeFicha:
    quem = f.nome_de_quem_encontrou or f.quem_encontrou or "buscador não identificado"
    return _alerta(f, INFORMATIVO, ENCONTRADA_NO_DIA, f"{_nome(f)} foi encontrada e teve sua busca encerrada.",
                   detalhes=[f"Encontrada em {F.quando(f.data_achado, f.hora_achado)}, na {numero}ª tentativa, "
                             f"por {quem}."])


def _nao_encontrada(f: FichaNaTela, dia: date, resultado: str) -> AlertaDeFicha:
    n = f.tentativas
    if f.urgente:
        situacao = "Busca não concluída." if resultado == DEVOLVIDA else \
            f"Busca não concluída ({resultado_por_extenso(resultado)})."
        return _alerta(f, URGENTE, NAO_ENCONTRADA, f"FICHA URGENTE NÃO ENCONTRADA NO DIA {_data(dia)}",
                       campos=[("Ficha", f.id_ficha), ("Situação", situacao), ("Tentativa", f"{n} de {N}."),
                               ("Próxima ação", PROXIMO_DIA)])
    return _alerta(f, INFORMATIVO, NAO_ENCONTRADA,
                   f"Ficha {f.id_ficha} não encontrada na tentativa realizada em {_data(dia)}. {PROXIMO_DIA}",
                   detalhes=[f"Tentativa {n} de {N} ({resultado_por_extenso(resultado)}). "
                             f"A próxima será a {n + 1}ª."])


def _ultima_tentativa(f: FichaNaTela, dia: date) -> AlertaDeFicha:
    n = f.tentativas
    if f.urgente:
        return _alerta(f, URGENTE, ULTIMA_TENTATIVA, f"FICHA URGENTE NA {F.ordinal(N).upper()} TENTATIVA",
                       campos=[("Ficha", f.id_ficha),
                               ("Situação", f"Ainda não encontrada: {n} tentativas sem localização, a última em "
                                            f"{_data(dia)}."),
                               ("Tentativa", f"{N} de {N}, no próximo dia útil: a última, feita por um {LIDER}."),
                               ("Atenção", f"Se não houver localização conforme nesta tentativa, a ficha será "
                                           f"encerrada como não encontrada após {F.por_extenso(N)} dias de busca.")])
    return _alerta(f, ATENCAO, ULTIMA_TENTATIVA,
                   f"Ficha {f.id_ficha} está na {F.ordinal(N)} tentativa e ainda não foi encontrada.",
                   detalhes=[f"Não encontrada em {_data(dia)}, na tentativa {n} de {N}.",
                             f"A {N}ª tentativa, no próximo dia útil, é a última e é feita por um {LIDER}. Sem "
                             f"localização conforme, a ficha será encerrada como não encontrada após {N} dias de busca."])


def _encerrada(f: FichaNaTela, dia: date) -> AlertaDeFicha:
    per = f.percurso.per_em
    if f.urgente:
        acao = "Registrar o não localizado (PER)." if per is None else \
            f"Nenhuma: o não localizado (PER) foi registrado em {_data(per)}."
        return _alerta(f, URGENTE, ENCERRADA,
                       f"FICHA URGENTE NÃO ENCONTRADA APÓS {F.por_extenso(N).upper()} DIAS DE BUSCA",
                       campos=[("Ficha", f.id_ficha),
                               ("Situação", "Busca encerrada sem localização. A ficha não volta para a fila."),
                               ("Tentativa", f"{N} de {N}, em {_data(dia)}."), ("Próxima ação", acao)])
    return _alerta(f, ATENCAO, ENCERRADA,
                   f"Ficha {f.id_ficha} não foi encontrada após {N} dias de busca e teve sua busca encerrada.",
                   detalhes=[f"{N}ª tentativa em {_data(dia)}, sem localização conforme. A ficha não volta para a fila.",
                             "Falta registrar o não localizado (PER)." if per is None else
                             f"Não localizado (PER) registrado em {_data(per)}."])


def _per_antes(f: FichaNaTela, dia: date) -> AlertaDeFicha:
    n = f.tentativas
    if f.urgente:
        return _alerta(f, URGENTE, PER_ANTES, f"FICHA URGENTE ENCERRADA COM {n} DE {N} TENTATIVAS",
                       campos=[("Ficha", f.id_ficha),
                               ("Situação", f"Registrada como não localizada (PER) em {_data(dia)}, antes da "
                                            f"{N}ª tentativa. A ficha não volta para a fila."),
                               ("Tentativa", f"{n} de {N}."),
                               ("Próxima ação", f"Conferir o registro: pelo fluxo, o não localizado vem depois de "
                                                f"{N} dias de busca. Vale o registro do chefe.")])
    return _alerta(f, ATENCAO, PER_ANTES,
                   f"Ficha {f.id_ficha} foi encerrada como não localizada com {n} de {N} tentativas.",
                   detalhes=[f"O não localizado (PER) foi registrado em {_data(dia)}, antes da {N}ª tentativa. "
                             "Vale o registro do chefe: a ficha não volta para a fila."])


def _falta_per(f: FichaNaTela) -> AlertaDeFicha:
    encerrada = _data(f.percurso.encerrada_em)
    if f.urgente:
        return _alerta(f, URGENTE, FALTA_PER, "FICHA URGENTE ENCERRADA SEM O REGISTRO DE NÃO LOCALIZADO",
                       campos=[("Ficha", f.id_ficha),
                               ("Situação", f"Não encontrada após {N} dias de busca; busca encerrada em {encerrada}."),
                               ("Próxima ação", "Registrar o não localizado (PER).")])
    return _alerta(f, ATENCAO, FALTA_PER, f"Ficha {f.id_ficha}: falta registrar o não localizado (PER).",
                   detalhes=[f"A busca foi encerrada em {encerrada}, após {N} dias sem localização conforme."])


def _sem_busca(f: FichaNaTela, dia: date) -> AlertaDeFicha:
    n = f.tentativas
    ultima = n == N - 1
    if f.urgente:
        return _alerta(f, URGENTE, SEM_BUSCA, f"FICHA URGENTE SEM BUSCA NO DIA {_data(dia)}",
                       campos=[("Ficha", f.id_ficha), ("Situação", "Estava na fila e não foi buscada."),
                               ("Tentativa", f"{n} de {N}." + (" A próxima é a última." if ultima else "")),
                               ("Próxima ação", "Disponível para distribuição no próximo dia útil.")])
    return _alerta(f, ATENCAO, SEM_BUSCA, f"Ficha {f.id_ficha} estava na fila e não foi buscada em {_data(dia)}.",
                   detalhes=[f"Continua pendente, com {n} de {N} tentativas" + ("; a próxima é a última." if ultima else ".")
                             + " Disponível para distribuição no próximo dia útil."])


def _busca_apos(f: FichaNaTela, dia: date, resultado: str) -> AlertaDeFicha:
    antes = f.percurso.encerramento_antes_de(dia)
    if resultado == ACHOU and antes.motivo != POR_ACHADO:
        return _alerta(f, ATENCAO, BUSCA_APOS,
                       f"{_nome(f)} foi encontrada em {_data(dia)}, depois de encerrada como "
                       f"{MOTIVOS[antes.motivo]} em {_data(antes.data)}.",
                       detalhes=["Vale a localização (regra 7): a ficha passa a contar como encontrada. A busca "
                                 "desse dia não conta como tentativa (RN-025)."])
    return _alerta(f, ATENCAO, BUSCA_APOS,
                   f"{_nome(f)} foi buscada em {_data(dia)}, depois de encerrada em {_data(antes.data)} "
                   f"({MOTIVOS[antes.motivo]}).",
                   detalhes=["A busca não conta como tentativa e a ficha não volta para a fila (RN-025). "
                             "Confira o registro."])


def _distribuida(f: FichaNaTela, dia: date) -> AlertaDeFicha:
    n = f.tentativas
    if f.urgente:
        return _alerta(f, URGENTE, DISTRIBUIDA, "FICHA URGENTE DISTRIBUÍDA E AINDA NÃO BUSCADA",
                       campos=[("Ficha", f.id_ficha), ("Situação", f"Distribuída em {_data(dia)}, sem busca no dia."),
                               ("Tentativa", f"{n} de {N}."),
                               ("Próxima ação", "Disponível para busca no próximo dia útil.")])
    return _alerta(f, INFORMATIVO, DISTRIBUIDA, f"Ficha {f.id_ficha} foi distribuída em {_data(dia)} e ainda não foi buscada.",
                   detalhes=[f"Disponível para a {n + 1}ª tentativa no próximo dia útil."])


# --- O alerta de cada ficha e a lista do dia --------------------------------------------

def _candidatos(f: FichaNaTela, dia: date, com_expediente: bool) -> list[AlertaDeFicha]:
    """Todos os alertas que a ficha teria no dia; fica o mais grave."""
    p = f.percurso
    busca, enc = p.dia(dia), p.encerramento
    candidatos = []
    if busca is not None and busca.numero is not None:            # uma tentativa no dia
        if busca.resultado == ACHOU:
            candidatos.append(_encontrada(f, busca.numero))
        elif enc is not None and enc.data == dia and enc.motivo == POR_TENTATIVAS:
            candidatos.append(_encerrada(f, dia))
        elif enc is not None and enc.data == dia and enc.motivo == POR_PER:
            candidatos.append(_per_antes(f, dia))
        elif f.tentativas == N - 1:
            candidatos.append(_ultima_tentativa(f, dia))
        else:
            candidatos.append(_nao_encontrada(f, dia, busca.resultado))
    elif busca is not None:                                          # busca depois do encerramento
        candidatos.append(_busca_apos(f, dia, busca.resultado))
    elif enc is not None and enc.data == dia and enc.motivo == POR_PER:
        candidatos.append(_per_antes(f, dia))                        # PER num dia sem busca
    elif p.na_fila and p.distribuida_em == dia:
        candidatos.append(_distribuida(f, dia))
    elif p.na_fila and com_expediente:
        candidatos.append(_sem_busca(f, dia))
    if p.falta_per and enc.data < dia:
        candidatos.append(_falta_per(f))
    return candidatos


def _gravidade(a: AlertaDeFicha) -> tuple:
    return NIVEIS.index(a.nivel), ORDEM_DOS_TIPOS.index(a.tipo), -a.tentativas, a.id_ficha


def alertas_do_dia(fichas_ate_o_dia: list[FichaNaTela], dia: date, com_expediente: bool) -> list[AlertaDeFicha]:
    """
    Os alertas do dia, do mais grave para o menos grave. `fichas_ate_o_dia` são as de
    consultar_fichas(base, dia); com_expediente: o núcleo registrou algo no dia.
    """
    alertas = []
    for f in fichas_ate_o_dia:
        candidatos = _candidatos(f, dia, com_expediente)
        if candidatos:
            alertas.append(min(candidatos, key=_gravidade))
    return sorted(alertas, key=_gravidade)
