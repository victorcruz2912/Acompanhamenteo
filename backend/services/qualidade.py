"""
qualidade.py: a tela Qualidade dos dados (ADR-0024). Sem Flask e sem banco.

Mostra o que o tratamento fez com a planilha da base em uso (ADR-0011): nada é recalculado aqui,
são as ocorrências que a importação gravou. A tela tem:
- o resumo: as mesmas contas da pergunta 4 (indicadores.qualidade), cada linha contada uma vez;
- o que foi feito em cada regra, em linguagem simples (REGRAS);
- cada registro tratado: a linha da planilha, a ficha, a etapa, o valor que veio e o valor usado;
- os avisos das tabelas de apoio (cadastro, tipos de atividade e ausências).

Abas (o que foi feito com o registro, como no resumo):
- descartados: fora dos cálculos (cópias, datas impossíveis, campos ilegíveis...);
- sinalizados: nos cálculos, com algo para conferir (hora completada, crédito corrigido...);
- corrigidos: só o formato (código em minúsculas, data dd/mm/aaaa);
- situações válidas: a cobertura do chefe (RN-017), que não é problema (parametros.ACOES_SEM_PROBLEMA).

Privacidade (ADR-0018): sem a permissão de ver as ausências, o tipo delas (folga, férias) sai do
texto do motivo; fica só "ausente".
"""
import re
from collections import Counter
from dataclasses import dataclass

from backend.config import parametros as P
from backend.services import formatacao as F
from backend.services import indicadores as calc
from backend.services.bases import BaseEmUso
from backend.services.importacao_service import BaseTratada
from backend.services.telas import Aba, Destaque
from backend.services.tratamento import ACOES_QUE_SINALIZAM, LancamentoTratado, Ocorrencia

# Regra -> (o que veio na planilha, o que o sistema fez). Resumo da tabela de docs/regras-de-negocio.md.
REGRAS = {
    "RN-001": ("Código da atividade com espaços ou minúsculas", "Padronizado"),
    "RN-002": ("Data no formato dd/mm/aaaa", "Convertida para aaaa-mm-dd"),
    "RN-003": ("Linha copiada, idêntica a outra", "Cópia descartada; vale a primeira"),
    "RN-004": ("Data fora do período da base", "Descartada"),
    "RN-005": ("Data num sábado ou domingo", "Descartada"),
    "RN-010": ("Mesmo id_lancamento em registros diferentes", "Os dois mantidos (o sistema usa chave própria)"),
    "RN-013": ("Comunicado (COM) sem o encaminhamento (ENC)", "Sinalizado"),
    "RN-014": ("Prioridade diferente da predominante na ficha", "Vale a predominante"),
    "RN-015": ("Não localizado (PER) antes do previsto", "Sinalizado; a ficha é encerrada no dia do PER"),
    "RN-016": ("Processo encontrado (REC conforme) em mais de um dia", "Vale o primeiro"),
    "RN-017": ("Etapa registrada por outra função", "Cobrindo uma ausência: válido; sem ausência: sinalizado"),
    "RN-018": ("Etapa registrada de novo (redundante)", "Descartada; vale o registro sem defeito mais cedo"),
    "RN-019": ("Buscador inexistente, ausente, novo ou diferente de quem tinha a ficha",
               "Crédito a quem tinha a ficha pela RED do dia"),
    "RN-020": ("Hora vazia, fora do expediente ou antes da RED do dia",
               "Completada no horário padrão (RED e DEV) ou desconsiderada"),
    "RN-021": ("Dia de busca sem a RED", "RED inserida no horário padrão"),
    "RN-022": ("Área diferente da área da RED do dia", "Vale a área da RED"),
    "RN-023": ("Responsável inexistente ou ausente", "Evento mantido, sem crédito ao responsável"),
    "RN-024": ("Ficha, código ou data ausente ou ilegível", "Descartada"),
    "RN-025": ("Busca depois do encerramento da ficha", "Sinalizada: não conta como tentativa"),
}

# --- Abas: o que foi feito com o registro ---
DESCARTADOS = "descartados"
SINALIZADOS = "sinalizados"
CORRIGIDOS = "corrigidos"
VALIDOS = "validos"
ABAS = {None: "Problemas", DESCARTADOS: "Descartados", SINALIZADOS: "Sinalizados", CORRIGIDOS: "Corrigidos",
        VALIDOS: "Situações válidas"}
PROBLEMAS = (DESCARTADOS, SINALIZADOS, CORRIGIDOS)

# Ação gravada na ocorrência -> como aparece na tela.
ACOES = {
    "descartado": "Descartado", "corrigido": "Corrigido", "imputado": "Hora completada",
    "inferido": "Crédito corrigido", "sinalizado": "Sinalizado", "inserido": "Inserido",
    "cobertura": "Cobertura (válido)",
}
# Campo sem valor usado: o que aconteceu com ele (RN-020, RN-023, RN-019 e RN-010).
SEM_VALOR_USADO = {"hora": "desconsiderada", "id_responsavel": "sem crédito", "id_buscador": "não identificado",
                   "id_lancamento": "chave própria do sistema"}
CABECALHO_DO_CSV = ["Linha da planilha", "Data", "Ficha", "Etapa", "Regra", "Problema", "O que foi feito",
                    "Campo", "Na planilha", "Usado", "Motivo"]


class GrupoInvalido(ValueError):
    """A aba pedida não existe."""


def grupo_da_acao(acao: str) -> str:
    if acao in P.ACOES_SEM_PROBLEMA:
        return VALIDOS
    if acao == "descartado":
        return DESCARTADOS
    if acao in ACOES_QUE_SINALIZAM:
        return SINALIZADOS
    return CORRIGIDOS


def sem_tipo_de_ausencia(texto: str) -> str:
    """
    'C02 estava ausente (folga) em 05/03/2026' -> 'C02 estava ausente em 05/03/2026' (ADR-0018).
    É o formato de Cadastro.motivo_inativo, o único texto com o tipo da ausência. Outros parênteses
    ficam, como em 'Líder ausente (C07)', que diz quem, e não por quê.
    """
    return re.sub(r"\bestava ausente \([^)]*\)", "estava ausente", texto)


@dataclass(frozen=True)
class RegistroTratado:
    linha: int | None              # linha da planilha; None: registro inserido pelo tratamento
    data: str
    ficha: str
    etapa: str
    regra: str
    problema: str
    acao: str
    grupo: str
    campo: str
    na_planilha: str
    usado: str
    motivo: str

    def contem(self, procura: str) -> bool:
        """A ficha (parte do número, sem diferenciar maiúsculas) ou o número exato da linha."""
        texto = procura.strip().upper()
        return texto in self.ficha.upper() or (texto.isdigit() and self.linha == int(texto))

    def para_csv(self) -> list[str]:
        return [str(self.linha) if self.linha else "inserido pelo tratamento", self.data, self.ficha, self.etapa,
                self.regra, self.problema, self.acao, self.campo, self.na_planilha, self.usado, self.motivo]


def _original(l: LancamentoTratado, campo: str) -> str:
    return getattr(l.entrada, campo).strip() if l.entrada else ""


def _registro(l: LancamentoTratado, o: Ocorrencia, ver_ausencias: bool) -> RegistroTratado:
    problema = REGRAS.get(o.regra, (o.regra, ""))[0]
    motivo = o.descricao if ver_ausencias else sem_tipo_de_ausencia(o.descricao)
    data = f"{l.data:%d/%m/%Y}" if l.data else (_original(l, "data") or "vazia")
    if o.valor_usado is not None:
        usado = o.valor_usado
    elif o.acao == "descartado":
        usado = "fora dos cálculos"
    else:
        usado = SEM_VALOR_USADO.get(o.campo, "desconsiderado") if o.campo else ""
    return RegistroTratado(
        linha=l.linha, data=data, ficha=l.id_ficha or "sem número", etapa=l.codigo or _original(l, "codigo_atividade"),
        regra=o.regra, problema=problema, acao=ACOES.get(o.acao, o.acao), grupo=grupo_da_acao(o.acao),
        campo=o.campo or "", na_planilha=o.valor_original if o.valor_original is not None else "", usado=usado,
        motivo=motivo,
    )


def registros_tratados(base: BaseTratada, ver_ausencias: bool) -> list[RegistroTratado]:
    """Um registro por regra aplicada, na ordem da planilha; os inseridos pelo tratamento no fim."""
    registros = [_registro(l, o, ver_ausencias) for l in base.tratamento.lancamentos for o in l.ocorrencias]
    return sorted(registros, key=lambda r: (r.linha is None, r.linha or 0, r.regra))


# ---------------------------------------------------------------------------
# A tela
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class RegraNaTela:
    regra: str
    problema: str
    tratamento: str
    quantidade: int
    registros: str                 # a quantidade, escrita
    grupo_do_link: str | None      # a aba onde os registros dela aparecem
    atual: bool


@dataclass(frozen=True)
class OpcaoDeRegra:
    valor: str
    texto: str
    atual: bool


@dataclass(frozen=True)
class TelaDeQualidade:
    base: str
    referencia: str
    resumo: list[Destaque]
    regras: list[RegraNaTela]
    abas: list[Aba]
    opcoes_de_regra: list[OpcaoDeRegra]
    registros: list[RegistroTratado]
    contagem: str                  # "Mostrando 12 de 96 registros"
    avisos: list[str]
    sem_registros: str


def _resumo(q: calc.Qualidade) -> list[Destaque]:
    return [
        Destaque("Linhas na planilha", F.inteiro(q.linhas_do_arquivo), "arquivo de produção"),
        Destaque("Com algum problema", F.inteiro(q.linhas_com_problema),
                 f"{F.porcento(q.linhas_com_problema, q.linhas_do_arquivo)} das linhas"),
        Destaque("Descartadas", F.inteiro(q.descartadas), "fora dos cálculos"),
        Destaque("Sinalizadas", F.inteiro(q.sinalizadas), "nos cálculos, para conferir"),
        Destaque("Corrigidas", F.inteiro(q.corrigidas), "só o formato"),
        Destaque("Inseridas", F.inteiro(q.registros_inseridos), "RED que faltava no dia"),
    ]


def _descrever_base(em_uso: BaseEmUso | None, base: BaseTratada) -> tuple[str, str]:
    nome = em_uso.nome if em_uso else base.origem
    partes = [f"Período {base.periodo.inicio:%d/%m/%Y} a {base.periodo.fim:%d/%m/%Y}"]
    if base.realizada_em:
        partes.append(f"importada em {base.realizada_em:%d/%m/%Y às %H:%M}")
    return nome, " · ".join(partes)


def tela_de_qualidade(base: BaseTratada, em_uso: BaseEmUso | None, grupo: str | None, regra: str | None,
                      procura: str | None, ver_ausencias: bool) -> TelaDeQualidade:
    if grupo not in ABAS:
        raise GrupoInvalido(f"Aba desconhecida: {grupo}. Use uma das abas da tela.")
    todos = registros_tratados(base, ver_ausencias)
    por_regra = Counter(r.regra for r in todos)
    problemas_por_regra = Counter(r.regra for r in todos if r.grupo in PROBLEMAS)
    regras = [RegraNaTela(nome, *REGRAS.get(nome, (nome, "")), n, F.inteiro(n),
                          None if problemas_por_regra[nome] else VALIDOS, nome == regra)
              for nome, n in sorted(por_regra.items())]

    filtrados = [r for r in todos if (regra is None or r.regra == regra) and (not procura or r.contem(procura))]
    na_aba = lambda r, g: r.grupo in PROBLEMAS if g is None else r.grupo == g  # noqa: E731
    abas = [Aba(rotulo, filtro, F.inteiro(sum(na_aba(r, filtro) for r in filtrados)), filtro == grupo)
            for filtro, rotulo in ABAS.items()]
    mostrados = [r for r in filtrados if na_aba(r, grupo)]
    opcoes = [OpcaoDeRegra(nome, f"{nome}: {REGRAS.get(nome, (nome,))[0]}", nome == regra) for nome in sorted(por_regra)]
    nome, referencia = _descrever_base(em_uso, base)
    contagem = f"Mostrando {F.plural(len(mostrados), 'registro', 'registros')} de {F.inteiro(len(todos))}"
    vazio = ("Nenhum registro com esse filtro." if regra or procura
             else "Nenhum registro nesta aba: a planilha não teve esse tipo de tratamento.")
    return TelaDeQualidade(nome, referencia, _resumo(calc.qualidade(base)), regras, abas, opcoes, mostrados,
                           contagem, list(base.cadastro.avisos), vazio)


def csv_da_qualidade(base: BaseTratada, ver_ausencias: bool) -> str:
    """Todos os registros tratados (todas as abas), com os mesmos textos da tela."""
    return F.gerar_csv(CABECALHO_DO_CSV, [r.para_csv() for r in registros_tratados(base, ver_ausencias)])
