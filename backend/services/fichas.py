"""
fichas.py: calcula a situação de cada ficha a partir dos lançamentos VÁLIDOS.

Nada aqui é guardado no banco (opção B do modelo de dados): situação, tempo de
busca e tentativas são sempre recalculados, para nunca haver duas fontes da verdade.

Regras do dicionário aplicadas:
- Regra 7: ficha encontrada = tem REC com conferência conforme.
- Regra 6: tempo de busca = horas corridas da 1ª RED até o REC conforme.
- Regra 5: cada dia com evento de busca conta como tentativa (ver dias_de_busca).
- ADR-0010: ficha em aberto conta até o fim do período, como tempo MÍNIMO.
"""
from dataclasses import dataclass
from datetime import date, datetime, time

from backend.config import parametros as P
from backend.services.tratamento import LancamentoTratado, Periodo, dias_de_busca

ENCONTRADA, NAO_LOCALIZADA, EM_ABERTO = "encontrada", "nao_localizada", "em_aberto"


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
        achado = recs[0] if recs else None

        if achado:
            situacao = ENCONTRADA
        elif any(l.codigo == P.PER for l in ls):
            situacao = NAO_LOCALIZADA
        else:
            situacao = EM_ABERTO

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
            tentativas=len(dias_de_busca(ls)),
            comunicada=any(l.codigo == P.COM for l in ls),
            tempo_busca_h=tempo,
            tempo_ate_corte_h=tempo_corte,
            quem_encontrou=achado.buscador_creditado if achado else None,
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