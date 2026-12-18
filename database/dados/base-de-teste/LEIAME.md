# Base de teste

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
| Período | 04/05/2026 a 24/05/2026 (3 semanas) |
| Equipe | 12 pessoas: 9 buscadores, 2 líderes e 1 chefe (outros códigos e nomes fictícios) |
| Folgas | segunda, quarta ou sexta |
| Férias | um líder por 3 dias (o chefe cobre) e um buscador na última semana |
| Entrada no meio do período | um buscador começa na quarta-feira da semana 2 |
| Lançamentos | 1111 linhas em `producao.csv` |

## Resultado esperado (calculado pela simulação, sem usar o sistema)

| Fichas | Quantidade |
|---|---|
| Total | 145 |
| Encontradas | 114 |
| Não encontradas (encerradas sem localização) | 13 |
| Em aberto no fim do período | 18 |

Dia útil sem lançamento e sem ausência (pergunta 7): C21 em 11/05/2026, por causa da folga com a data
em outro formato (abaixo).

## Inconsistências plantadas em `producao.csv`

| Linha(s) | Regra | O que foi plantado |
|---|---|---|
| 224 | RN-001 | Código " red" (espaço e minúsculas) numa RED |
| 523 | RN-001 | Código "Enc " num encaminhamento |
| 4 | RN-002 | Data dd/mm/aaaa numa distribuição |
| 490 | RN-002 | Data dd/mm/aaaa num REC conforme |
| 739 | RN-003 | Comunicado copiado (linha idêntica) |
| 1034 | RN-003 | Devolução copiada (linha idêntica) |
| 2 | RN-004 | RED repetida em 30/04/2026, antes do período |
| 1112 | RN-004 | DEV repetida em 03/06/2026, depois do período |
| 360 | RN-005 | REC conforme repetido no sábado 09/05/2026 |
| 57, 214 | RN-010 | Dois registros diferentes com o mesmo id_lancamento |
| 1107 | RN-013 | ENC da ficha F00322 apagado: o comunicado fica sem encaminhamento |
| 548 | RN-014 | Uma RED da ficha F00257 marcada como URGENTE; as outras linhas dizem NORMAL |
| 453 | RN-015 | PER da ficha F00239 registrado na 3ª tentativa (o fluxo pede 5, e a última de um líder) |
| 320, 321 | RN-016 e RN-025 | Ficha F00210, já encontrada, buscada e encontrada de novo no dia útil seguinte |
| 507 | RN-017 | DEV registrada pelo buscador C22, e não por um líder, sem ausência que justifique |
| 874 | RN-018 | DEV registrada de novo 4 minutos depois |
| 1079 | RN-018 | Comunicado registrado de novo no dia útil seguinte |
| 512 | RN-019 | DEV com o buscador C29, antes da data de início dele |
| 853 | RN-019 | REC conforme com o buscador C81, que não existe no cadastro |
| 1095 | RN-019 | DEV com o buscador C23, que estava de folga |
| 167 | RN-020 | REC divergente às 08:15, antes da RED do dia |
| 571 | RN-020 | DEV sem hora |
| 929 | RN-020 | REC conforme às 18:20, depois do expediente |
| 1096 | RN-021 | RED da ficha F00309 em 22/05/2026 apagada: o dia fica só com a DEV |
| 240 | RN-022 | REC conforme numa área diferente da RED do dia |
| 649 | RN-023 | ENC registrado por C30, que estava de férias |
| 968 | RN-023 | COM registrado por C81, que não existe no cadastro |
| 443 | RN-024 | ENC com a data 32/05/2026 |
| 783 | RN-024 | Código RDX, que não existe |
| 873 | RN-024 | DEV sem o número da ficha |
| 372, 425 | RN-025 | Ficha F00215 não achada na 5ª tentativa, sem o PER, e buscada de novo no dia útil seguinte |
| 504 | nenhuma (alerta da ADR-0023) | Ficha F00227 não achada na 5ª tentativa e sem o PER: o sistema a encerra e avisa que falta o registro |

## Avisos esperados nas tabelas de apoio

- colaboradores.csv, linha 8: jornada_diaria_h desconsiderado(s)
- ausencias.csv, linha 10: ignorada
- ausencias.csv: C29 em 2026-05-15 repetida
- ausencias.csv: C81 em 2026-05-07 não existe no cadastro

O teste `tests/integracao/test_base_de_teste.py` confere, linha a linha, que a importação aplica
exatamente essas regras e chega à mesma situação de cada ficha.
