"""
tratamento.py: etapa TRANSFORMAR do ETL. Aplica as regras da ADR-0011.

Princípio: para cada lançamento, três perguntas são respondidas SEPARADAMENTE:
  1. O evento aconteceu?  Só é descartado o registro que é cópia ou impossível.
  2. Quando?              Data e hora são avaliadas à parte.
  3. Quem fez?            Buscador e responsável são avaliados à parte.

Nenhum lançamento é apagado: cada decisão vira uma Ocorrencia (regra, ação,
campo, valor original, valor usado e explicação).

Ordem de aplicação (ADR-0011):
  1. Correções de formato ............ RN-001, RN-002 (e RN-024: campo essencial ilegível)
  2. Descartes de registros inteiros . RN-003, RN-004, RN-005
  3. Representantes e redundantes .... RN-018 (refinada pela ADR-0014: P1 e P2)
  4. Campos ........................... RN-020 (hora), RN-019 (buscador), RN-022 (área), RN-023 (responsável)
  5. Sinalizações de fluxo ............ RN-010, RN-013, RN-014, RN-015, RN-016, RN-025, RN-017

A RN-021 (ADR-0012) insere a RED ausente logo após o passo 3, para que os passos
seguintes já encontrem o fluxo da ficha completo.

As tentativas e o encerramento de cada ficha (RN-015 e RN-025) vêm de percurso.py
(ADR-0023), o mesmo cálculo da tela Fichas, dos alertas e dos indicadores.

Este módulo não conhece o Flask nem o banco: recebe dados e devolve dados.
Por isso cada regra pode ser testada isoladamente (tests/unitarios/test_tratamento.py).
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from backend.config import parametros as P
from backend.services.leitura_csv import Cadastro
from backend.services.percurso import ACHOU, MOTIVOS, POR_ACHADO, percurso
from backend.validators.csv_schemas import LancamentoEntrada

# Ações que fazem um lançamento VÁLIDO ser "sinalizado" (merece análise).
ACOES_QUE_SINALIZAM = {"imputado", "inferido", "sinalizado", "inserido"}


# ---------------------------------------------------------------------------
# Estruturas de dados
# ---------------------------------------------------------------------------
@dataclass
class Ocorrencia:
    regra: str
    acao: str  # corrigido | descartado | imputado | inferido | sinalizado | cobertura | inserido
    descricao: str
    campo: str | None = None
    valor_original: str | None = None
    valor_usado: str | None = None


@dataclass(eq=False)  # eq=False: cada registro é único (comparado pela identidade), e pode ser chave de dicionário
class LancamentoTratado:
    entrada: LancamentoEntrada | None  # a linha como veio no arquivo (None = gerado pelo tratamento)
    id_lancamento: int | None
    data: date | None
    hora: time | None
    id_ficha: str
    prioridade: str
    codigo: str
    responsavel: str  # informado no arquivo (padronizado)
    buscador: str  # informado no arquivo (padronizado)
    area: str
    resultado: str
    observacao: str
    hora_imputada: bool = False
    buscador_creditado: str | None = None
    responsavel_creditado: str | None = None
    descartado: bool = False
    ocorrencias: list[Ocorrencia] = field(default_factory=list)

    @property
    def gerado(self) -> bool:
        """True para registros inseridos pelo tratamento (ADR-0012), que não vieram do arquivo."""
        return self.entrada is None

    @property
    def linha(self) -> int | None:
        return self.entrada.linha if self.entrada else None

    @property
    def posicao(self) -> int:
        """Ordem de desempate: linha do arquivo; registros gerados vêm depois de todos."""
        return self.linha if self.linha is not None else 10**9

    @property
    def sinalizado(self) -> bool:
        return not self.descartado and any(o.acao in ACOES_QUE_SINALIZAM for o in self.ocorrencias)

    def registrar(self, regra: str, acao: str, descricao: str, campo=None, original=None, usado=None):
        self.ocorrencias.append(Ocorrencia(regra, acao, descricao, campo, original, usado))

    def descartar(self, regra: str, descricao: str) -> None:
        self.descartado = True
        self.registrar(regra, "descartado", descricao)


@dataclass(frozen=True)
class Periodo:
    inicio: date
    fim: date
    informado: bool = True  # False = inferido automaticamente

    def contem(self, dia: date) -> bool:
        return self.inicio <= dia <= self.fim

    @property
    def corte(self) -> datetime:
        """Fim do período: 00h00 do dia seguinte à data final (ADR-0010)."""
        return datetime.combine(self.fim + timedelta(days=1), time(0, 0))


@dataclass
class ResultadoTratamento:
    lancamentos: list[LancamentoTratado]
    prioridades: dict[str, str]  # prioridade consolidada de cada ficha (RN-014)

    def validos(self) -> list[LancamentoTratado]:
        return [l for l in self.lancamentos if not l.descartado]


# ---------------------------------------------------------------------------
# Leitura de valores
# ---------------------------------------------------------------------------
def ler_data(texto: str) -> tuple[date | None, bool]:
    """Devolve (data, foi_convertida). Aceita aaaa-mm-dd e dd/mm/aaaa (RN-002)."""
    for formato, convertida in (("%Y-%m-%d", False), ("%d/%m/%Y", True)):
        try:
            return datetime.strptime(texto.strip(), formato).date(), convertida
        except ValueError:
            continue
    return None, False


def _ler_hora(texto: str) -> time | None:
    try:
        return datetime.strptime(texto.strip(), "%H:%M").time()
    except ValueError:
        return None


def _ler_id(texto: str) -> int | None:
    """
    id_lancamento é "número inteiro" (dicionário). Valores que não são número, ou que
    não cabem num inteiro de 64 bits, ficam como None: o original continua guardado
    em valores_originais. Sem esse limite, um id gigante derrubaria a gravação.
    """
    texto = texto.strip()
    return int(texto) if texto.isdigit() and len(texto) <= 18 else None


def _somar_minutos(hora: time, minutos: int) -> time:
    return (datetime.combine(date.min, hora) + timedelta(minutes=minutos)).time()


def _hhmm(hora: time | None) -> str:
    return hora.strftime("%H:%M") if hora else "(vazia)"


def inferir_periodo(datas: list[date]) -> Periodo:
    """
    Premissa documentada: quando o período não é informado, entram as semanas
    (segunda a domingo) com pelo menos FRACAO_MINIMA_DA_SEMANA dos lançamentos.
    Datas isoladas muito fora do período (ex.: um lançamento de outro mês)
    não "esticam" o período.
    """
    if not datas:
        raise ValueError("Não há datas válidas para inferir o período.")
    semanas = Counter(d - timedelta(days=d.weekday()) for d in datas)
    minimo = P.FRACAO_MINIMA_DA_SEMANA * len(datas)
    escolhidas = sorted(s for s, n in semanas.items() if n >= minimo)
    return Periodo(escolhidas[0], escolhidas[-1] + timedelta(days=6), informado=False)


# ---------------------------------------------------------------------------
# Funções auxiliares sobre um grupo (mesma ficha, mesmo dia)
# ---------------------------------------------------------------------------
def _grupos_ficha_dia(lancs) -> dict[tuple[str, date], list[LancamentoTratado]]:
    grupos = defaultdict(list)
    for l in lancs:
        if not l.descartado:
            grupos[(l.id_ficha, l.data)].append(l)
    return grupos


def _expediente_geral(cad: Cadastro) -> tuple[time, time]:
    """Menor entrada e maior saída conhecidas na equipe (substituto da ADR-0014, P3)."""
    conhecidos = [c for c in cad.colaboradores.values() if c.horario_inicio and c.horario_fim]
    if not conhecidos:
        return time(0, 0), time(23, 59)
    return min(c.horario_inicio for c in conhecidos), max(c.horario_fim for c in conhecidos)


def _expediente(l: LancamentoTratado, cad: Cadastro) -> tuple[time, time]:
    """
    Horário de trabalho de quem fez a etapa: buscador nas etapas de busca, senão o
    responsável. Pessoa fora do cadastro, ou com expediente desconhecido, usa o geral.
    """
    pessoa = l.buscador if l.codigo in P.ETAPAS_DE_BUSCA and l.buscador in cad.colaboradores else l.responsavel
    colaborador = cad.colaboradores.get(pessoa)
    if colaborador and colaborador.horario_inicio and colaborador.horario_fim:
        return colaborador.horario_inicio, colaborador.horario_fim
    return _expediente_geral(cad)


def _dentro_do_expediente(l, cad) -> bool:
    inicio, fim = _expediente(l, cad)
    return l.hora is not None and inicio <= l.hora <= fim


def _primeira_red(grupo, cad) -> time | None:
    horas = [x.hora for x in grupo if x.codigo == P.RED and _dentro_do_expediente(x, cad)]
    return min(horas) if horas else None


def _motivo_hora_invalida(l, grupo, cad) -> str | None:
    if l.hora is None:
        return "hora vazia ou em formato inválido"
    inicio, fim = _expediente(l, cad)
    if not inicio <= l.hora <= fim:
        return f"{_hhmm(l.hora)} fora do expediente ({_hhmm(inicio)} às {_hhmm(fim)})"
    if l.codigo in (P.REC, P.DEV):
        red = _primeira_red(grupo, cad)
        if red and l.hora < red:
            return f"{_hhmm(l.hora)} antes da redistribuição do dia ({_hhmm(red)})"
    return None


def _quem_tinha_a_ficha(grupo, ate: time | None) -> str | None:
    """
    Buscador da última RED do dia até o momento do evento (fluxo, item 2).
    RED sem hora conhecida é tratada como posterior às de hora conhecida,
    porque só repasses no meio do dia ficam sem a hora padrão.
    """
    reds = [x for x in grupo if x.codigo == P.RED]
    conhecidas = sorted((x for x in reds if x.hora is not None), key=lambda x: (x.hora, x.posicao))
    if ate is not None:
        conhecidas = [x for x in conhecidas if x.hora <= ate]
    desconhecidas = sorted((x for x in reds if x.hora is None), key=lambda x: x.posicao)
    ordem = conhecidas + desconhecidas
    return ordem[-1].buscador_creditado if ordem else None


# ---------------------------------------------------------------------------
# 1. Correções de formato
# ---------------------------------------------------------------------------
def _normalizar(e: LancamentoEntrada, cad: Cadastro) -> LancamentoTratado:
    data, data_convertida = ler_data(e.data)
    codigo = e.codigo_atividade.strip().upper()
    l = LancamentoTratado(
        entrada=e,
        id_lancamento=_ler_id(e.id_lancamento),
        data=data,
        hora=_ler_hora(e.hora),
        id_ficha=e.id_ficha.strip().upper(),
        prioridade=e.prioridade.strip().upper(),
        codigo=codigo,
        responsavel=e.id_responsavel.strip().upper(),
        buscador=e.id_buscador.strip().upper(),
        area=e.area.strip(),
        resultado=e.resultado_conferencia.strip().lower(),
        observacao=e.observacao.strip(),
    )
    if codigo != e.codigo_atividade and codigo in cad.tipos:
        l.registrar("RN-001", "corrigido", "Código de atividade padronizado (espaços/maiúsculas)",
                    "codigo_atividade", e.codigo_atividade, codigo)
    if data_convertida:
        l.registrar("RN-002", "corrigido", "Data convertida de dd/mm/aaaa para aaaa-mm-dd",
                    "data", e.data, data.isoformat())

    ilegiveis = []
    if not l.id_ficha:
        ilegiveis.append("id_ficha")
    if codigo not in cad.tipos:
        ilegiveis.append(f"codigo_atividade ('{e.codigo_atividade}')")
    if data is None:
        ilegiveis.append(f"data ('{e.data}')")
    if ilegiveis:
        l.descartar("RN-024", f"Campo essencial ausente ou irreconhecível: {', '.join(ilegiveis)}")
    return l


# ---------------------------------------------------------------------------
# 2. Descartes de registros inteiros
# ---------------------------------------------------------------------------
def _rn003_duplicados_exatos(lancs) -> None:
    primeira_linha: dict[tuple, int] = {}
    for l in lancs:
        chave = tuple(l.entrada.valores_originais().values())
        if chave in primeira_linha:
            if not l.descartado:
                l.descartar("RN-003", f"Cópia exata da linha {primeira_linha[chave]}")
        else:
            primeira_linha[chave] = l.linha


def _rn004_rn005_datas(lancs, periodo: Periodo) -> None:
    for l in lancs:
        if l.descartado:
            continue
        if not periodo.contem(l.data):
            l.descartar("RN-004", f"Data {l.data:%d/%m/%Y} fora do período "
                                  f"{periodo.inicio:%d/%m/%Y} a {periodo.fim:%d/%m/%Y}")
        elif l.data.weekday() not in P.DIAS_UTEIS:
            l.descartar("RN-005", f"Data {l.data:%d/%m/%Y} cai em fim de semana (regra 1 do dicionário)")


# ---------------------------------------------------------------------------
# 3. Representantes e redundantes
# ---------------------------------------------------------------------------
def _preferencia(x: LancamentoTratado, grupo, cad: Cadastro) -> tuple:
    """
    Ordem de escolha do representante (ADR-0014, P1): primeiro o registro SEM DEFEITOS
    (hora, buscador e responsável válidos); a data e a hora só desempatam entre
    registros igualmente bons. O representante é o primeiro desta ordenação.
    """
    return (_motivo_hora_invalida(x, grupo, cad) is not None,
            x.codigo in P.ETAPAS_DE_BUSCA and cad.motivo_inativo(x.buscador, x.data) is not None,
            cad.motivo_inativo(x.responsavel, x.data) is not None,
            x.data,
            x.hora or time.max,
            x.posicao)


def _descartar_redundantes(registros, contexto, cad: Cadastro, etapa: str, onde: str) -> None:
    representante, *redundantes = sorted(registros, key=lambda x: _preferencia(x, contexto[x], cad))
    for r in redundantes:
        r.descartar("RN-018", f"Redundante: a etapa {etapa} da ficha {r.id_ficha} {onde} "
                              f"já está representada pela linha {representante.linha}")


def _rn018_redundantes(lancs, cad: Cadastro) -> None:
    grupos = _grupos_ficha_dia(lancs)
    contexto = {l: grupo for grupo in grupos.values() for l in grupo}  # o dia de cada registro

    # REC e DEV: uma vez por dia (várias RED no dia são normais: repasses).
    for (ficha, dia), grupo in grupos.items():
        etapas = defaultdict(list)
        for l in grupo:
            if l.codigo in (P.REC, P.DEV):
                etapas[(l.codigo, l.resultado)].append(l)
        for (codigo, resultado), registros in etapas.items():
            if len(registros) > 1:
                _descartar_redundantes(registros, contexto, cad, f"{codigo} {resultado}".strip(),
                                       f"em {dia:%d/%m/%Y}")

    # DIS, ENC, COM e PER: uma vez por ficha, em qualquer dia (ADR-0014, P2).
    por_ficha = defaultdict(list)
    for l in lancs:
        if not l.descartado and l.codigo in P.ETAPAS_UNICAS_DA_FICHA:
            por_ficha[(l.id_ficha, l.codigo)].append(l)
    for (ficha, codigo), registros in por_ficha.items():
        if len(registros) > 1:
            _descartar_redundantes(registros, contexto, cad, codigo, "(etapa que ocorre uma vez por ficha)")


# ---------------------------------------------------------------------------
# 4. Campos
# ---------------------------------------------------------------------------
def _rn020_horas(lancs, cad: Cadastro) -> None:
    grupos = _grupos_ficha_dia(lancs)
    # Primeiro as RED, porque a validade da hora de REC e DEV depende delas.
    for passo in ("RED", "demais"):
        for (ficha, dia), grupo in grupos.items():
            for l in grupo:
                if (l.codigo == P.RED) != (passo == "RED"):
                    continue
                motivo = _motivo_hora_invalida(l, grupo, cad)
                if motivo is None:
                    continue
                original = l.entrada.hora or "(vazia)"
                inicio, fim = _expediente(l, cad)
                outras_red = [x for x in grupo if x.codigo == P.RED and x is not l]
                if l.codigo == P.RED and not outras_red:
                    l.hora, l.hora_imputada = _somar_minutos(inicio, P.MINUTOS_RED_APOS_ENTRADA), True
                    l.registrar("RN-020", "imputado", f"{motivo}; usado o horário padrão da RED "
                                f"(entrada + {P.MINUTOS_RED_APOS_ENTRADA} min)", "hora", original, _hhmm(l.hora))
                elif l.codigo == P.DEV:
                    l.hora, l.hora_imputada = _somar_minutos(fim, -P.MINUTOS_DEV_ANTES_DO_FIM), True
                    l.registrar("RN-020", "imputado", f"{motivo}; usado o horário padrão da DEV "
                                f"(fim do expediente − {P.MINUTOS_DEV_ANTES_DO_FIM} min)", "hora", original, _hhmm(l.hora))
                else:
                    l.hora = None
                    efeito = "; tempo de busca indeterminado" if l.codigo == P.REC else ""
                    l.registrar("RN-020", "sinalizado", f"{motivo}; hora desconsiderada{efeito}",
                                "hora", original, None)


def _rn019_buscador(lancs, cad: Cadastro) -> None:
    grupos = _grupos_ficha_dia(lancs)
    for (ficha, dia), grupo in grupos.items():  # primeiro as RED: elas dizem quem tinha a ficha
        for l in grupo:
            if l.codigo != P.RED:
                continue
            motivo = cad.motivo_inativo(l.buscador, dia)
            if motivo is None:
                l.buscador_creditado = l.buscador
            else:
                l.registrar("RN-019", "sinalizado", f"Buscador inválido na redistribuição: {motivo}",
                            "id_buscador", l.buscador, None)
    for (ficha, dia), grupo in grupos.items():
        for l in grupo:
            if l.codigo not in (P.REC, P.DEV):
                continue
            motivo = cad.motivo_inativo(l.buscador, dia)
            dono = _quem_tinha_a_ficha(grupo, l.hora)
            if motivo is None and dono in (None, l.buscador):
                l.buscador_creditado = l.buscador
                continue
            motivo = motivo or f"{l.buscador} não era quem estava com a ficha (RED para {dono})"
            if dono:
                l.buscador_creditado = dono
                l.registrar("RN-019", "inferido", f"{motivo}; crédito a quem tinha a ficha pela RED do dia",
                            "id_buscador", l.buscador, dono)
            else:
                l.registrar("RN-019", "sinalizado", f"{motivo}; buscador não identificado",
                            "id_buscador", l.buscador, None)


def _rn022_area(lancs) -> None:
    for (ficha, dia), grupo in _grupos_ficha_dia(lancs).items():
        reds = sorted((x for x in grupo if x.codigo == P.RED), key=lambda x: (x.hora is None, x.hora or time.min, x.posicao))
        if not reds:
            continue
        area_do_dia = reds[0].area
        for l in grupo:
            if l.area != area_do_dia:
                l.registrar("RN-022", "sinalizado", f"Área diferente da área da RED do dia ({area_do_dia})",
                            "area", l.area, area_do_dia)
                l.area = area_do_dia


def _rn023_responsavel(lancs, cad: Cadastro) -> None:
    for l in lancs:
        if l.descartado:
            continue
        motivo = cad.motivo_inativo(l.responsavel, l.data)
        if motivo is None:
            l.responsavel_creditado = l.responsavel
        else:
            l.registrar("RN-023", "sinalizado", f"Responsável inválido: {motivo}; evento mantido, sem crédito",
                        "id_responsavel", l.responsavel, None)


# ---------------------------------------------------------------------------
# 5. Sinalizações de fluxo
# ---------------------------------------------------------------------------
def _por_ficha(lancs) -> dict[str, list[LancamentoTratado]]:
    fichas = defaultdict(list)
    for l in lancs:
        if not l.descartado:
            fichas[l.id_ficha].append(l)
    return fichas


def _rn010_ids_repetidos(lancs) -> None:
    por_id = defaultdict(list)
    for l in lancs:
        if l.id_lancamento is not None and not any(o.regra == "RN-003" for o in l.ocorrencias):
            por_id[l.id_lancamento].append(l)
    for id_lancamento, registros in por_id.items():
        if len(registros) > 1:
            linhas = ", ".join(str(r.linha) for r in registros)
            for r in registros:
                r.registrar("RN-010", "sinalizado", f"id_lancamento {id_lancamento} usado em registros diferentes "
                                                    f"(linhas {linhas}); mantidos com chave própria",
                            "id_lancamento", str(id_lancamento), None)


def _rn013_com_sem_enc(fichas) -> None:
    for ficha, ls in fichas.items():
        codigos = {l.codigo for l in ls}
        if P.COM in codigos and P.ENC not in codigos:
            for l in ls:
                if l.codigo == P.COM:
                    l.registrar("RN-013", "sinalizado", "Comunicado sem encaminhamento (ENC) registrado")


def _rn014_prioridade(fichas) -> dict[str, str]:
    prioridades = {}
    for ficha, ls in fichas.items():
        contagem = Counter(l.prioridade for l in ls)
        mais_comum = max(contagem.values())
        # Em empate, vale a do primeiro lançamento da ficha.
        predominante = next(l.prioridade for l in sorted(ls, key=lambda x: x.posicao) if contagem[l.prioridade] == mais_comum)
        prioridades[ficha] = predominante
        for l in ls:
            if l.prioridade != predominante:
                l.registrar("RN-014", "sinalizado", f"Prioridade diferente da predominante na ficha ({predominante})",
                            "prioridade", l.prioridade, predominante)
                l.prioridade = predominante
    return prioridades


def _rn015_per(fichas, cad: Cadastro) -> None:
    """As tentativas até o PER são as do percurso da ficha (regra 5; ADR-0023)."""
    for ficha, ls in fichas.items():
        tentativas = percurso(ficha, ls).tentativas
        for per in (l for l in ls if l.codigo == P.PER):
            dias = [t for t in tentativas if t.data <= per.data]
            motivos = []
            if len(dias) < P.TENTATIVAS_PARA_PER:
                motivos.append(f"{len(dias)} de {P.TENTATIVAS_PARA_PER} tentativas exigidas")
            if dias:
                ultimo = dias[-1]
                if not any(cad.colaboradores[q].funcao == P.FUNCAO_LIDER
                           for q in ultimo.buscadores if q in cad.colaboradores):
                    motivos.append(f"a última tentativa ({ultimo.data:%d/%m/%Y}) não foi feita por um líder")
            if motivos:
                per.registrar("RN-015", "sinalizado", "Não localizado registrado antes do previsto: " + "; ".join(motivos))


def _rn016_rec_conforme_repetido(fichas) -> None:
    for ficha, ls in fichas.items():
        recs = sorted((l for l in ls if l.codigo == P.REC and l.resultado == P.CONFORME),
                      key=lambda x: (x.data, x.hora or time.max, x.posicao))
        if len({r.data for r in recs}) > 1:
            primeiro = recs[0]
            for r in recs:
                if r.data != primeiro.data:
                    r.registrar("RN-016", "sinalizado", f"Processo já encontrado em {primeiro.data:%d/%m/%Y} "
                                                        f"(linha {primeiro.linha}); vale o primeiro")


def _rn025_busca_apos_encerramento(fichas) -> None:
    """
    ADR-0023: a busca (RED, REC ou DEV) registrada num dia depois do encerramento da ficha
    (encontrada, última tentativa sem localização ou PER) não conta como tentativa e não
    devolve a ficha para a fila. Ela é sinalizada: o evento continua valendo para a produção
    de quem buscou. Exceção: o REC conforme depois de um encerramento sem localização torna a
    ficha encontrada (regra 7). O encerramento é o de percurso.py, o mesmo das telas.
    """
    for ficha, ls in fichas.items():
        p = percurso(ficha, ls)
        for dia in p.buscas_apos_encerramento:
            antes = p.encerramento_antes_de(dia.data)
            descricao = (f"Busca em {dia.data:%d/%m/%Y}, depois do encerramento da ficha em {antes.data:%d/%m/%Y} "
                         f"({MOTIVOS[antes.motivo]}): não conta como tentativa e não devolve a ficha para a fila")
            if dia.resultado == ACHOU and antes.motivo != POR_ACHADO:
                descricao += "; o REC conforme vale, e a ficha passa a ser encontrada (regra 7)"
            for l in ls:
                if l.data == dia.data and l.codigo in P.ETAPAS_DE_BUSCA:
                    l.registrar("RN-025", "sinalizado", descricao)


def _rn017_funcao(lancs, cad: Cadastro) -> None:
    for l in lancs:
        if l.descartado:
            continue
        colaborador = cad.colaboradores.get(l.responsavel)
        esperada = cad.tipos[l.codigo].responsavel
        if colaborador is None or colaborador.funcao is None or esperada is None:
            continue  # sem a função de quem registrou, ou a esperada, não há o que comparar (ADR-0014)
        if colaborador.funcao == esperada:
            continue
        ausentes = sorted(c.id_colaborador for c in cad.colaboradores.values()
                          if c.funcao == esperada and cad.ausente(c.id_colaborador, l.data))
        if ausentes:
            l.registrar("RN-017", "cobertura", f"Registrado por {colaborador.funcao} cobrindo "
                                               f"{esperada} ausente ({', '.join(ausentes)}) — regra 4 do dicionário")
        else:
            l.registrar("RN-017", "sinalizado", f"Etapa de {esperada} registrada por {colaborador.funcao}, "
                                                f"sem ausência que justifique")


def _rn021_inserir_red_ausente(lancs, cad: Cadastro) -> None:
    """
    ADR-0012: dia de busca com REC ou DEV, mas sem RED, recebe uma RED gerada pelo
    tratamento, com o horário padrão do dicionário e os dados do próprio evento.
    """
    for (ficha, dia), grupo in list(_grupos_ficha_dia(lancs).items()):
        if any(x.codigo == P.RED for x in grupo):
            continue
        eventos = sorted((x for x in grupo if x.codigo in (P.REC, P.DEV)),
                         key=lambda x: (x.hora or time.max, x.posicao))
        if not eventos:
            continue
        base = eventos[0]
        red = LancamentoTratado(
            entrada=None, id_lancamento=None, data=dia, hora=None, id_ficha=ficha,
            prioridade=base.prioridade, codigo=P.RED, responsavel=base.responsavel,
            buscador=base.buscador, area=base.area, resultado="", observacao="",
        )
        inicio, _ = _expediente(red, cad)
        red.hora, red.hora_imputada = _somar_minutos(inicio, P.MINUTOS_RED_APOS_ENTRADA), True
        origem = f"linha {base.linha}" if base.linha else "registro gerado"
        red.registrar("RN-021", "inserido", f"RED ausente no dia de busca ({base.codigo} na {origem}); "
                      f"inserida com o horário padrão (entrada + {P.MINUTOS_RED_APOS_ENTRADA} min) "
                      "e o buscador do próprio evento")
        lancs.append(red)


# ---------------------------------------------------------------------------
# Função principal
# ---------------------------------------------------------------------------
def tratar(entradas: list[LancamentoEntrada], cadastro: Cadastro, periodo: Periodo) -> ResultadoTratamento:
    lancs = [_normalizar(e, cadastro) for e in entradas]            # 1
    _rn003_duplicados_exatos(lancs)                                  # 2
    _rn004_rn005_datas(lancs, periodo)
    _rn018_redundantes(lancs, cadastro)                              # 3
    _rn021_inserir_red_ausente(lancs, cadastro)                      # ADR-0012
    _rn020_horas(lancs, cadastro)                                    # 4
    _rn019_buscador(lancs, cadastro)
    _rn022_area(lancs)
    _rn023_responsavel(lancs, cadastro)
    _rn010_ids_repetidos(lancs)                                      # 5
    fichas = _por_ficha(lancs)
    _rn013_com_sem_enc(fichas)
    prioridades = _rn014_prioridade(fichas)
    _rn015_per(fichas, cadastro)
    _rn016_rec_conforme_repetido(fichas)
    _rn025_busca_apos_encerramento(fichas)                           # ADR-0023
    _rn017_funcao(lancs, cadastro)

    # Fichas que só aparecem em registros descartados também existem (para a chave estrangeira).
    for l in lancs:
        if l.id_ficha and l.id_ficha not in prioridades:
            prioridades[l.id_ficha] = l.prioridade
    return ResultadoTratamento(lancs, prioridades)