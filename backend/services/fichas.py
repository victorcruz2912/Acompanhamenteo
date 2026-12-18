"""
fichas.py: calcula a situação de cada ficha a partir dos lançamentos VÁLIDOS.

Nada aqui é guardado no banco (opção B do modelo de dados): situação, tempo de
busca e tentativas são sempre recalculados, para nunca haver duas fontes da verdade.

Regras do dicionário aplicadas:
- Regras 5 e 7 e o fluxo, item 7: a situação e as tentativas vêm do percurso da ficha
  (percurso.py, ADR-0023): encontrada (REC conforme); não localizada (encerrada sem
  localização na última tentativa ou pelo PER); ou em aberto, na fila do próximo dia útil.
  Só contam as tentativas até o encerramento.
- Regra 6: tempo de busca = horas corridas da 1ª RED até o REC conforme.
- ADR-0010: ficha em aberto conta até o fim do período, como tempo MÍNIMO.
"""
from dataclasses import dataclass
from datetime import date, datetime, time

from backend.config import parametros as P
# As três situações são definidas em percurso.py e continuam importáveis daqui, como antes.
from backend.services.percurso import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA, percurso  # noqa: F401
from backend.services.tratamento import LancamentoTratado, Periodo


@dataclass
class ResumoFicha:
    id_ficha: str
    prioridade: str
    situacao: str
    inicio_busca: datetime | None   # 1ª RED (None se não houver RED com hora)
    data_achado: date | None
    hora_achado: time | None         # None se o REC não tem hora válida (RN-020)
    tentativas: int
    comunicada: bool                 # tem COM
    tempo_busca_h: float | None      # encontrada, com hora conhecida: tempo exato
    tempo_ate_corte_h: float | None  # em aberto: tempo mínimo até o fim do período
    quem_encontrou: str | None = None  # buscador creditado no REC conforme (None: não encontrada ou sem buscador)
    encerrada_em: date | None = None   # dia do encerramento: o achado, a última tentativa ou o PER (ADR-0023)


def _horas(inicio: datetime, fim: datetime) -> float:
    return round((fim - inicio).total_seconds() / 3600, 2)


def resumir_fichas(lancamentos: list[LancamentoTratado], prioridades: dict[str, str],
                   periodo: Periodo) -> dict[str, ResumoFicha]:
    por_ficha: dict[str, list[LancamentoTratado]] = {f: [] for f in prioridades}
    for l in lancamentos:
        if not l.descartado:
            por_ficha[l.id_ficha].append(l)

    resumos = {}
    for ficha, ls in sorted(por_ficha.items()):
        reds = sorted((l for l in ls if l.codigo == P.RED and l.hora is not None), key=lambda x: (x.data, x.hora))
        inicio = datetime.combine(reds[0].data, reds[0].hora) if reds else None
        recs = sorted((l for l in ls if l.codigo == P.REC and l.resultado == P.CONFORME),
                      key=lambda x: (x.data, x.hora or time.max, x.posicao))
        achado = recs[0] if recs else None   # RN-016: vale o primeiro REC conforme
        caminho = percurso(ficha, ls)        # situação e tentativas: a regra única (ADR-0023)
        situacao = caminho.situacao

        tempo = None
        if achado and achado.hora and inicio:
            tempo = _horas(inicio, datetime.combine(achado.data, achado.hora))
        tempo_corte = _horas(inicio, periodo.corte) if situacao == EM_ABERTO and inicio else None

        resumos[ficha] = ResumoFicha(
            id_ficha=ficha,
            prioridade=prioridades[ficha],
            situacao=situacao,
            inicio_busca=inicio,
            data_achado=achado.data if achado else None,
            hora_achado=achado.hora if achado else None,
            tentativas=len(caminho.tentativas),
            comunicada=any(l.codigo == P.COM for l in ls),
            tempo_busca_h=tempo,
            tempo_ate_corte_h=tempo_corte,
            quem_encontrou=achado.buscador_creditado if achado else None,
            encerrada_em=caminho.encerrada_em,
        )
    return resumos


def verificar_coerencia(resumos: dict[str, ResumoFicha]) -> list[str]:
    """
    Verificação final da importação (ADR-0011): toda ficha comunicada ao solicitante
    (COM) precisa estar encontrada. Foi esta verificação que revelou o erro da
    primeira versão das regras (ADR-0009). A lista vazia significa "coerente".
    """
    return [f"{r.id_ficha}: comunicada ao solicitante, mas a situação calculada é '{r.situacao}'"
            for r in resumos.values() if r.comunicada and r.situacao != ENCONTRADA]