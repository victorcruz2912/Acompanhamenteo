"""
Testes de INTEGRAÇÃO com bases alteradas (ADR-0025).

A comissão roda o sistema com uma base de verificação: "mesma estrutura, outros valores e outras
inconsistências". Estes testes montam, a partir da base fornecida, bases com outros códigos e
datas, outra ordem de linhas e de colunas, linhas com problemas e arquivos fora do formato, e
conferem que o sistema trata cada uma sem parar com um erro do Python.

Não usam o banco: a leitura e o tratamento (processar) são os mesmos da importação.
"""
import csv
import io
import random
import shutil
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from backend.services.importacao_service import processar
from backend.services.leitura_csv import ErroDeImportacao

BASE = Path(__file__).resolve().parents[2] / "database" / "dados"
NOMES = ("ausencias.csv", "colaboradores.csv", "producao.csv", "tipos_atividade.csv")
SEMANAS = timedelta(weeks=9)   # desloca as datas sem mudar o dia da semana


def ler(pasta: Path, nome: str) -> tuple[list[str], list[list[str]]]:
    linhas = list(csv.reader(io.StringIO((pasta / nome).read_text(encoding="utf-8-sig")), delimiter=";"))
    return linhas[0], linhas[1:]


def escrever(pasta: Path, nome: str, cabecalho, linhas, codificacao="utf-8-sig", fim="\r\n", separador=";"):
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=separador, lineterminator=fim)
    escritor.writerow(cabecalho)
    escritor.writerows(linhas)
    (pasta / nome).write_bytes(saida.getvalue().encode(codificacao))


def copiar_base(destino: Path) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    for nome in NOMES:
        shutil.copy(BASE / nome, destino / nome)
    return destino


def deslocar(texto: str) -> str:
    """A mesma data, 9 semanas depois, no mesmo formato. O que não é data fica como está."""
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return (datetime.strptime(texto, formato) + SEMANAS).strftime(formato)
        except ValueError:
            continue
    return texto


def resultado(pasta: Path) -> dict:
    """O que a chefia vê: o status das linhas, as regras aplicadas e a situação das fichas."""
    base, fichas = processar(pasta)
    lancamentos = base.tratamento.lancamentos
    return {
        "descartados": sum(l.descartado for l in lancamentos),
        "sinalizados": sum(l.sinalizado for l in lancamentos),
        "inseridos": sum(l.gerado for l in lancamentos),
        "regras": Counter(o.regra for l in lancamentos for o in l.ocorrencias),
        "situacoes": Counter(r.situacao for r in fichas.values()),
        "avisos": len(base.cadastro.avisos),
    }


@pytest.fixture(scope="module")
def original():
    return resultado(BASE)


# --- Outros valores: o mesmo resultado (nenhum valor da base no código) -----------------------

def base_com_outros_valores(pasta: Path) -> Path:
    """Outros códigos de pessoas e de fichas, outros nomes, equipes e áreas, e as datas 9 semanas depois."""
    copiar_base(pasta)
    cab, colaboradores = ler(pasta, "colaboradores.csv")
    c = {nome: i for i, nome in enumerate(cab)}
    codigos = {linha[c["id_colaborador"]]: f"P{900 + i}" for i, linha in enumerate(colaboradores)}
    for i, linha in enumerate(colaboradores):
        linha[c["id_colaborador"]] = codigos[linha[c["id_colaborador"]]]
        linha[c["nome"]] = f"Pessoa {i + 1}"
        linha[c["equipe"]] = linha[c["equipe"]].replace("Equipe", "Time")
        linha[c["data_inicio"]] = deslocar(linha[c["data_inicio"]])
    escrever(pasta, "colaboradores.csv", cab, colaboradores)

    cab, producao = ler(pasta, "producao.csv")
    p = {nome: i for i, nome in enumerate(cab)}
    for linha in producao:
        linha[p["data"]] = deslocar(linha[p["data"]])
        linha[p["id_ficha"]] = linha[p["id_ficha"]].replace("F", "PROC-", 1)
        for campo in ("id_responsavel", "id_buscador"):
            linha[p[campo]] = codigos.get(linha[p[campo]], linha[p[campo]])
        linha[p["area"]] = linha[p["area"]].replace("Área", "Setor")
    escrever(pasta, "producao.csv", cab, producao)

    cab, ausencias = ler(pasta, "ausencias.csv")
    for linha in ausencias:
        linha[0] = codigos.get(linha[0], linha[0])
        linha[1] = deslocar(linha[1])
    escrever(pasta, "ausencias.csv", cab, ausencias)
    return pasta


def test_outros_codigos_nomes_e_datas_dao_o_mesmo_resultado(tmp_path, original):
    """Se o código dependesse de "C12", "F00008" ou de março de 2026, o resultado mudaria."""
    assert resultado(base_com_outros_valores(tmp_path)) == original


def test_linhas_fora_de_ordem_sem_bom_e_com_fim_de_linha_lf_dao_o_mesmo_resultado(tmp_path, original):
    copiar_base(tmp_path)
    sorteio = random.Random(25)
    for nome in NOMES:
        cabecalho, linhas = ler(tmp_path, nome)
        sorteio.shuffle(linhas)
        escrever(tmp_path, nome, cabecalho, linhas, codificacao="utf-8", fim="\n")
    assert resultado(tmp_path) == original


def test_colunas_em_outra_ordem_dao_o_mesmo_resultado(tmp_path, original):
    copiar_base(tmp_path)
    for nome in NOMES:
        cabecalho, linhas = ler(tmp_path, nome)
        ordem = list(reversed(range(len(cabecalho))))
        escrever(tmp_path, nome, [cabecalho[i] for i in ordem], [[l[i] for i in ordem] for l in linhas])
    assert resultado(tmp_path) == original


# --- Outras inconsistências: a base é tratada, com avisos ----------------------------------

def base_com_problemas(pasta: Path) -> Path:
    """A base fornecida e, no fim de cada arquivo, linhas com problemas que ela não tem."""
    copiar_base(pasta)
    cab, producao = ler(pasta, "producao.csv")
    proximo = max(int(l[0]) for l in producao if l[0].isdigit()) + 1
    dia = sorted(l[1] for l in producao if l[1][:1].isdigit())[len(producao) // 2]
    responsavel, buscador = next((l[6], l[7]) for l in producao if l[5] == "RED" and l[7])
    problemas = [
        ["31/02/2026", "09:00", "F90001", "NORMAL", "RED", responsavel, buscador, "Área 1", "", ""],
        ["2026-13-01", "25:61", "F90002", "normal", "red", responsavel.lower(), buscador, "Área 1", "", ""],
        [dia, "9h", "F90003", "URGENTE", "XYZ", "X99", "X98", "", "", ""],
        ["", "", "", "", "", "", "", "", "", ""],
        [dia, "10:00", "F90004", "ALTA", "REC", responsavel, buscador, "Área 9", "talvez", ""],
        [dia, "10:00", "F90005", "NORMAL", "COM", responsavel, "", "Área 1", "", "comunicada sem nada antes"],
        [dia, "08:30", "<script>alert(1)</script>", "NORMAL", "RED", responsavel, buscador, "<b>Área</b>", "", "=1+1"],
        ["2030-12-31", "08:00", "F90006", "NORMAL", "DIS", responsavel, "", "Área 1", "", "muito depois"],
    ]
    linhas = producao + [[str(proximo + i)] + linha for i, linha in enumerate(problemas)]
    linhas.append([str(proximo + 50), dia, "11:00", "F90007", "NORMAL", "RED", responsavel, buscador, "Área 1", "",
                   "obs com", "ponto e vírgula", "sem aspas"])   # 2 valores a mais que o cabeçalho
    linhas.append(["só", "três", "campos"])
    escrever(pasta, "producao.csv", cab, linhas)

    cab, colaboradores = ler(pasta, "colaboradores.csv")
    colaboradores += [colaboradores[0][:1] + ["Código repetido"] + colaboradores[0][2:],
                      [""] + colaboradores[0][1:],
                      ["X90", "Horário invertido", "Buscador", "Equipe 9", "17:00", "08:00", "12:00", "8", "domingo",
                       "2024-01-01"],
                      ["X91", "Jornada impossível", "Buscador", "Equipe 1", "08:00", "17:00", "12:00", "99", "sexta",
                       "ontem"]]
    escrever(pasta, "colaboradores.csv", cab, colaboradores)

    cab, ausencias = ler(pasta, "ausencias.csv")
    ausencias += [ausencias[0][:], ["X77", ausencias[0][1], "atestado"], [ausencias[0][0], "ontem", "folga"]]
    escrever(pasta, "ausencias.csv", cab, ausencias)

    cab, tipos = ler(pasta, "tipos_atividade.csv")
    tipos += [tipos[1][:], ["", "sem código", "", "", ""], ["AUD", "Etapa que o dicionário não tem", "Chefe", "", "9"]]
    escrever(pasta, "tipos_atividade.csv", cab, tipos)
    return pasta


def test_base_com_outras_inconsistencias_e_tratada_com_avisos(tmp_path, original):
    obtido = resultado(base_com_problemas(tmp_path))
    assert obtido["descartados"] > original["descartados"]
    assert obtido["avisos"] >= 8   # uma por linha com problema nas tabelas de apoio, no mínimo
    base, _ = processar(tmp_path)
    avisos = " | ".join(base.cadastro.avisos)
    assert "2 valor(es) além das colunas do cabeçalho" in avisos
    assert "should" not in avisos   # os motivos aparecem em português


# --- Arquivos fora do formato: recusados com uma mensagem clara --------------------------------

def _windows_1252(pasta):
    texto = (pasta / "colaboradores.csv").read_text(encoding="utf-8-sig")
    (pasta / "colaboradores.csv").write_bytes(texto.encode("cp1252"))


def _virgula(pasta):
    cabecalho, linhas = ler(pasta, "producao.csv")
    escrever(pasta, "producao.csv", cabecalho, linhas, separador=",")


def _sem_a_coluna_area(pasta):
    cabecalho, linhas = ler(pasta, "producao.csv")
    i = cabecalho.index("area")
    escrever(pasta, "producao.csv", cabecalho[:i] + cabecalho[i + 1:], [l[:i] + l[i + 1:] for l in linhas])


@pytest.mark.parametrize("estragar, mensagem", [
    (_windows_1252, "colaboradores.csv não está em UTF-8"),
    (_virgula, "O arquivo parece separado por vírgula"),
    (_sem_a_coluna_area, "producao.csv: colunas ausentes: area"),
])
def test_arquivo_fora_do_formato_e_recusado_com_mensagem_clara(tmp_path, estragar, mensagem):
    copiar_base(tmp_path)
    estragar(tmp_path)
    with pytest.raises(ErroDeImportacao, match=mensagem):
        processar(tmp_path)


def test_producao_sem_nenhuma_linha_e_recusada_com_mensagem_clara(tmp_path):
    copiar_base(tmp_path)
    cabecalho, _ = ler(tmp_path, "producao.csv")
    escrever(tmp_path, "producao.csv", cabecalho, [])
    with pytest.raises(ValueError, match="Não há datas válidas para inferir o período"):
        processar(tmp_path)
