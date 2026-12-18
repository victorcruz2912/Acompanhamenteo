"""
relatorios.py: o conteúdo de cada seção do relatório (ADR-0019). Sem Flask e sem banco.

Não calcula nenhum indicador: recebe os resultados prontos (indicadores.py e
disparidade.py) e decide COMO apresentá-los: o resumo do topo, os gráficos e as tabelas.
Uma mesma Tabela serve à tela, ao CSV e à impressão: os três mostram os mesmos números.

Estruturas:
- Secao: um assunto que a pessoa pode marcar no gerador de relatório (título, explicação
  do cálculo, permissão e filtros que usa);
- Relatorio: o que a seção mostra (resumo, gráficos, tabelas, avisos);
- Tabela e Coluna: os dados e como cada coluna é escrita (número, data, percentual...);
- Grafico: barras simples, empilhadas, agrupadas ou da razão (pontos de atenção).

A tela fala de ASSUNTOS, não das perguntas do desafio. A relação assunto -> pergunta fica
no campo `perguntas` (só para a documentação e os testes; não aparece na tela).
"""
from dataclasses import dataclass, field

from backend.config import parametros as P
from backend.services import formatacao as F
from backend.services.acesso import VER_DISPARIDADE, VER_INDICADORES
from backend.services.disparidade import FORA, Disparidade
from backend.services.fichas import EM_ABERTO, ENCONTRADA, NAO_LOCALIZADA
from backend.services.horas_de_busca import DEVOLUCAO, REC_CONFORME, REC_DIVERGENTE, REC_SEM_RESULTADO, REPASSE
from backend.services.indicadores import BUSCADOR, RESPONSAVEL, SEM_BUSCA
from backend.services.tratamento import Periodo

# --- Filtros que uma seção pode usar ---
PERIODO = "periodo"
ATIVIDADE = "atividade"
EQUIPE = "equipe"
PESSOA = "pessoa"
NOMES_DOS_FILTROS = {PERIODO: "período", ATIVIDADE: "tipo de atividade", EQUIPE: "equipe", PESSOA: "pessoa"}

# --- Tipos de gráfico ---
SIMPLES = "simples"        # uma barra por linha
EMPILHADO = "empilhado"    # partes de um total, lado a lado na mesma barra
AGRUPADO = "agrupado"      # uma barra por série, uma embaixo da outra
RAZAO = "razao"            # pontos de atenção: a razão de cada pessoa, com as linhas dos limites

PAPEIS = {BUSCADOR: "Buscador", RESPONSAVEL: "Responsável"}
FECHAMENTOS = {
    REC_CONFORME: "REC conforme (encontrada)",
    REC_DIVERGENTE: "REC divergente",
    REC_SEM_RESULTADO: "REC sem resultado",
    DEVOLUCAO: "DEV (devolvida)",
    REPASSE: "Repasse a outra pessoa",
}
SEM_BUSCA_TEXTO = "Sem busca registrada"
SITUACOES_DAS_FICHAS = {ENCONTRADA: "encontrada", NAO_LOCALIZADA: "não localizada", EM_ABERTO: "em aberto"}
NOTA_DOS_TOTAIS = ("Os totais são do núcleo inteiro: os filtros de equipe e de pessoa escolhem só as "
                   "linhas por pessoa.")


@dataclass(frozen=True)
class Secao:
    nome: str                    # identifica a seção no endereço (?secao=producao) e no nome do CSV
    titulo: str
    explicacao: str              # como é calculado, em linguagem simples
    permissao: str               # quem pode ver (ADR-0018)
    filtros: tuple[str, ...]     # os filtros que a seção usa; os outros são avisados e ignorados
    perguntas: str               # perguntas do desafio que a seção responde (rastreabilidade)
    marcada: bool = True         # já vem marcada no gerador


# Na ordem em que aparecem no relatório: primeiro o que pede atenção.
SECOES = {s.nome: s for s in [
    Secao("atencao", "Pontos de atenção: buscadores fora do padrão do grupo",
          "Cada buscador é comparado com o que os colegas encontraram nas mesmas áreas, com o mesmo número "
          "de tentativas. Razão = encontradas ÷ esperadas; 1,00 é exatamente o padrão dos colegas. Com poucos "
          "dados, a razão não é exibida. É um ponto de partida para conversar, não uma avaliação.",
          VER_DISPARIDADE, (PERIODO, EQUIPE, PESSOA), "3"),
    Secao("producao", "Produção por pessoa, dia, semana e tipo de atividade",
          "Conta os lançamentos válidos de cada pessoa em dois papéis: como buscador (RED, REC e DEV em "
          "que buscou a ficha) e como responsável (as etapas que registrou). O REC é separado pelo "
          "resultado da conferência. A produção por hora disponível divide o total pelas horas de jornada "
          "dos dias em que a pessoa estava disponível.",
          VER_INDICADORES, (PERIODO, ATIVIDADE, EQUIPE, PESSOA), "1"),
    Secao("evolucao", "Evolução semana a semana",
          "Cada semana do período (segunda a domingo) é comparada com a anterior: quantidades e taxa por "
          "hora disponível. A variação é a da taxa, com a semana anterior como base; quando ela é zero, a "
          "variação não é calculável e vale a diferença absoluta.",
          VER_INDICADORES, (PERIODO, ATIVIDADE, EQUIPE, PESSOA), "2"),
    Secao("jornada", "Tempo em busca e distribuição da jornada",
          "Horas em busca são as horas em que a pessoa estava com pelo menos uma ficha, dentro do "
          "expediente e sem o almoço, divididas pelas horas disponíveis. Elas são separadas pelo evento que "
          "encerrou cada busca; o restante da jornada aparece como \"sem busca registrada\".",
          VER_INDICADORES, (PERIODO, EQUIPE, PESSOA), "5 e 6"),
    Secao("dias-sem-registro", "Dias sem lançamento e sem ausência",
          "Dias úteis em que a pessoa já estava na equipe, não tinha ausência registrada e não tem nenhum "
          "lançamento válido, nem como buscador, nem como responsável.",
          VER_INDICADORES, (PERIODO, EQUIPE, PESSOA), "7"),
    Secao("solicitacoes", "Solicitações atendidas e não atendidas",
          "Atendida: ficha encontrada no período (REC conforme). Não atendida: encerrada sem localização "
          f"no período, na {P.TENTATIVAS_PARA_PER}ª tentativa sem REC conforme ou pelo registro de não localizado (PER), o que "
          "vier primeiro. Em aberto: ainda na fila na data final, à parte. "
          "O tempo das fichas em aberto é contado até o fim do período, como um mínimo.",
          VER_INDICADORES, (PERIODO,), "8"),
    Secao("qualidade", "Qualidade dos dados",
          "Conta as linhas do arquivo que precisaram de algum tratamento, exceto a cobertura do chefe "
          "(RN-017), que é uma situação válida. Cada linha conta uma vez: descartada; senão, sinalizada; "
          "senão, corrigida. Vale para a base inteira, sem filtros.",
          VER_INDICADORES, (), "4", marcada=False),
]}


@dataclass(frozen=True)
class Coluna:
    titulo: str
    tipo: str = F.TEXTO
    casas: int = 0
    se_vazio: str = F.NAO_CALCULAVEL
    identifica: bool = False     # identifica a linha (cabeçalho de linha para o leitor de tela)

    def tela(self, valor) -> str:
        return F.formatar(valor, self.tipo, self.casas, self.se_vazio)

    def csv(self, valor) -> str:
        return F.para_csv(valor, self.tipo, self.casas)

    @property
    def numerica(self) -> bool:
        return self.tipo in (F.NUMERO, F.PERCENTUAL)


@dataclass
class Tabela:
    nome: str                    # vai no nome do arquivo CSV
    titulo: str
    colunas: list[Coluna]
    linhas: list[list]
    nota: str | None = None

    def csv(self) -> str:
        return F.gerar_csv([c.titulo for c in self.colunas],
                           [[c.csv(v) for c, v in zip(self.colunas, linha)] for linha in self.linhas])


@dataclass
class LinhaDoGrafico:
    rotulo: str
    valores: list[float | None]  # um por série; None: sem barra
    texto: str                   # o valor escrito ao lado da barra (o mesmo da tabela)


@dataclass
class Grafico:
    titulo: str
    tipo: str
    series: list[str]
    linhas: list[LinhaDoGrafico]
    maximo: float
    referencias: list[tuple[float, str]] = field(default_factory=list)  # linhas verticais (pontos de atenção)
    unidade: str = ""

    def largura(self, valor: float | None) -> float:
        """Largura da barra, em % da área do gráfico."""
        if not valor or self.maximo <= 0:
            return 0.0
        return round(min(valor, self.maximo) / self.maximo * 100, 2)

    def inicio(self, linha: LinhaDoGrafico, serie: int) -> float:
        """Onde começa a parte `serie` de uma barra empilhada."""
        return round(sum(self.largura(v) for v in linha.valores[:serie]), 2)


@dataclass(frozen=True)
class Item:
    rotulo: str
    valor: object
    tipo: str = F.TEXTO
    casas: int = 0
    se_vazio: str = F.NAO_CALCULAVEL

    @property
    def texto(self) -> str:
        return F.formatar(self.valor, self.tipo, self.casas, self.se_vazio)


@dataclass
class Relatorio:
    secao: Secao
    periodo: str
    resumo: list[Item]
    graficos: list[Grafico]
    tabelas: list[Tabela]
    avisos: list[str] = field(default_factory=list)


# --- Funções de apoio ---------------------------------------------------------

def texto_do_periodo(periodo: Periodo) -> str:
    return f"{periodo.inicio:%d/%m/%Y} a {periodo.fim:%d/%m/%Y}"


def rotulo_da_pessoa(id_colaborador: str, nome: str | None) -> str:
    return f"{id_colaborador} {nome}" if nome else id_colaborador


def maior_valor(valores) -> float:
    return max([v for v in valores if v] or [0])


# --- Produção (pergunta 1) -------------------------------------------------------

def producao(secao: Secao, periodo: Periodo, linhas: list) -> Relatorio:
    semanas = sorted({s for l in linhas for s in l.por_semana})
    dias = sorted({d for l in linhas for d, n in l.por_dia.items() if n})
    pessoas: dict[str, list[int]] = {}
    nomes: dict[str, str | None] = {}
    for l in linhas:
        pessoas.setdefault(l.id_colaborador, [0, 0])[0 if l.papel == BUSCADOR else 1] += l.total
        nomes[l.id_colaborador] = l.nome

    identificacao = [Coluna("Pessoa", identifica=True), Coluna("Nome", se_vazio="não informado"),
                     Coluna("Função", se_vazio="não informada"), Coluna("Equipe", se_vazio="não informada"),
                     Coluna("Papel"), Coluna("Atividade")]
    por_semana = Tabela(
        "producao-por-semana", "Produção por pessoa, papel, atividade e semana",
        identificacao + [Coluna(f"Semana {s}", F.NUMERO) for s in semanas] + [
            Coluna("Total", F.NUMERO), Coluna("Horas disponíveis", F.NUMERO, 2),
            Coluna("Por hora disponível", F.NUMERO, 4)],
        [[l.id_colaborador, l.nome, l.funcao, l.equipe, PAPEIS[l.papel], l.atividade]
         + [l.por_semana.get(s, 0) for s in semanas]
         + [l.total, l.horas_disponiveis, l.por_hora_disponivel] for l in linhas],
        nota="Semana: de segunda a domingo, numerada a partir do início do período. Uma mesma etapa pode "
             "contar para duas pessoas: para quem buscou e para quem registrou.",
    )
    por_dia = Tabela(
        "producao-por-dia", "Produção por pessoa, papel, atividade e dia",
        [Coluna("Pessoa", identifica=True), Coluna("Papel"), Coluna("Atividade")]
        + [Coluna(f"{d:%d/%m}", F.NUMERO) for d in dias] + [Coluna("Total", F.NUMERO)],
        [[l.id_colaborador, PAPEIS[l.papel], l.atividade] + [l.por_dia.get(d, 0) for d in dias] + [l.total]
         for l in linhas],
        nota="Só aparecem os dias com pelo menos um lançamento.",
    )
    grafico = Grafico(
        "Lançamentos creditados por pessoa", EMPILHADO, list(PAPEIS.values()),
        [LinhaDoGrafico(rotulo_da_pessoa(p, nomes[p]), [b, r], f"{b} como buscador, {r} como responsável")
         for p, (b, r) in pessoas.items()],
        maior_valor(b + r for b, r in pessoas.values()),
    )
    resumo = [
        Item("Pessoas", len(pessoas), F.NUMERO),
        Item("Lançamentos creditados como buscador", sum(b for b, _ in pessoas.values()), F.NUMERO),
        Item("Lançamentos creditados como responsável", sum(r for _, r in pessoas.values()), F.NUMERO),
    ]
    return Relatorio(secao, texto_do_periodo(periodo), resumo, [grafico] if pessoas else [], [por_semana, por_dia])


# --- Evolução semana a semana (pergunta 2) ---------------------------------------

def rotulo_da_semana(numero: int, semana: Periodo) -> str:
    return f"Semana {numero} ({semana.inicio:%d/%m} a {semana.fim:%d/%m})"


def _colunas_da_evolucao(primeira: str) -> list[Coluna]:
    return [Coluna(primeira, identifica=True), Coluna("Nome", se_vazio="não informado"),
            Coluna("Função", se_vazio="não informada"), Coluna("Papel"), Coluna("Atividade"),
            Coluna("Semanas comparadas"),
            Coluna("Quantidade na semana anterior", F.NUMERO), Coluna("Quantidade na semana", F.NUMERO),
            Coluna("Diferença", F.NUMERO), Coluna("Horas disponíveis na semana anterior", F.NUMERO, 2),
            Coluna("Horas disponíveis na semana", F.NUMERO, 2),
            Coluna("Taxa por hora na semana anterior", F.NUMERO, 4), Coluna("Taxa por hora na semana", F.NUMERO, 4),
            Coluna("Variação da taxa", F.PERCENTUAL, 1, se_vazio="não calculável (semana anterior zero)")]


def _linhas_da_evolucao(por_comparacao: list[list]) -> list[list]:
    """
    Uma linha por pessoa (ou função), papel, atividade e par de semanas. As linhas da mesma
    pessoa ficam juntas, em ordem de semana, para ler a evolução de cima para baixo.
    """
    atividades: dict[str, int] = {}
    for linhas in por_comparacao:
        for l in linhas:
            atividades.setdefault(l.atividade, len(atividades))
    pares = sorted(((i, l) for i, linhas in enumerate(por_comparacao) for l in linhas),
                   key=lambda par: (par[1].grupo, par[1].papel, atividades[par[1].atividade], par[0]))
    return [[l.grupo, l.nome, l.funcao, PAPEIS[l.papel], l.atividade, f"Semana {i + 2} × semana {i + 1}",
             l.quantidade_referencia, l.quantidade_comparada, l.diferenca, l.horas_referencia, l.horas_comparada,
             l.taxa_referencia, l.taxa_comparada, l.variacao_percentual] for i, l in pares]


def evolucao(secao: Secao, e, por_pessoa: list[list], filtrado: bool) -> Relatorio:
    """
    e: a Evolucao calculada (indicadores.py); por_pessoa: as linhas por pessoa de cada
    comparação, já com o filtro de equipe/pessoa aplicado.
    """
    rotulos = [rotulo_da_semana(n, s) for n, s in enumerate(e.semanas, 1)]
    if not e.comparacoes:
        return Relatorio(secao, texto_do_periodo(e.periodo), [Item("Semana do período", rotulos[0])], [], [],
                         ["O período escolhido tem uma semana só. Para ver a evolução, escolha um período "
                          "com pelo menos duas semanas."])

    # Lançamentos creditados (buscador + responsável) de cada pessoa, semana a semana.
    totais: dict[str, list[int]] = {}
    for i, linhas in enumerate(por_pessoa):
        for l in linhas:
            semanas = totais.setdefault(rotulo_da_pessoa(l.grupo, l.nome), [0] * len(e.semanas))
            if i == 0:
                semanas[0] += l.quantidade_referencia
            semanas[i + 1] += l.quantidade_comparada
    totais = dict(sorted(totais.items()))
    grafico = Grafico(
        "Lançamentos creditados por pessoa, semana a semana", AGRUPADO, rotulos,
        [LinhaDoGrafico(p, semanas, " → ".join(F.numero(v) for v in semanas)) for p, semanas in totais.items()],
        maior_valor(v for semanas in totais.values() for v in semanas),
    )
    tabelas = [
        Tabela("evolucao-por-pessoa", "Evolução por pessoa", _colunas_da_evolucao("Pessoa"),
               _linhas_da_evolucao(por_pessoa),
               nota="Semana: de segunda a domingo, cortada no início e no fim do período. Cada linha compara "
                    "uma semana com a anterior."),
        Tabela("evolucao-por-funcao", "Totais por função", _colunas_da_evolucao("Grupo"),
               _linhas_da_evolucao([c.por_funcao for c in e.comparacoes]),
               nota=NOTA_DOS_TOTAIS if filtrado else None),
    ]
    resumo = [Item(rotulo, f"{F.numero(sum(s[n] for s in totais.values()))} lançamentos creditados")
              for n, rotulo in enumerate(rotulos)]
    return Relatorio(secao, texto_do_periodo(e.periodo), resumo, [grafico] if totais else [], tabelas)


# --- Pontos de atenção (pergunta 3) ----------------------------------------------

def _ausencias(pessoa, ver_tipo: bool) -> str:
    if not pessoa.ausencias:
        return "nenhuma"
    if not ver_tipo:
        return f"{len(pessoa.ausencias)} dia(s)"
    return "; ".join(f"{a.data:%d/%m/%Y} ({a.tipo or 'tipo não informado'})" for a in pessoa.ausencias)


def disparidade(secao: Secao, d: Disparidade, pessoas: list, ver_ausencias: bool) -> Relatorio:
    limite = d.limite_percentual / 100
    abaixo, acima = round(1 - limite, 2), round(1 + limite, 2)
    pessoas_com_razao = [p for p in pessoas if p.razao is not None]
    grafico = Grafico(
        "Razão entre encontradas e esperadas, por buscador", RAZAO, ["Razão"],
        [LinhaDoGrafico(rotulo_da_pessoa(p.id_colaborador, p.nome), [p.razao],
                        F.numero(p.razao, 2) if p.razao is not None else p.situacao)
         for p in pessoas if p.situacao != FORA],
        max(2.0, maior_valor(p.razao for p in pessoas_com_razao) * 1.1),
        referencias=[(abaixo, f"{F.numero(abaixo, 2)}: abaixo do padrão"), (1.0, "1,00: o padrão"),
                     (acima, f"{F.numero(acima, 2)}: acima do padrão")],
    )
    taxas = Tabela(
        "taxas-por-area", "Encontradas por tentativa em cada área (todos os buscadores)",
        [Coluna("Área", identifica=True), Coluna("Tentativas", F.NUMERO), Coluna("Encontradas", F.NUMERO),
         Coluna("Taxa", F.PERCENTUAL, 1)],
        [[t.area, t.tentativas, t.encontradas, t.taxa_percentual] for t in d.taxas_por_area],
        nota="Cada pessoa é comparada com a taxa dos colegas, que exclui as tentativas dela (tabela por área).",
    )
    tabela_pessoas = Tabela(
        "disparidade-por-pessoa", "Resultado por pessoa",
        [Coluna("Pessoa", identifica=True), Coluna("Nome", se_vazio="não informado"),
         Coluna("Função", se_vazio="não informada"), Coluna("Equipe", se_vazio="não informada"),
         Coluna("Situação"), Coluna("Tentativas consideradas", F.NUMERO), Coluna("Encontradas", F.NUMERO),
         Coluna("Esperadas", F.NUMERO, 1), Coluna("Razão", F.NUMERO, 2, se_vazio="não exibida"),
         Coluna("Desvio", F.PERCENTUAL, 1, se_vazio="não exibido"),
         Coluna("Tentativas fora da conta", F.NUMERO), Coluna("Dias disponíveis", F.NUMERO),
         Coluna("Ausências"), Coluna("Horas disponíveis", F.NUMERO, 2),
         Coluna("Encontradas por hora disponível", F.NUMERO, 4), Coluna("Motivo")],
        [[p.id_colaborador, p.nome, p.funcao, p.equipe, p.situacao, p.tentativas, p.encontradas, p.esperadas,
          p.razao, p.desvio_percentual, p.tentativas_fora_da_conta, p.dias_disponiveis,
          _ausencias(p, ver_ausencias), p.horas_disponiveis, p.encontradas_por_hora_disponivel, p.motivo]
         for p in pessoas],
        nota="Ausências, dias e horas disponíveis são o contexto: ajudam a entender o resultado, mas não "
             "entram na razão.",
    )
    por_area = Tabela(
        "disparidade-por-area", "A conta de cada pessoa, área por área",
        [Coluna("Pessoa", identifica=True), Coluna("Área"), Coluna("Tentativas", F.NUMERO),
         Coluna("Encontradas", F.NUMERO), Coluna("Tentativas dos colegas", F.NUMERO),
         Coluna("Encontradas dos colegas", F.NUMERO),
         Coluna("Taxa dos colegas", F.PERCENTUAL, 1, se_vazio="sem taxa (poucas tentativas)"),
         Coluna("Esperadas", F.NUMERO, 1, se_vazio="fora da conta"), Coluna("Entra na conta", F.SIM_NAO)],
        [[p.id_colaborador, a.area, a.tentativas, a.encontradas, a.tentativas_dos_colegas,
          a.encontradas_dos_colegas, a.taxa_dos_colegas_percentual, a.esperadas, a.considerada]
         for p in pessoas for a in p.por_area],
        nota="Esperadas na área = tentativas da pessoa × taxa dos colegas. Uma área em que os colegas têm "
             f"menos de {d.minimo_de_tentativas_da_area} tentativas fica fora da conta.",
    )
    sinalizadas = [p for p in pessoas if p.sinalizada]
    resumo = [
        Item("Grupo comparado", d.grupo),
        Item("Limite", f"{F.numero(d.limite_percentual, 0)}% nos dois sentidos: abaixo do padrão com razão até "
                       f"{F.numero(abaixo, 2)}; acima com razão a partir de {F.numero(acima, 2)}"),
        Item("Mínimos para comparar",
             f"{d.minimo_de_tentativas_da_pessoa} tentativas da pessoa, {d.minimo_de_tentativas_da_area} "
             f"tentativas dos colegas na área e {d.minimo_de_pessoas} pessoas comparáveis"),
        Item("Pessoas sinalizadas", ", ".join(f"{p.id_colaborador} ({p.situacao})" for p in sinalizadas),
             se_vazio="nenhuma"),
        Item("Tentativas sem buscador identificado (fora da comparação)", d.tentativas_sem_buscador, F.NUMERO),
    ]
    avisos = [d.aviso] + ([d.aviso_do_grupo] if d.aviso_do_grupo else [])
    return Relatorio(secao, texto_do_periodo(d.periodo), resumo, [grafico] if grafico.linhas else [],
                     [tabela_pessoas, por_area, taxas], avisos)


# --- Qualidade dos dados (pergunta 4) --------------------------------------------

def qualidade(secao: Secao, q, periodo: Periodo) -> Relatorio:
    regras = Tabela(
        "qualidade-por-regra", "Tratamentos aplicados, por regra",
        [Coluna("Regra", identifica=True), Coluna("Ação"), Coluna("Ocorrências", F.NUMERO),
         Coluna("Conta como problema", F.SIM_NAO)],
        [[r.regra, r.acao, r.ocorrencias, r.e_problema] for r in q.por_regra],
        nota="As regras estão descritas em docs/regras-de-negocio.md. Uma linha pode ter mais de uma regra.",
    )
    avisos = Tabela("avisos-do-cadastro", "Avisos das tabelas de apoio (cadastro, tipos e ausências)",
                    [Coluna("Aviso")], [[a] for a in q.avisos_do_cadastro])
    grafico = Grafico(
        "Ocorrências por regra", SIMPLES, ["Ocorrências"],
        [LinhaDoGrafico(f"{r.regra} ({r.acao})", [r.ocorrencias], F.numero(r.ocorrencias)) for r in q.por_regra],
        maior_valor(r.ocorrencias for r in q.por_regra),
    )
    resumo = [
        Item("Linhas do arquivo de produção", q.linhas_do_arquivo, F.NUMERO),
        Item("Linhas com problema", f"{F.numero(q.linhas_com_problema)} "
                                    f"({F.formatar(q.percentual_com_problema, F.PERCENTUAL, 1)})"),
        Item("Descartadas (fora dos cálculos)", q.descartadas, F.NUMERO),
        Item("Sinalizadas (nos cálculos, para análise)", q.sinalizadas, F.NUMERO),
        Item("Corrigidas (só o formato)", q.corrigidas, F.NUMERO),
        Item("Registros inseridos pelo tratamento", q.registros_inseridos, F.NUMERO),
        Item("Linhas só com situação válida (cobertura)", q.linhas_so_com_situacao_valida, F.NUMERO),
    ]
    return Relatorio(secao, f"base inteira ({texto_do_periodo(periodo)})", resumo,
                     [grafico] if grafico.linhas else [], [regras, avisos])


# --- Tempo em busca e jornada (perguntas 5 e 6) ----------------------------------

def jornada(secao: Secao, j, pessoas: list, filtrado: bool) -> Relatorio:
    partes = list(FECHAMENTOS) + [SEM_BUSCA]
    nomes_das_partes = list(FECHAMENTOS.values()) + [SEM_BUSCA_TEXTO]
    ident = [Coluna("Pessoa", identifica=True), Coluna("Nome", se_vazio="não informado")]
    p5 = Tabela(
        "jornada-por-pessoa", "Tempo em busca por pessoa (jornada registrada em produção)",
        ident + [Coluna("Função", se_vazio="não informada"), Coluna("Equipe", se_vazio="não informada"),
                 Coluna("Dias disponíveis", F.NUMERO), Coluna("Horas disponíveis", F.NUMERO, 2),
                 Coluna("Horas em busca", F.NUMERO, 2), Coluna("Em busca", F.PERCENTUAL, 1),
                 Coluna("Buscas indeterminadas", F.NUMERO)],
        [[p.id_colaborador, p.nome, p.funcao, p.equipe, p.dias_disponiveis, p.horas_disponiveis,
          p.horas_em_busca, p.percentual_em_busca, p.buscas_indeterminadas] for p in pessoas],
        nota="Pelo fluxo, o máximo é 7 de 8 horas (87,5%): a RED é 30 minutos após a entrada e a DEV, 30 "
             "minutos antes do fim. Busca indeterminada: sem hora ou sem o evento que a encerra; fica fora "
             "das horas e é contada à parte.",
    )
    p6_horas = Tabela(
        "distribuicao-em-horas", "Distribuição da jornada por pessoa (em horas)",
        ident + [Coluna(n, F.NUMERO, 2) for n in nomes_das_partes],
        [[p.id_colaborador, p.nome]
         + [(p.horas_por_fechamento or {}).get(f) if p.horas_por_fechamento is not None else None
            for f in FECHAMENTOS] + [p.horas_sem_busca] for p in pessoas],
        nota="Cada minuto é dividido igualmente entre as fichas que a pessoa tinha naquele minuto.",
    )
    p6_pct = Tabela(
        "distribuicao-em-percentual", "Distribuição da jornada por pessoa (% das horas disponíveis)",
        ident + [Coluna(n, F.PERCENTUAL, 1) for n in nomes_das_partes],
        [[p.id_colaborador, p.nome] + [(p.distribuicao_percentual or {}).get(f) for f in partes]
         for p in pessoas],
    )
    totais = Tabela(
        "jornada-totais", "Totais por função e da equipe inteira",
        [Coluna("Grupo", identifica=True), Coluna("Pessoas", F.NUMERO), Coluna("Pessoas sem cálculo", F.NUMERO),
         Coluna("Horas disponíveis", F.NUMERO, 2), Coluna("Horas em busca", F.NUMERO, 2),
         Coluna("Em busca", F.PERCENTUAL, 1)]
        + [Coluna(f"{n} (h)", F.NUMERO, 2) for n in nomes_das_partes] + [Coluna("Buscas indeterminadas", F.NUMERO)],
        [[t.grupo, t.pessoas, t.pessoas_sem_calculo, t.horas_disponiveis, t.horas_em_busca,
          t.percentual_em_busca] + [t.horas_por_fechamento.get(f) for f in FECHAMENTOS]
         + [t.horas_sem_busca, t.buscas_indeterminadas] for t in j.por_funcao + [j.equipe]],
        nota=("Pessoas sem jornada ou expediente no cadastro ficam fora das somas e são contadas à parte. "
              + (NOTA_DOS_TOTAIS if filtrado else "")).strip(),
    )
    grafico = Grafico(
        "Distribuição da jornada de cada pessoa (% das horas disponíveis)", EMPILHADO, nomes_das_partes,
        [LinhaDoGrafico(rotulo_da_pessoa(p.id_colaborador, p.nome),
                        [(p.distribuicao_percentual or {}).get(f) for f in partes],
                        f"{F.formatar(p.percentual_em_busca, F.PERCENTUAL, 1)} em busca")
         for p in pessoas],
        100.0, unidade="%",
    )
    e = j.equipe
    resumo = [
        Item("Horas disponíveis da equipe", e.horas_disponiveis, F.NUMERO, 2),
        Item("Horas em busca", e.horas_em_busca, F.NUMERO, 2),
        Item("Jornada registrada em produção", e.percentual_em_busca, F.PERCENTUAL, 1),
        Item("Pessoas sem cálculo (sem jornada ou expediente)", e.pessoas_sem_calculo, F.NUMERO),
        Item("Buscas indeterminadas", e.buscas_indeterminadas, F.NUMERO),
    ]
    return Relatorio(secao, texto_do_periodo(j.periodo), resumo, [grafico] if pessoas else [],
                     [p5, p6_horas, p6_pct, totais])


# --- Dias sem registro (pergunta 7) ----------------------------------------------

def dias_sem_registro(secao: Secao, periodo: Periodo, dias: list) -> Relatorio:
    contagem: dict[str, int] = {}
    for d in dias:
        rotulo = rotulo_da_pessoa(d.id_colaborador, d.nome)
        contagem[rotulo] = contagem.get(rotulo, 0) + 1
    tabela = Tabela(
        "dias-sem-registro", "Dias sem lançamento e sem ausência",
        [Coluna("Data", F.DATA, identifica=True), Coluna("Pessoa"), Coluna("Nome", se_vazio="não informado"),
         Coluna("Função", se_vazio="não informada"), Coluna("Equipe", se_vazio="não informada")],
        [[d.data, d.id_colaborador, d.nome, d.funcao, d.equipe] for d in dias],
    )
    grafico = Grafico("Dias sem lançamento, por pessoa", SIMPLES, ["Dias"],
                      [LinhaDoGrafico(p, [n], f"{n} dia(s)") for p, n in contagem.items()],
                      maior_valor(contagem.values()))
    resumo = [Item("Dias sem lançamento (somando todas as pessoas)", len(dias), F.NUMERO),
              Item("Pessoas com pelo menos um dia", len(contagem), F.NUMERO)]
    return Relatorio(secao, texto_do_periodo(periodo), resumo, [grafico] if contagem else [], [tabela])


# --- Solicitações (pergunta 8) ---------------------------------------------------

def _tempo(valor: float | None, aplica: bool, motivo: str) -> float | str:
    if not aplica:
        return "não se aplica"
    return valor if valor is not None else motivo


def solicitacoes(secao: Secao, s) -> Relatorio:
    fichas = Tabela(
        "fichas", "Situação de cada ficha na data final do período",
        [Coluna("Ficha", identifica=True), Coluna("Prioridade"), Coluna("Situação"),
         Coluna("Início da busca", F.DATA_HORA, se_vazio="sem RED com hora"),
         Coluna("Encontrada em", F.DATA, se_vazio="não se aplica"),
         Coluna("Hora do achado", F.HORA, se_vazio="não se aplica"),
         Coluna("Tentativas", F.NUMERO), Coluna("Comunicada ao solicitante", F.SIM_NAO),
         Coluna("Tempo de busca (h)", F.NUMERO, 2), Coluna("Tempo até o fim do período (h)", F.NUMERO, 2)],
        [[f.id_ficha, f.prioridade, SITUACOES_DAS_FICHAS.get(f.situacao, f.situacao), f.inicio_busca, f.data_achado,
          f.hora_achado if f.data_achado else None, f.tentativas, f.comunicada,
          _tempo(f.tempo_busca_h, f.situacao == ENCONTRADA, "sem hora do achado"),
          _tempo(f.tempo_ate_corte_h, f.situacao == EM_ABERTO, "sem início conhecido")] for f in s.fichas],
        nota="Tempo de busca: horas corridas da primeira RED ao REC conforme (regra 6). Para as fichas em "
             "aberto, o tempo vai até o fim do período e é um mínimo (ADR-0010).",
    )
    grafico = Grafico("Solicitações no período", SIMPLES, ["Fichas"], [
        LinhaDoGrafico("Atendidas", [s.atendidas], F.numero(s.atendidas)),
        LinhaDoGrafico("Não atendidas", [s.nao_atendidas], F.numero(s.nao_atendidas)),
        LinhaDoGrafico("Em aberto", [s.em_aberto], F.numero(s.em_aberto)),
    ], maior_valor([s.atendidas, s.nao_atendidas, s.em_aberto]))
    resumo = [
        Item("Situação calculada em", s.data_de_corte, F.DATA_HORA),
        Item("Atendidas (encontradas no período)", s.atendidas, F.NUMERO),
        Item("Atendidas já comunicadas ao solicitante", s.atendidas_comunicadas, F.NUMERO),
        Item("Não atendidas (não localizadas no período)", s.nao_atendidas, F.NUMERO),
        Item("Em aberto no fim do período", s.em_aberto, F.NUMERO),
        Item("Tempo médio de busca das encontradas",
             f"{F.formatar(s.tempo_medio_encontradas_h, F.NUMERO, 2)} h "
             f"({s.encontradas_com_tempo} fichas com tempo conhecido)"
             if s.tempo_medio_encontradas_h is not None else None),
        Item("Tempo médio incluindo as em aberto (mínimo)",
             f"{F.formatar(s.tempo_medio_com_em_aberto_h, F.NUMERO, 2)} h"
             if s.tempo_medio_com_em_aberto_h is not None else None),
    ]
    return Relatorio(secao, texto_do_periodo(s.periodo), resumo, [grafico], [fichas])
