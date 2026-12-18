"""
registros_manuais.py: adicionar colaboradores e registros de fichas pela tela (ADR-0026).
Sem Flask e sem banco.

Um registro adicionado pela tela vira uma LINHA a mais da planilha (colaboradores.csv ou
producao.csv), no formato do dicionário, e passa pelas mesmas regras de tratamento das outras
linhas (quem grava e trata de novo é o ImportacaoService.adicionar).

- valores_do_colaborador / valores_do_lancamento: o formulário vira a linha de texto, com as
  colunas do dicionário (datas aaaa-mm-dd e horas hh:mm, como na base);
- conferir_colaborador / conferir_lancamento: o que depende da base em uso (o código já existe?
  a pessoa está no cadastro? a data está no período?). Devolvem a mensagem para a tela, ou None;
- proximo_id_de_lancamento: o id_lancamento do registro novo (o maior número da base + 1);
- julgamento: como o tratamento julgou a linha nova (entrou nos cálculos, sinalizada ou descartada);
- opcoes_do_formulario: as listas dos formulários, tiradas da própria base (nada fixo no código).
"""
from dataclasses import dataclass

from backend.config import parametros as P
from backend.services.importacao_service import BaseTratada
from backend.services.tratamento import LancamentoTratado, Periodo
from backend.validators.cadastro_schemas import ColaboradorNovo, LancamentoNovo
from backend.validators.csv_schemas import COLUNAS, ColaboradorEntrada

COLABORADORES = "colaboradores.csv"
PRODUCAO = "producao.csv"


def valores_do_colaborador(e: ColaboradorNovo) -> dict[str, str]:
    valores = {
        "id_colaborador": e.id_colaborador, "nome": e.nome, "funcao": e.funcao, "equipe": e.equipe,
        "horario_inicio": f"{e.horario_inicio:%H:%M}", "horario_fim": f"{e.horario_fim:%H:%M}",
        "inicio_almoco": f"{e.inicio_almoco:%H:%M}", "jornada_diaria_h": str(e.jornada_diaria_h),
        "folga_semanal": e.folga_semanal, "data_inicio": e.data_inicio.isoformat(),
    }
    ColaboradorEntrada(**valores)   # a mesma validação da leitura do CSV: a linha entra sem aviso
    return {coluna: valores[coluna] for coluna in COLUNAS[COLABORADORES]}


def valores_do_lancamento(e: LancamentoNovo, id_lancamento: str) -> dict[str, str]:
    valores = {
        "id_lancamento": id_lancamento, "data": e.data.isoformat(), "hora": f"{e.hora:%H:%M}",
        "id_ficha": e.id_ficha, "prioridade": e.prioridade, "codigo_atividade": e.codigo_atividade,
        "id_responsavel": e.id_responsavel, "id_buscador": e.id_buscador, "area": e.area,
        "resultado_conferencia": e.resultado_conferencia, "observacao": e.observacao,
    }
    return {coluna: valores[coluna] for coluna in COLUNAS[PRODUCAO]}


def conferir_colaborador(e: ColaboradorNovo, base: BaseTratada) -> str | None:
    if e.id_colaborador in base.cadastro.colaboradores:
        return f"Já existe um colaborador com o código {e.id_colaborador}. Escolha outro código."
    return None


def conferir_lancamento(e: LancamentoNovo, base: BaseTratada) -> str | None:
    periodo = base.periodo
    if not periodo.contem(e.data):
        return (f"A data precisa estar dentro do período da base em uso "
                f"({periodo.inicio:%d/%m/%Y} a {periodo.fim:%d/%m/%Y}).")
    if e.codigo_atividade not in base.cadastro.tipos:
        return f"A etapa {e.codigo_atividade} não está no cadastro de tipos de atividade."
    for papel, pessoa in (("responsável", e.id_responsavel), ("buscador", e.id_buscador)):
        if pessoa and pessoa not in base.cadastro.colaboradores:
            return f"O {papel} {pessoa} não está no cadastro. Adicione o colaborador antes."
    return None


def proximo_id_de_lancamento(base: BaseTratada) -> str:
    """O maior id_lancamento numérico da base (com os já adicionados) + 1."""
    ids = [l.id_lancamento for l in base.tratamento.lancamentos if not l.gerado and l.id_lancamento is not None]
    return str(max(ids, default=0) + 1)


@dataclass(frozen=True)
class Julgamento:
    situacao: str          # "entrou" | "sinalizada" | "descartada"
    texto: str             # a frase para a tela
    motivos: list[str]     # a descrição de cada ocorrência do tratamento


def julgamento(linha: LancamentoTratado | None) -> Julgamento | None:
    if linha is None:
        return None
    motivos = [f"{o.regra}: {o.descricao}" for o in linha.ocorrencias]
    if linha.descartado:
        return Julgamento("descartada", "O registro foi guardado, mas o tratamento o deixou FORA dos cálculos.", motivos)
    if linha.sinalizado:
        return Julgamento("sinalizada", "O registro entrou nos cálculos, sinalizado para análise.", motivos)
    return Julgamento("entrou", "O registro entrou nos cálculos, sem nenhum problema.", motivos)


@dataclass(frozen=True)
class OpcoesDoFormulario:
    pessoas: list[tuple[str, str]]     # (código, "C01 · Ana Ribeiro (Buscador)")
    etapas: list[tuple[str, str]]      # (código, "RED · Redistribuição das fichas...")
    areas: list[str]
    fichas: list[str]
    funcoes: list[str]
    equipes: list[str]
    periodo: Periodo
    exemplo_de_codigo: str             # um código que já existe, como exemplo do formato
    prioridades: tuple[str, ...] = (P.PRIORIDADE_NORMAL, P.PRIORIDADE_URGENTE)
    resultados: tuple[str, ...] = (P.CONFORME, P.DIVERGENTE)
    folgas: tuple[str, ...] = P.FOLGAS_SEMANAIS
    etapas_de_busca: tuple[str, ...] = tuple(sorted(P.ETAPAS_DE_BUSCA))
    etapa_com_resultado: str = P.REC


def opcoes_do_formulario(base: BaseTratada) -> OpcoesDoFormulario:
    cad = base.cadastro
    pessoas = sorted(cad.colaboradores.values(), key=lambda c: c.id_colaborador)
    tipos = sorted(cad.tipos.values(), key=lambda t: (t.ordem_etapa or 99, t.codigo))
    validos = base.tratamento.validos()
    return OpcoesDoFormulario(
        pessoas=[(c.id_colaborador, f"{c.id_colaborador} · {c.nome or 'sem nome'}"
                  + (f" ({c.funcao})" if c.funcao else "")) for c in pessoas],
        etapas=[(t.codigo, f"{t.codigo} · {t.descricao}" if t.descricao else t.codigo) for t in tipos],
        areas=sorted({l.area for l in validos if l.area}),
        fichas=sorted({l.id_ficha for l in validos if l.id_ficha}),
        funcoes=sorted({c.funcao for c in pessoas if c.funcao}),
        equipes=sorted({c.equipe for c in pessoas if c.equipe}),
        periodo=base.periodo,
        exemplo_de_codigo=pessoas[0].id_colaborador if pessoas else "",
    )
