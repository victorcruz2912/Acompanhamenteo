"""
importar.py: carrega uma base (os 4 CSVs) no banco, aplicando o tratamento.

Uso (na raiz do projeto, com o ambiente virtual ativo):
    python -m database.seeds.importar
    python -m database.seeds.importar --pasta database/dados/base-de-teste
    python -m database.seeds.importar --inicio 2026-03-02 --fim 2026-03-15

Sem --pasta, carrega a base padrão do sistema (parametros.PASTA_DAS_BASES: database/dados).
A base de teste fica em database/dados/base-de-teste (ADR-0024).
Sem --inicio/--fim, o período é inferido dos dados (premissa documentada em
docs/regras-de-negocio.md). A importação SUBSTITUI a base anterior.
"""
import argparse
import sys
from datetime import date
from pathlib import Path

from backend.config import parametros as P
from backend.config.ambiente import carregar_configuracao
from backend.config.banco import criar_engine, criar_fabrica_de_sessoes
from backend.repositories.importacao_repository import ImportacaoRepository
from backend.services.importacao_service import ImportacaoService
from backend.services.leitura_csv import ErroDeImportacao
from backend.services.tratamento import Periodo

PASTA_PADRAO = P.PASTA_DAS_BASES  # a base padrão do sistema (ADR-0024)


def main() -> int:
    argumentos = argparse.ArgumentParser(description="Importa a base de produtividade.")
    argumentos.add_argument("--pasta", type=Path, default=PASTA_PADRAO, help="pasta com os 4 CSVs")
    argumentos.add_argument("--inicio", type=date.fromisoformat, help="início do período (aaaa-mm-dd)")
    argumentos.add_argument("--fim", type=date.fromisoformat, help="fim do período (aaaa-mm-dd)")
    args = argumentos.parse_args()
    if (args.inicio is None) != (args.fim is None):
        argumentos.error("informe --inicio e --fim juntos, ou nenhum dos dois")
    periodo = Periodo(args.inicio, args.fim) if args.inicio else None

    fabrica = criar_fabrica_de_sessoes(criar_engine(carregar_configuracao().database_url))
    try:
        with fabrica() as sessao, sessao.begin():  # commit no fim; rollback se der erro
            resultado = ImportacaoService(ImportacaoRepository(sessao)).importar(args.pasta, periodo)
    except (ErroDeImportacao, ValueError) as erro:  # ValueError: nenhuma data válida para o período
        print(f"ERRO: {erro}")
        print("Nada foi gravado: a base anterior continua no banco.")
        return 1

    p = resultado.periodo
    print(f"Importação {resultado.id_importacao} concluída a partir de {args.pasta}")
    print(f"Período: {p.inicio:%d/%m/%Y} a {p.fim:%d/%m/%Y} ({'informado' if p.informado else 'inferido dos dados'})")
    print(f"Lançamentos do arquivo: {resultado.total_linhas} | inseridos pelo tratamento: {resultado.inseridos} | descartados: {resultado.descartadas} | sinalizados: {resultado.sinalizadas}")
    print(f"Fichas: {resultado.fichas_por_situacao}")
    print("Ocorrências por regra:")
    for regra, n in resultado.ocorrencias_por_regra.items():
        print(f"  {regra}: {n}")
    for aviso in resultado.avisos:
        print(f"AVISO: {aviso}")
    if resultado.inconsistencias:
        print("ATENÇÃO, inconsistências encontradas:")
        for item in resultado.inconsistencias:
            print(f"  {item}")
    else:
        print("Verificação de coerência: OK (toda ficha comunicada está encontrada)")
    return 0


if __name__ == "__main__":
    sys.exit(main())