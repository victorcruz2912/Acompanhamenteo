# Meta 04: indicadores das perguntas do desafio

- **Período:** 14/12/2026
- **Branch:** `meta/04-indicadores`
- **Status:** concluída

## Objetivo

Calcular os indicadores das perguntas 1, 2 e 4 a 8, com regras explícitas e testadas, que deem
o mesmo resultado com a base lida do banco e com a base tratada direto dos CSVs.

## O que foi feito

- **Definições** de cada indicador, com as alternativas avaliadas:
  [ADR-0015](../adr/0015-definicoes-dos-indicadores.md) e a seção 4 de
  [regras-de-negocio.md](../regras-de-negocio.md).
- **Cálculos**, sem Flask e sem banco:
  - `backend/services/jornada.py`: dias úteis, dias e horas disponíveis, semanas;
  - `backend/services/horas_de_busca.py`: intervalos de busca, união sem almoço e divisão do tempo
    entre fichas simultâneas;
  - `backend/services/indicadores.py`: os indicadores.
- **Coordenação:** `backend/services/indicadores_service.py`, com os filtros, a base ausente e a
  comparação padrão (semana 1 × semana 2).
- **Leitura do banco:** `backend/repositories/indicadores_repository.py`. Ele remonta a base no
  mesmo formato que a importação produz.
- **Parâmetros novos:** `DIAS_UTEIS`, `MINUTOS_DE_ALMOCO` e `ACOES_SEM_PROBLEMA`. A RN-005 passou a
  usar `DIAS_UTEIS`, para que "dia útil" tenha uma definição só.
- **Testes:** 66 novos, 153 no total. Cobertura do backend: 99%. Os testes cobrem:
  - casos calculados à mão, com a conta no comentário;
  - a base fornecida, com as horas conferidas por um segundo cálculo, minuto a minuto;
  - a igualdade entre os indicadores lidos do banco e os calculados dos CSVs;
  - filtros inválidos.
- **Bases com problemas de propósito** (as da Meta 03): os indicadores rodam em todas. Uma pessoa
  com expediente inválido aparece com horas "não calculáveis", contada à parte.

## Problemas encontrados e soluções

- **Somar o tempo de cada ficha contava o mesmo minuto várias vezes.** Um buscador fica com várias
  fichas ao mesmo tempo, e o C06 teria 247 h de busca numa jornada de 64 h. Solução: união dos
  intervalos (pergunta 5) e divisão de cada minuto entre as fichas da pessoa (pergunta 6), na ADR-0015.
- **Repasse sem hora.** Na exploração inicial, o repasse sem hora da F00077 fazia o tempo do dia
  inteiro ir para quem estava com a ficha de manhã. Solução: quando um evento de busca da ficha no
  dia não tem hora, a busca daquele dia é "indeterminada", fica fora das horas e é contada à parte.
- **Arredondar no meio da conta distorcia o resultado.** A variação saía -50,1% em vez de -50%, e um
  percentual saía 70,4% em vez de 70,3%. Solução: as contas usam frações exatas, e só o resultado
  final é arredondado.
- **O `round()` do Python arredonda empates para o número par** (-6,25 → -6,2). Isso confundiria
  quem confere à mão. Solução: arredondamento escolar (o 5 sobe).
- **Um valor esperado calculado errado à mão.** Num teste de totais, a equipe tinha 40 h em 02/03,
  e não 48 h, porque um buscador ainda não tinha entrado. O erro estava no teste, e não no código.
  É por isso que cada caso calculado à mão é conferido executando o teste.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 153 testes aprovados |
| Pergunta 4 (base fornecida) | 40 de 695 linhas com problema (5,8%): 15 descartadas, 16 sinalizadas, 9 corrigidas |
| Pergunta 5 | Buscadores: 391,23 h em busca de 496 h disponíveis (78,9%); equipe: 427,6 h de 712 h (60,1%) |
| Pergunta 7 | C02 em 10/03 e C07 em 11/03 |
| Pergunta 8 | 80 atendidas (todas comunicadas), 6 não atendidas e 12 em aberto; tempo médio das encontradas 30,95 h, e 39,46 h incluindo as em aberto |

Os valores esperados completos estão em `tests/integracao/test_indicadores_base_fornecida.py`.

## Próximos passos

- **Meta 05:** regra de disparidade da pergunta 3 (ADR-0016) e o alerta de "dados insuficientes".
- **Meta 07:** telas e filtros que exibem estes indicadores.