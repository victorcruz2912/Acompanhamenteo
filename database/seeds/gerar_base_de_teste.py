"""
gerar_base_de_teste.py: gera a base de teste a partir da base fornecida (ADR-0024).

Uso (na raiz do projeto, com o ambiente virtual ativo):
    python -m database.seeds.gerar_base_de_teste

Grava em database/dados/base-de-teste/ os 4 CSVs, no formato do dicionário de dados, e um
LEIAME.md com o resultado esperado e cada inconsistência plantada. Rodar de novo gera
exatamente os mesmos arquivos: o sorteio usa uma semente fixa.

Como a base é feita:
1. Modelo: da base fornecida vêm os tipos de atividade (copiados como estão), as funções, as
   equipes, as áreas, o horário de trabalho (regra 1) e o formato dos códigos (C01, F00001).
2. Simulação: outra equipe (outros códigos e nomes, um buscador a mais, outras folgas, almoços
   e datas de início, outro líder de férias) trabalha 3 semanas seguindo o fluxo do dicionário:
   o chefe distribui (DIS) até 08:30; o líder redistribui (RED) 30 minutos depois da entrada; o
   buscador acha (REC conforme), traz o processo errado (REC divergente) ou devolve a ficha (DEV)
   30 minutos antes do fim; a ficha achada é encaminhada (ENC) e comunicada (COM); a ficha não
   achada volta para a fila do dia útil seguinte; a 5ª tentativa é de um líder e, sem achar, o
   chefe registra o não localizado (PER). O chefe cobre o líder de férias (regra 4).
3. Erros plantados: inconsistências diferentes das da base fornecida, ao menos uma para cada
   regra de tratamento, anotadas com a linha do arquivo e o tratamento esperado.

O resultado esperado (a situação de cada ficha) vem da própria simulação, sem usar o sistema:
tests/integracao/test_base_de_teste.py compara esse "esperado" com o "obtido" pela importação.

Os nomes das pessoas são fictícios.
"""
import argparse
import csv
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from backend.config import parametros as P
from backend.services.percurso import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA

SEMENTE = 2026
INICIO = date(2026, 5, 4)  # uma segunda-feira; as 3 semanas seguintes não têm feriado nacional
SEMANAS = 3
PASTA_MODELO = P.PASTA_DAS_BASES
PASTA_DESTINO = P.PASTA_DAS_BASES / "base-de-teste"
ARQUIVOS = ("colaboradores.csv", "tipos_atividade.csv", "ausencias.csv", "producao.csv")

# Nomes fictícios: buscadores, depois líderes, depois o chefe.
NOMES = ["Aline Moraes", "Bernardo Lopes", "Cíntia Araújo", "Davi Teixeira", "Érica Matos",
         "Felipe Rocha", "Giovana Pires", "Henrique Dias", "Isabela Cardoso",
         "Juliana Freitas", "Leonardo Barros", "Patrícia Gomes"]
DIAS_DA_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
FOLGAS = [0, 2, 4]                     # segunda, quarta e sexta (na base fornecida: terça e quinta)
ALMOCOS = [11 * 60, 11 * 60 + 30, 12 * 60, 12 * 60 + 30, 13 * 60]

CHANCE_DE_ACHAR = 0.36                 # numa tentativa de buscador
CHANCE_DE_ACHAR_NA_ULTIMA = 0.5        # na 5ª tentativa, a do líder
CHANCE_DE_DIVERGENTE = 0.06
CHANCE_DE_REPASSE = 0.07
CHANCE_DE_URGENTE = 0.2
NOVAS_NO_PRIMEIRO_DIA = 16
NOVAS_POR_DIA = (7, 12)
FICHAS_POR_BUSCADOR = 3
REPASSE = "ficha repassada no meio do dia"            # as mesmas observações da base fornecida
NAO_CORRESPONDE = "processo trazido não corresponde à ficha"


class ErroDeGeracao(Exception):
    """O sorteio não produziu uma situação necessária (mude a semente ou as chances)."""


def _hhmm(minuto: int) -> str:
    return f"{minuto // 60:02d}:{minuto % 60:02d}"


def _minutos(texto: str) -> int:
    hora, minuto = texto.strip().split(":")
    return int(hora) * 60 + int(minuto)


def _ler(arquivo: Path) -> list[dict[str, str]]:
    with arquivo.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _formato(codigos) -> tuple[str, int, int]:
    """Prefixo, número de dígitos e maior número dos códigos do modelo (F00098 -> ("F", 5, 98))."""
    partes = [m for c in codigos if (m := re.fullmatch(r"([A-Za-z]*)(\d+)", c.strip()))]
    prefixo, digitos = Counter((m.group(1), len(m.group(2))) for m in partes).most_common(1)[0][0]
    return prefixo, digitos, max(int(m.group(2)) for m in partes)


# ---------------------------------------------------------------------------
# Estruturas
# ---------------------------------------------------------------------------
@dataclass
class Pessoa:
    id: str
    nome: str
    funcao: str
    equipe: str
    almoco: int
    folga: int | None          # dia da semana (0 = segunda); None = sem folga semanal
    inicio: date
    ferias: set[date] = field(default_factory=set)

    def presente(self, dia: date) -> bool:
        return dia >= self.inicio and dia.weekday() != self.folga and dia not in self.ferias


@dataclass
class Ficha:
    id: str
    area: str
    prioridade: str
    distribuida: date
    tentativas: int = 0
    situacao: str = EM_ABERTO
    encerrada_em: date | None = None


@dataclass(eq=False)  # cada linha é única, comparada pela identidade
class Linha:
    """Uma linha de producao.csv. Os campos guardam o valor VERDADEIRO; `trocas`, o texto plantado."""
    data: date
    minuto: int
    ficha: str
    prioridade: str
    codigo: str
    responsavel: str
    buscador: str = ""
    area: str = ""
    resultado: str = ""
    observacao: str = ""
    trocas: dict[str, str] = field(default_factory=dict)
    id: int = 0
    ordem: int = 0

    def valores(self) -> dict[str, str]:
        valores = {
            "id_lancamento": str(self.id), "data": self.data.isoformat(), "hora": _hhmm(self.minuto),
            "id_ficha": self.ficha, "prioridade": self.prioridade, "codigo_atividade": self.codigo,
            "id_responsavel": self.responsavel, "id_buscador": self.buscador, "area": self.area,
            "resultado_conferencia": self.resultado, "observacao": self.observacao,
        }
        valores.update(self.trocas)
        return valores

    def copia(self, **mudancas) -> "Linha":
        campos = {**self.__dict__, "trocas": dict(self.trocas), **mudancas}
        return Linha(**campos)


@dataclass
class ErroPlantado:
    regra: str                 # a regra de tratamento que deve ser aplicada
    o_que: str                 # o que foi plantado, em linguagem simples
    esperado: list[tuple[Linha, frozenset[tuple[str, str]]]] = field(default_factory=list)
    gerado: tuple[str, date] | None = None   # RN-021: a ficha e o dia da RED que o tratamento insere
    linhas: list[int] = field(default_factory=list)  # preenchidas no fim, com a numeração do arquivo


@dataclass
class BaseGerada:
    inicio: date
    fim: date
    pessoas: list[Pessoa]
    linhas: list[Linha]
    tabelas: dict[str, list[dict[str, str]]]   # nome do arquivo -> linhas (texto), na ordem do arquivo
    colunas: dict[str, list[str]]
    erros: list[ErroPlantado]
    esperado: dict[str, tuple[str, date | None]]       # ficha -> (situação, data do encerramento)
    avisos_esperados: list[str]                        # início de cada aviso das tabelas de apoio
    dias_sem_registro: set[tuple[str, date]]           # pergunta 7: (pessoa, dia) esperados


# ---------------------------------------------------------------------------
# Simulação do fluxo
# ---------------------------------------------------------------------------
class Simulacao:
    def __init__(self, modelo: Path, rng: random.Random, inicio: date, semanas: int) -> None:
        self.rng = rng
        self.inicio, self.fim = inicio, inicio + timedelta(days=7 * semanas - 1)
        self.dias = [inicio + timedelta(days=n) for n in range(7 * semanas)
                     if (inicio + timedelta(days=n)).weekday() in P.DIAS_UTEIS]
        self.colunas: dict[str, list[str]] = {}
        self.tabelas: dict[str, list[dict[str, str]]] = {}
        for nome in ARQUIVOS:
            with (modelo / nome).open(encoding="utf-8-sig", newline="") as f:
                leitor = csv.DictReader(f, delimiter=";")
                self.tabelas[nome] = list(leitor)
                self.colunas[nome] = list(leitor.fieldnames or [])
        tipos = {t["codigo"].strip().upper(): t for t in self.tabelas["tipos_atividade.csv"]}
        self.funcao_esperada = {codigo: t["responsavel"] for codigo, t in tipos.items()}
        self.funcao_chefe = tipos[P.DIS]["responsavel"]
        self.funcao_lider = tipos[P.RED]["responsavel"]
        self._montar_equipe(self.tabelas["colaboradores.csv"], self.tabelas["producao.csv"])
        self.linhas: list[Linha] = []
        self.fichas: dict[str, Ficha] = {}
        self.planos: dict[str, str] = {}        # ficha -> erro plantado durante a simulação
        self.buscas_extras: list[tuple[date, Ficha]] = []
        self.linhas_dos_planos: dict[str, list[Linha]] = {}

    def _montar_equipe(self, colaboradores, producao) -> None:
        modelo = Counter((c["funcao"], c["equipe"]) for c in colaboradores)
        self.entrada = _minutos(Counter(c["horario_inicio"] for c in colaboradores).most_common(1)[0][0])
        self.saida = _minutos(Counter(c["horario_fim"] for c in colaboradores).most_common(1)[0][0])
        self.jornada = Counter(c["jornada_diaria_h"] for c in colaboradores).most_common(1)[0][0]
        self.equipes = sorted({e for (f, e) in modelo if f == P.FUNCAO_BUSCADOR})
        self.areas = sorted({l["area"].strip() for l in producao if l["area"].strip()})
        equipe_do_chefe = next(e for (f, e) in modelo if f == self.funcao_chefe)
        prefixo, digitos, maior = _formato(c["id_colaborador"] for c in colaboradores)
        self.prefixo_ficha, self.digitos_ficha, maior_ficha = _formato(l["id_ficha"] for l in producao)
        self.proxima_ficha = (maior_ficha // 100 + 2) * 100 + 1    # F00098 -> F00301: outra faixa
        numero = (maior // 10 + 1) * 10 + 1                         # C11 -> C21

        def codigo() -> str:
            nonlocal numero
            numero += 1
            return f"{prefixo}{numero - 1:0{digitos}d}"
        self.codigo_inexistente = f"{prefixo}{numero + 60:0{digitos}d}"

        nomes = iter(NOMES + [f"Pessoa {n}" for n in range(1, 50)])
        anos = iter([2019, 2021, 2022, 2023, 2024, 2025, 2020, 2024, 2023, 2017, 2018, 2015])
        self.pessoas: list[Pessoa] = []
        semana_2 = self.dias[5]
        for i, equipe in enumerate(self.equipes):
            for _ in range(modelo[(P.FUNCAO_BUSCADOR, equipe)] + (1 if i == 0 else 0)):  # um buscador a mais
                n = len(self.pessoas)
                inicio = date(next(anos, 2022), 1 + (n * 5) % 12, 1 + (n * 7) % 27)
                self.pessoas.append(Pessoa(codigo(), next(nomes), P.FUNCAO_BUSCADOR, equipe,
                                           ALMOCOS[n % len(ALMOCOS)], FOLGAS[n % len(FOLGAS)], inicio))
        self.buscadores = list(self.pessoas)
        self.novato = self.buscadores[-1]                    # entra na quarta-feira da semana 2
        self.novato.inicio = semana_2 + timedelta(days=2)
        self.lideres = {}
        for equipe in self.equipes:
            lider = Pessoa(codigo(), next(nomes), self.funcao_lider, equipe, 13 * 60, None,
                           date(next(anos, 2018), 3, 9))
            self.pessoas.append(lider)
            self.lideres[equipe] = lider
        self.chefe = Pessoa(codigo(), next(nomes), self.funcao_chefe, equipe_do_chefe, 12 * 60, None,
                            date(next(anos, 2015), 2, 2))
        self.pessoas.append(self.chefe)
        # Férias: o líder da primeira equipe (quinta e sexta da semana 2 e segunda da semana 3; o chefe
        # o cobre) e um buscador da última equipe (a semana 3 inteira).
        self.lider_de_ferias = self.lideres[self.equipes[0]]
        self.lider_de_ferias.ferias = {self.dias[8], self.dias[9], self.dias[10]}
        self.buscador_de_ferias = next(b for b in self.buscadores if b.equipe == self.equipes[-1])
        self.buscador_de_ferias.ferias = set(self.dias[10:15])

    # --- Pessoas do dia ------------------------------------------------------------
    def responsavel_por(self, buscador: Pessoa, dia: date) -> Pessoa:
        """Quem registra as etapas do buscador: o líder da equipe dele ou, na ausência, o chefe."""
        lider = self.lideres.get(buscador.equipe)
        return lider if lider and lider.presente(dia) else self.chefe

    def lider_para(self, area: str, dia: date) -> Pessoa:
        """A 5ª tentativa é de um líder (regra 4): o da equipe da área ou, se ausente, o outro."""
        preferido = self.lideres[self.equipes[self.areas.index(area) % len(self.equipes)]]
        presentes = [l for l in self.lideres.values() if l.presente(dia)]
        if preferido.presente(dia):
            return preferido
        if not presentes:
            raise ErroDeGeracao(f"Nenhum líder presente em {dia} para a 5ª tentativa.")
        return presentes[0]

    def buscador_para(self, area: str, dia: date, carga: Counter, limite: int) -> Pessoa:
        """O buscador presente com menos fichas no dia; no empate, o da equipe da área (regra 3)."""
        equipe = self.equipes[self.areas.index(area) % len(self.equipes)]
        if not any(b.presente(dia) for b in self.buscadores):
            raise ErroDeGeracao(f"Nenhum buscador presente em {dia}.")
        livres = [b for b in self.buscadores if b.presente(dia) and carga[b.id] < limite]
        if not livres:
            return self.buscador_para(area, dia, carga, limite + 1)
        menor = min(carga[b.id] for b in livres)
        preferidos = [b for b in livres if carga[b.id] == menor and b.equipe == equipe]
        return self.rng.choice(preferidos or [b for b in livres if carga[b.id] == menor])

    # --- Registros ------------------------------------------------------------------
    def registrar(self, dia: date, minuto: int, ficha: Ficha, codigo: str, responsavel: Pessoa,
                  buscador: Pessoa | None = None, **outros) -> Linha:
        linha = Linha(dia, minuto, ficha.id, ficha.prioridade, codigo, responsavel.id,
                      buscador.id if buscador else "", ficha.area, ordem=len(self.linhas), **outros)
        self.linhas.append(linha)
        return linha

    def minuto_da_entrega(self, buscador: Pessoa, inicio: int) -> int:
        """Hora do REC: depois do início da busca, até 16:15, fora do almoço do buscador."""
        opcoes = [m for m in range(inicio + 25, self.saida - 45)
                  if not buscador.almoco <= m < buscador.almoco + P.MINUTOS_DE_ALMOCO]
        return self.rng.choice(opcoes)

    # --- O dia --------------------------------------------------------------------------
    def simular(self) -> None:
        for dia in self.dias:
            self.distribuir(dia)
            self.buscas_depois_do_encerramento(dia)
            fila = sorted((f for f in self.fichas.values() if f.situacao == EM_ABERTO),
                          key=lambda f: (f.prioridade != P.PRIORIDADE_URGENTE, f.distribuida, f.id))
            carga: Counter = Counter()
            do_dia = []
            for ficha in fila:
                if ficha.tentativas + 1 == P.TENTATIVAS_PARA_PER:
                    quem = self.lider_para(ficha.area, dia)
                    responsavel = quem
                else:
                    quem = self.buscador_para(ficha.area, dia, carga, FICHAS_POR_BUSCADOR)
                    responsavel = self.responsavel_por(quem, dia)
                carga[quem.id] += 1
                do_dia.append((ficha, quem, responsavel))
            for ficha, quem, responsavel in do_dia:
                self.buscar(dia, ficha, quem, responsavel, carga)

    def distribuir(self, dia: date) -> None:
        quantas = NOVAS_NO_PRIMEIRO_DIA if dia == self.dias[0] else self.rng.randint(*NOVAS_POR_DIA)
        novas = []
        for _ in range(quantas):
            numero = f"{self.prefixo_ficha}{self.proxima_ficha:0{self.digitos_ficha}d}"
            self.proxima_ficha += 1
            prioridade = P.PRIORIDADE_URGENTE if self.rng.random() < CHANCE_DE_URGENTE else "NORMAL"
            novas.append(Ficha(numero, self.rng.choice(self.areas), prioridade, dia))
        minutos = sorted(self.rng.randint(self.entrada, self.entrada + 29) for _ in novas)
        for ficha, minuto in zip(sorted(novas, key=lambda f: f.prioridade != P.PRIORIDADE_URGENTE), minutos):
            self.fichas[ficha.id] = ficha
            self.registrar(dia, minuto, ficha, P.DIS, self.chefe)

    def buscar(self, dia: date, ficha: Ficha, quem: Pessoa, responsavel: Pessoa, carga: Counter) -> None:
        ficha.tentativas += 1
        ultima = ficha.tentativas == P.TENTATIVAS_PARA_PER
        inicio = self.entrada + P.MINUTOS_RED_APOS_ENTRADA
        self.registrar(dia, inicio, ficha, P.RED, responsavel, quem)
        if not ultima and self.rng.random() < CHANCE_DE_REPASSE:
            outros = [b for b in self.buscadores if b.presente(dia) and b is not quem]
            if outros:
                outro = min(outros, key=lambda b: (carga[b.id], b.id))
                inicio = self.rng.randint(10 * 60, 14 * 60 + 30)
                self.registrar(dia, inicio, ficha, P.RED, responsavel, outro, observacao=REPASSE)
                carga[outro.id] += 1
                quem = outro
        sorte = self.rng.random()
        if sorte < (CHANCE_DE_ACHAR_NA_ULTIMA if ultima else CHANCE_DE_ACHAR):
            entrega = self.minuto_da_entrega(quem, inicio)
            self.registrar(dia, entrega, ficha, P.REC, responsavel, quem, resultado=P.CONFORME)
            urgente = ficha.prioridade == P.PRIORIDADE_URGENTE   # ENC logo após a conferência
            enc = entrega + self.rng.randint(5, 15) if urgente else self.rng.randint(self.saida - 30, self.saida - 10)
            self.registrar(dia, enc, ficha, P.ENC, responsavel)
            self.registrar(dia, enc + self.rng.randint(2, 9), ficha, P.COM, self.chefe)
            ficha.situacao, ficha.encerrada_em = ENCONTRADA, dia
            return
        if not ultima and sorte < CHANCE_DE_ACHAR + CHANCE_DE_DIVERGENTE:
            entrega = self.minuto_da_entrega(quem, inicio)
            self.registrar(dia, entrega, ficha, P.REC, responsavel, quem, resultado=P.DIVERGENTE,
                           observacao=NAO_CORRESPONDE)
            return
        self.registrar(dia, self.saida - P.MINUTOS_DEV_ANTES_DO_FIM, ficha, P.DEV, responsavel, quem)
        if ultima:
            self.encerrar_sem_achar(dia, ficha)
        elif ficha.tentativas == 3 and dia >= self.dias[5] and "per_antecipado" not in self.planos.values():
            # Erro plantado (RN-015): o chefe registra o não localizado na 3ª tentativa.
            self.planos[ficha.id] = "per_antecipado"
            per = self.registrar(dia, self.saida - 15, ficha, P.PER, self.chefe)
            self.linhas_dos_planos[ficha.id] = [per]
            ficha.situacao, ficha.encerrada_em = NAO_LOCALIZADA, dia

    def encerrar_sem_achar(self, dia: date, ficha: Ficha) -> None:
        """5ª tentativa sem achar: a ficha é encerrada (ADR-0023). Em geral, o chefe registra o PER."""
        ficha.situacao, ficha.encerrada_em = NAO_LOCALIZADA, dia
        planos = set(self.planos.values())
        tem_dia_seguinte = dia < self.dias[-2]
        if "sem_per_buscada_depois" not in planos and tem_dia_seguinte:
            # Erro plantado: falta o PER, e um buscador procura a ficha encerrada no dia seguinte (RN-025).
            self.planos[ficha.id] = "sem_per_buscada_depois"
            self.buscas_extras.append((self.dias[self.dias.index(dia) + 1], ficha))
        elif "sem_per" not in planos and tem_dia_seguinte:
            self.planos[ficha.id] = "sem_per"          # Erro plantado: falta o PER (alerta da ADR-0023).
            self.linhas_dos_planos[ficha.id] = [self.linhas[-1]]   # a DEV da 5ª tentativa
        else:
            self.registrar(dia, self.rng.randint(self.saida - 25, self.saida - 5), ficha, P.PER, self.chefe)

    def buscas_depois_do_encerramento(self, dia: date) -> None:
        for quando, ficha in self.buscas_extras:
            if quando != dia:
                continue
            quem = next(b for b in self.buscadores if b.presente(dia) and self.responsavel_por(b, dia) is not self.chefe)
            responsavel = self.responsavel_por(quem, dia)
            red = self.registrar(dia, self.entrada + P.MINUTOS_RED_APOS_ENTRADA, ficha, P.RED, responsavel, quem)
            dev = self.registrar(dia, self.saida - P.MINUTOS_DEV_ANTES_DO_FIM, ficha, P.DEV, responsavel, quem)
            self.linhas_dos_planos[ficha.id] = [red, dev]


# ---------------------------------------------------------------------------
# Erros plantados
# ---------------------------------------------------------------------------
class Plantador:
    def __init__(self, sim: Simulacao, evitar: set[tuple[str, date]]) -> None:
        self.sim, self.rng = sim, sim.rng
        self.linhas = sim.linhas
        self.usadas: set[str] = set(sim.planos)
        self.evitar = evitar                      # (pessoa, dia) da folga com a data errada
        self.funcao = {p.id: p.funcao for p in sim.pessoas}
        self.erros: list[ErroPlantado] = []
        self.copias_exatas: list[tuple[Linha, Linha]] = []   # (original, cópia)
        self.id_repetido: tuple[Linha, Linha] | None = None

    # --- Apoio ------------------------------------------------------------------------
    def _do_dia(self, linha: Linha) -> list[Linha]:
        return [l for l in self.linhas if l.ficha == linha.ficha and l.data == linha.data]

    def _uma_red(self, linha: Linha) -> bool:
        return sum(l.codigo == P.RED for l in self._do_dia(linha)) == 1

    def _lider_ausente(self, dia: date) -> bool:
        return any(not l.presente(dia) for l in self.sim.lideres.values())

    def cobertura(self, linha: Linha) -> bool:
        """O chefe registrando uma etapa do líder ausente (RN-017, situação válida)."""
        return self.funcao.get(linha.responsavel) != self.sim.funcao_esperada.get(linha.codigo)

    def escolher(self, condicao, o_que: str, aceita_cobertura: bool = False) -> Linha:
        """Uma linha ao acaso entre as que cumprem a condição, de uma ficha ainda sem erro plantado."""
        candidatas = [l for l in self.linhas if l.ficha not in self.usadas and not l.trocas
                      and (aceita_cobertura or not self.cobertura(l)) and condicao(l)]
        if not candidatas:
            raise ErroDeGeracao(f"Nenhuma linha para plantar: {o_que}")
        linha = self.rng.choice(candidatas)
        self.usadas.add(linha.ficha)
        return linha

    def plantar(self, regra: str, o_que: str, *esperado: tuple[Linha, set], gerado=None) -> None:
        self.erros.append(ErroPlantado(regra, o_que, [(l, frozenset(e)) for l, e in esperado], gerado))

    def inserir(self, linha: Linha) -> Linha:
        linha.ordem = len(self.linhas) + 10_000  # depois das originais do mesmo minuto
        self.linhas.append(linha)
        return linha

    # --- Os erros -------------------------------------------------------------------------
    def plantar_todos(self) -> None:
        sim, s = self.sim, self.sim
        conforme = lambda l: l.codigo == P.REC and l.resultado == P.CONFORME  # noqa: E731

        # Planos da simulação: PER antecipado, PER que falta e busca depois do encerramento.
        for ficha, plano in sim.planos.items():
            if plano == "per_antecipado":
                self.plantar("RN-015", f"PER da ficha {ficha} registrado na 3ª tentativa (o fluxo pede 5, "
                             "e a última de um líder)", (sim.linhas_dos_planos[ficha][0], {("RN-015", "sinalizado")}))
            elif plano == "sem_per_buscada_depois":
                red, dev = sim.linhas_dos_planos[ficha]
                self.plantar("RN-025", f"Ficha {ficha} não achada na 5ª tentativa, sem o PER, e buscada de novo "
                             "no dia útil seguinte", (red, {("RN-025", "sinalizado")}), (dev, {("RN-025", "sinalizado")}))
            elif plano == "sem_per":
                self.plantar("ADR-0023", f"Ficha {ficha} não achada na 5ª tentativa e sem o PER: o sistema a "
                             "encerra e avisa que falta o registro", (sim.linhas_dos_planos[ficha][0], set()))

        # Formato.
        l = self.escolher(lambda l: l.codigo == P.RED and not l.observacao, "código em minúsculas")
        l.trocas["codigo_atividade"] = " red"
        self.plantar("RN-001", "Código \" red\" (espaço e minúsculas) numa RED", (l, {("RN-001", "corrigido")}))
        l = self.escolher(lambda l: l.codigo == P.ENC, "código misto")
        l.trocas["codigo_atividade"] = "Enc "
        self.plantar("RN-001", "Código \"Enc \" num encaminhamento", (l, {("RN-001", "corrigido")}))
        l = self.escolher(lambda l: conforme(l), "data dd/mm/aaaa no REC")
        l.trocas["data"] = f"{l.data:%d/%m/%Y}"
        self.plantar("RN-002", "Data dd/mm/aaaa num REC conforme", (l, {("RN-002", "corrigido")}))
        l = self.escolher(lambda l: l.codigo == P.DIS, "data dd/mm/aaaa na DIS")
        l.trocas["data"] = f"{l.data:%d/%m/%Y}"
        self.plantar("RN-002", "Data dd/mm/aaaa numa distribuição", (l, {("RN-002", "corrigido")}))

        # Campos essenciais ilegíveis (linhas a mais, que o tratamento descarta).
        for codigo, campo, texto, o_que in ((P.DEV, "id_ficha", "", "DEV sem o número da ficha"),
                                            (P.ENC, "data", "32/05/2026", "ENC com a data 32/05/2026"),
                                            (P.RED, "codigo_atividade", "RDX", "Código RDX, que não existe")):
            base = self.escolher(lambda l, c=codigo: l.codigo == c, o_que)
            extra = self.inserir(base.copia(trocas={campo: texto}))
            self.plantar("RN-024", o_que, (extra, {("RN-024", "descartado")}))

        # Cópias exatas (na numeração, a cópia entra logo depois da original, com o mesmo id).
        for codigo, o_que in ((P.COM, "Comunicado copiado (linha idêntica)"), (P.DEV, "Devolução copiada (linha idêntica)")):
            base = self.escolher(lambda l, c=codigo: l.codigo == c, o_que)
            copia = base.copia()
            self.copias_exatas.append((base, copia))
            self.plantar("RN-003", o_que, (copia, {("RN-003", "descartado")}))

        # Datas fora do período e no fim de semana.
        base = self.escolher(lambda l: l.codigo == P.DEV, "DEV depois do período")
        extra = self.inserir(base.copia(data=s.fim + timedelta(days=10)))
        self.plantar("RN-004", f"DEV repetida em {extra.data:%d/%m/%Y}, depois do período", (extra, {("RN-004", "descartado")}))
        base = self.escolher(lambda l: l.codigo == P.RED and not l.observacao, "RED antes do período")
        extra = self.inserir(base.copia(data=s.inicio - timedelta(days=4)))
        self.plantar("RN-004", f"RED repetida em {extra.data:%d/%m/%Y}, antes do período", (extra, {("RN-004", "descartado")}))
        base = self.escolher(lambda l: conforme(l), "REC no sábado")
        extra = self.inserir(base.copia(data=base.data + timedelta(days=5 - base.data.weekday())))
        self.plantar("RN-005", f"REC conforme repetido no sábado {extra.data:%d/%m/%Y}", (extra, {("RN-005", "descartado")}))

        # Etapas repetidas.
        base = self.escolher(lambda l: l.codigo == P.DEV, "DEV repetida no dia")
        extra = self.inserir(base.copia(minuto=base.minuto + 4))
        self.plantar("RN-018", "DEV registrada de novo 4 minutos depois", (extra, {("RN-018", "descartado")}))
        base = self.escolher(lambda l: l.codigo == P.COM and l.data < s.dias[-1], "COM repetido")
        extra = self.inserir(base.copia(data=s.dias[s.dias.index(base.data) + 1], minuto=9 * 60))
        self.plantar("RN-018", "Comunicado registrado de novo no dia útil seguinte", (extra, {("RN-018", "descartado")}))

        # Horas.
        l = self.escolher(lambda l: l.codigo == P.DEV, "DEV sem hora")
        l.trocas["hora"] = ""
        self.plantar("RN-020", "DEV sem hora", (l, {("RN-020", "imputado")}))
        l = self.escolher(lambda l: conforme(l) and self._uma_red(l), "REC fora do expediente")
        l.trocas["hora"] = "18:20"
        self.plantar("RN-020", "REC conforme às 18:20, depois do expediente", (l, {("RN-020", "sinalizado")}))
        l = self.escolher(lambda l: l.codigo == P.REC and l.resultado == P.DIVERGENTE and self._uma_red(l)
                         , "REC antes da RED")
        l.trocas["hora"] = _hhmm(s.entrada + 15)
        self.plantar("RN-020", f"REC divergente às {_hhmm(s.entrada + 15)}, antes da RED do dia",
                     (l, {("RN-020", "sinalizado")}))

        # Buscador.
        l = self.escolher(lambda l: conforme(l) and self._uma_red(l), "buscador inexistente")
        l.trocas["id_buscador"] = s.codigo_inexistente
        self.plantar("RN-019", f"REC conforme com o buscador {s.codigo_inexistente}, que não existe no cadastro",
                     (l, {("RN-019", "inferido")}))

        def de_folga(l: Linha) -> Pessoa | None:
            return next((b for b in s.buscadores if b.id != l.buscador and b.inicio <= l.data
                         and l.data.weekday() == b.folga and l.data not in b.ferias
                         and (b.id, l.data) not in self.evitar), None)
        l = self.escolher(lambda l: l.codigo == P.DEV and self._uma_red(l) and de_folga(l), "buscador de folga")
        ausente = de_folga(l)
        l.trocas["id_buscador"] = ausente.id
        self.plantar("RN-019", f"DEV com o buscador {ausente.id}, que estava de folga", (l, {("RN-019", "inferido")}))
        l = self.escolher(lambda l: l.codigo == P.DEV and self._uma_red(l) and l.data < s.novato.inicio
                          and l.buscador != s.novato.id, "buscador que ainda não tinha entrado")
        l.trocas["id_buscador"] = s.novato.id
        self.plantar("RN-019", f"DEV com o buscador {s.novato.id}, antes da data de início dele",
                     (l, {("RN-019", "inferido")}))

        # Área e responsável.
        l = self.escolher(lambda l: conforme(l), "área diferente")
        l.trocas["area"] = next(a for a in s.areas if a != l.area)
        self.plantar("RN-022", "REC conforme numa área diferente da RED do dia", (l, {("RN-022", "sinalizado")}))
        lider = s.lider_de_ferias
        l = self.escolher(lambda l: l.codigo == P.ENC and l.responsavel == s.chefe.id and not lider.presente(l.data),
                          "responsável de férias", aceita_cobertura=True)
        l.trocas["id_responsavel"] = lider.id
        self.plantar("RN-023", f"ENC registrado por {lider.id}, que estava de férias", (l, {("RN-023", "sinalizado")}))
        l = self.escolher(lambda l: l.codigo == P.COM, "responsável inexistente")
        l.trocas["id_responsavel"] = s.codigo_inexistente
        self.plantar("RN-023", f"COM registrado por {s.codigo_inexistente}, que não existe no cadastro",
                     (l, {("RN-023", "sinalizado")}))
        l = self.escolher(lambda l: l.codigo == P.DEV and not self._lider_ausente(l.data), "função errada")
        colega = next(b for b in s.buscadores if b.id != l.buscador and b.presente(l.data))
        l.trocas["id_responsavel"] = colega.id
        self.plantar("RN-017", f"DEV registrada pelo buscador {colega.id}, e não por um líder, sem ausência que "
                     "justifique", (l, {("RN-017", "sinalizado")}))

        # Fluxo.
        com = self.escolher(lambda l: l.codigo == P.COM and l.prioridade != P.PRIORIDADE_URGENTE, "COM sem ENC")
        enc = next(l for l in self.linhas if l.ficha == com.ficha and l.codigo == P.ENC)
        self.linhas.remove(enc)
        self.plantar("RN-013", f"ENC da ficha {com.ficha} apagado: o comunicado fica sem encaminhamento",
                     (com, {("RN-013", "sinalizado")}))
        l = self.escolher(lambda l: l.codigo == P.RED and l.prioridade != P.PRIORIDADE_URGENTE
                          and sum(x.ficha == l.ficha for x in self.linhas) >= 4, "prioridade diferente")
        l.trocas["prioridade"] = P.PRIORIDADE_URGENTE
        self.plantar("RN-014", f"Uma RED da ficha {l.ficha} marcada como URGENTE; as outras linhas dizem NORMAL",
                     (l, {("RN-014", "sinalizado")}))

        def seguinte(dia: date) -> date | None:
            i = s.dias.index(dia)
            return s.dias[i + 1] if i + 1 < len(s.dias) else None
        rec = self.escolher(lambda l: conforme(l) and seguinte(l.data), "REC conforme repetido")
        dia = seguinte(rec.data)
        quem = next(b for b in s.buscadores if b.presente(dia) and s.responsavel_por(b, dia) is not s.chefe)
        ficha = s.fichas[rec.ficha]
        responsavel = s.responsavel_por(quem, dia)
        red2 = self.inserir(Linha(dia, s.entrada + 30, ficha.id, ficha.prioridade, P.RED, responsavel.id, quem.id, ficha.area))
        rec2 = self.inserir(Linha(dia, 10 * 60 + 10, ficha.id, ficha.prioridade, P.REC, responsavel.id, quem.id,
                                  ficha.area, resultado=P.CONFORME))
        self.plantar("RN-016", f"Ficha {ficha.id}, já encontrada, buscada e encontrada de novo no dia útil seguinte",
                     (red2, {("RN-025", "sinalizado")}), (rec2, {("RN-016", "sinalizado"), ("RN-025", "sinalizado")}))

        def so_dev(l: Linha) -> bool:
            return {x.codigo for x in self._do_dia(l)} == {P.RED, P.DEV} and self._uma_red(l)
        red = self.escolher(lambda l: l.codigo == P.RED and so_dev(l), "RED apagada")
        dev = next(l for l in self._do_dia(red) if l.codigo == P.DEV)
        self.linhas.remove(red)
        self.plantar("RN-021", f"RED da ficha {red.ficha} em {red.data:%d/%m/%Y} apagada: o dia fica só com a DEV",
                     (dev, set()), gerado=(red.ficha, red.data))

        # Identificador repetido (na numeração).
        a = self.escolher(lambda l: l.codigo == P.RED, "id repetido (1)")
        b = self.escolher(lambda l: l.codigo == P.ENC, "id repetido (2)")
        self.id_repetido = (a, b)
        self.plantar("RN-010", "Dois registros diferentes com o mesmo id_lancamento",
                     (a, {("RN-010", "sinalizado")}), (b, {("RN-010", "sinalizado")}))

    def numerar(self) -> list[Linha]:
        """Ordena por data e hora, numera (como na base fornecida) e aplica o que depende do número."""
        ordem = sorted(self.linhas, key=lambda l: (l.data, l.minuto, l.ordem))
        for numero, linha in enumerate(ordem, start=1):
            linha.id = numero
        a, b = self.id_repetido
        b.trocas["id_lancamento"] = str(a.id)
        for original, copia in self.copias_exatas:
            copia.id, copia.trocas = original.id, dict(original.trocas)
            ordem.insert(ordem.index(original) + 1, copia)
        return ordem


# ---------------------------------------------------------------------------
# Tabelas de apoio
# ---------------------------------------------------------------------------
def _colaboradores(sim: Simulacao) -> tuple[list[dict[str, str]], list[str]]:
    linhas = []
    for p in sim.pessoas:
        linhas.append({
            "id_colaborador": p.id, "nome": p.nome, "funcao": p.funcao, "equipe": p.equipe,
            "horario_inicio": _hhmm(sim.entrada), "horario_fim": _hhmm(sim.saida), "inicio_almoco": _hhmm(p.almoco),
            "jornada_diaria_h": sim.jornada,
            "folga_semanal": DIAS_DA_SEMANA[p.folga] if p.folga is not None else "nenhuma",
            "data_inicio": p.inicio.isoformat(),
        })
    # Erro plantado: a jornada de um buscador escrita como "8h" (o campo fica vazio, com aviso).
    alvo = next(i for i, p in enumerate(sim.pessoas) if p.funcao == P.FUNCAO_BUSCADOR and p.equipe == sim.equipes[-1]
                and p is not sim.buscador_de_ferias)
    linhas[alvo]["jornada_diaria_h"] = f"{sim.jornada}h"
    return linhas, [f"colaboradores.csv, linha {alvo + 2}: jornada_diaria_h desconsiderado(s)"]


def _ausencias(sim: Simulacao) -> tuple[list[dict[str, str]], list[str], set[tuple[str, date]]]:
    linhas = []
    for dia in sim.dias:
        for p in sim.pessoas:
            if dia < p.inicio:
                continue
            if dia in p.ferias:
                linhas.append({"id_colaborador": p.id, "data": dia.isoformat(), "tipo": "ferias"})
            elif dia.weekday() == p.folga:
                linhas.append({"id_colaborador": p.id, "data": dia.isoformat(), "tipo": "folga"})
    avisos = []
    # Erros plantados: uma folga com a data em dd/mm/aaaa (a linha é ignorada, e a pessoa aparece
    # como "dia útil sem lançamento e sem ausência"), uma folga repetida e uma pessoa que não existe.
    folgas = [i for i, a in enumerate(linhas) if a["tipo"] == "folga"]
    errada = linhas[folgas[len(folgas) // 3]]
    dia_errado = date.fromisoformat(errada["data"])
    errada["data"] = f"{dia_errado:%d/%m/%Y}"
    avisos.append(f"ausencias.csv, linha {linhas.index(errada) + 2}: ignorada")
    repetida = dict(linhas[folgas[2 * len(folgas) // 3]])
    linhas.append(repetida)
    avisos.append(f"ausencias.csv: {repetida['id_colaborador']} em {repetida['data']} repetida")
    linhas.append({"id_colaborador": sim.codigo_inexistente, "data": sim.dias[3].isoformat(), "tipo": "folga"})
    avisos.append(f"ausencias.csv: {sim.codigo_inexistente} em {sim.dias[3].isoformat()} não existe no cadastro")
    return linhas, avisos, {(errada["id_colaborador"], dia_errado)}


# ---------------------------------------------------------------------------
# Gerar, escrever e documentar
# ---------------------------------------------------------------------------
def gerar(modelo: Path = PASTA_MODELO, semente: int = SEMENTE, inicio: date = INICIO,
          semanas: int = SEMANAS) -> BaseGerada:
    """Monta a base de teste em memória (o teste de integração usa esta mesma função)."""
    sim = Simulacao(modelo, random.Random(semente), inicio, semanas)
    sim.simular()
    faltando = {"per_antecipado", "sem_per_buscada_depois", "sem_per"} - set(sim.planos.values())
    if faltando:
        raise ErroDeGeracao(f"A simulação não produziu: {', '.join(sorted(faltando))}")
    ausencias, avisos_a, sem_registro = _ausencias(sim)
    plantador = Plantador(sim, sem_registro)
    plantador.plantar_todos()
    ordem = plantador.numerar()
    posicao = {id(l): n for n, l in enumerate(ordem, start=2)}  # linha 1 = cabeçalho
    for erro in plantador.erros:
        erro.linhas = sorted(posicao[id(l)] for l, _ in erro.esperado)

    colaboradores, avisos_c = _colaboradores(sim)
    tabelas = {
        "colaboradores.csv": colaboradores,
        "tipos_atividade.csv": sim.tabelas["tipos_atividade.csv"],
        "ausencias.csv": ausencias,
        "producao.csv": [l.valores() for l in ordem],
    }
    esperado = {f.id: (f.situacao, f.encerrada_em) for f in sim.fichas.values()}
    return BaseGerada(sim.inicio, sim.fim, sim.pessoas, ordem, tabelas, sim.colunas, plantador.erros, esperado,
                      avisos_c + avisos_a, sem_registro)


def escrever(base: BaseGerada, destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    for nome in ARQUIVOS:
        # Mesmo formato da base fornecida: UTF-8 com BOM, ";" e quebra de linha do Windows.
        with (destino / nome).open("w", encoding="utf-8-sig", newline="") as f:
            escritor = csv.DictWriter(f, fieldnames=base.colunas[nome], delimiter=";", lineterminator="\r\n")
            escritor.writeheader()
            escritor.writerows(base.tabelas[nome])
    (destino / "LEIAME.md").write_text(leiame(base), encoding="utf-8", newline="\n")


def leiame(base: BaseGerada) -> str:
    situacoes = Counter(s for s, _ in base.esperado.values())
    funcoes = Counter(p.funcao for p in base.pessoas)
    def regras(e: ErroPlantado) -> str:
        todas = sorted({regra for _, esperado in e.esperado for regra, _ in esperado} | {e.regra})
        return " e ".join(todas) if e.regra.startswith("RN-") else "nenhuma (alerta da ADR-0023)"
    linhas_erros = "\n".join(f"| {', '.join(map(str, e.linhas))} | {regras(e)} | {e.o_que} |"
                              for e in sorted(base.erros, key=lambda e: (not e.regra.startswith("RN-"), e.regra, e.linhas)))
    avisos = "\n".join(f"- {a}" for a in base.avisos_esperados)
    sem_registro = "; ".join(f"{p} em {d:%d/%m/%Y}" for p, d in sorted(base.dias_sem_registro))
    return f"""# Base de teste

Gerada a partir da base fornecida, com outros valores e outras inconsistências, para testar o sistema
com uma segunda base. Mesmo formato do dicionário de dados (os 4 CSVs).

Como gerar de novo (o resultado é sempre o mesmo, porque o sorteio usa uma semente fixa):

```powershell
python -m database.seeds.gerar_base_de_teste
```

Como usar: na tela **Bases**, o Gestor clica em "Usar esta base"; ou, no terminal,
`python -m database.seeds.importar --pasta database/dados/base-de-teste`. Os detalhes estão na
[ADR-0024](../../../docs/adr/0024-bases-e-qualidade-dos-dados-na-tela.md).

## O que muda em relação à base fornecida

| Item | Base de teste |
|---|---|
| Período | {base.inicio:%d/%m/%Y} a {base.fim:%d/%m/%Y} ({(base.fim - base.inicio).days // 7 + 1} semanas) |
| Equipe | {len(base.pessoas)} pessoas: {funcoes[P.FUNCAO_BUSCADOR]} buscadores, {len(base.pessoas) - funcoes[P.FUNCAO_BUSCADOR] - 1} líderes e 1 chefe (outros códigos e nomes fictícios) |
| Folgas | segunda, quarta ou sexta |
| Férias | um líder por 3 dias (o chefe cobre) e um buscador na última semana |
| Entrada no meio do período | um buscador começa na quarta-feira da semana 2 |
| Lançamentos | {len(base.tabelas['producao.csv'])} linhas em `producao.csv` |

## Resultado esperado (calculado pela simulação, sem usar o sistema)

| Fichas | Quantidade |
|---|---|
| Total | {len(base.esperado)} |
| Encontradas | {situacoes[ENCONTRADA]} |
| Não encontradas (encerradas sem localização) | {situacoes[NAO_LOCALIZADA]} |
| Em aberto no fim do período | {situacoes[EM_ABERTO]} |

Dia útil sem lançamento e sem ausência (pergunta 7): {sem_registro}, por causa da folga com a data
em outro formato (abaixo).

## Inconsistências plantadas em `producao.csv`

| Linha(s) | Regra | O que foi plantado |
|---|---|---|
{linhas_erros}

## Avisos esperados nas tabelas de apoio

{avisos}

O teste `tests/integracao/test_base_de_teste.py` confere, linha a linha, que a importação aplica
exatamente essas regras e chega à mesma situação de cada ficha.
"""


def main() -> int:
    argumentos = argparse.ArgumentParser(description="Gera a base de teste a partir da base fornecida.")
    argumentos.add_argument("--modelo", type=Path, default=PASTA_MODELO, help="pasta da base usada como modelo")
    argumentos.add_argument("--destino", type=Path, default=PASTA_DESTINO, help="pasta onde gravar a base de teste")
    argumentos.add_argument("--semente", type=int, default=SEMENTE, help="semente do sorteio")
    args = argumentos.parse_args()
    try:
        base = gerar(args.modelo, args.semente)
    except ErroDeGeracao as erro:
        print(f"ERRO: {erro}")
        return 1
    escrever(base, args.destino)
    situacoes = Counter(s for s, _ in base.esperado.values())
    print(f"Base de teste gravada em {args.destino}")
    print(f"Período: {base.inicio:%d/%m/%Y} a {base.fim:%d/%m/%Y} | lançamentos: {len(base.linhas)} | "
          f"fichas: {len(base.esperado)} ({dict(situacoes)}) | erros plantados: {len(base.erros)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
