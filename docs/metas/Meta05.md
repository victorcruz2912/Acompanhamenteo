# Meta 05: pergunta 3, quem está fora do padrão do grupo

- **Período:** 15 e 16/12/2026
- **Branch:** `meta/05-alertas`
- **Status:** concluída

## Objetivo

Responder à pergunta 3 com uma regra de disparidade configurável, que considere o contexto antes
de sinalizar alguém e que diga "não há dados suficientes" quando não houver base para comparar.

## O que foi feito

- **Análise da base antes da regra:** contagem das tentativas e das encontradas de cada buscador,
  por área. Ela mostrou que a área pesa mais do que a pessoa: 72% de acerto na Área 1 e 23% na Área 2.
- **Decisões** (todas tomadas pelo Victor, com as alternativas e os números da base):
  [ADR-0016](../adr/0016-regra-de-disparidade.md),
  [ADR-0017](../adr/0017-comparar-com-os-colegas-e-separar-os-minimos.md) e a seção 4.1 de
  [regras-de-negocio.md](../regras-de-negocio.md):
  - métrica: encontradas ÷ esperadas pela taxa dos **colegas** em cada área (ADR-0017);
  - grupo: todos os buscadores; líderes e chefe fora da comparação, com o motivo;
  - limite: 40%, nos dois sentidos;
  - mínimos separados (ADR-0017): 10 tentativas da pessoa, 10 tentativas dos colegas na área e
    3 pessoas no grupo.
- **Parâmetros novos** em `backend/config/parametros.py`: `FUNCAO_BUSCADOR`,
  `LIMITE_DE_DISPARIDADE`, `MINIMO_DE_TENTATIVAS_DA_PESSOA`, `MINIMO_DE_TENTATIVAS_DA_AREA` e
  `MINIMO_DE_PESSOAS`.
- **Cálculo:** `backend/services/disparidade.py`, sem Flask e sem banco, com frações exatas.
  O `IndicadoresService` ganhou `disparidade()`, com o mesmo filtro de período dos outros indicadores.
- **Testes:** 25 novos, 178 no total. Cobertura do `disparidade.py`: 100%. Os testes cobrem:
  - casos calculados à mão, com a conta no comentário, incluindo os limites exatos (0,60 e 1,40);
  - que a pessoa não entra na taxa com que é comparada, e que os dois mínimos são independentes;
  - o efeito da área (quem busca na área difícil não é sinalizado por isso);
  - o que é uma tentativa (REC divergente e conforme no mesmo dia, repasse, sem buscador);
  - os três casos de "dados insuficientes" e a área sem taxa dos colegas;
  - a base fornecida (período inteiro e semana 2);
  - a igualdade entre o resultado lido do banco e o calculado dos CSVs.

## Problemas encontrados e soluções

- **A taxa por hora, usada na pergunta 2, culpava a pessoa pela área.** O C02 buscou 14 de 20 vezes
  na Área 2 e ficaria no limite do alerta. Solução: comparar as encontradas com as esperadas pelas
  áreas onde a pessoa buscou (ADR-0016, D1).
- **Uma busca isolada numa área pouco usada podia impedir a comparação de todo o grupo.** Com um
  filtro curto, uma área com 2 tentativas não tem uma taxa confiável. Solução: as tentativas numa
  área sem o mínimo ficam fora da conta, e o resultado informa quantas foram.
- **A razão exibida com poucos dados parecia uma conclusão.** Solução: com dados insuficientes, a
  razão não é exibida; as contagens continuam, para mostrar por que faltam dados.
- **Os testes novos passaram de primeira.** Para conferir que eles realmente testam a regra, o limite
  foi trocado de propósito (`<=` por `<`): dois testes falharam, como deviam, e a troca foi desfeita.
- **A própria pessoa entrava no padrão com que era comparada** (ADR-0016). Na revisão, o Victor
  notou que isso mudava o resultado do C03: 1,33 com ele na taxa, 1,48 sem ele. Quem se destaca
  puxava o padrão na sua direção e escondia o próprio desvio. Solução: a taxa de cada área passou a
  ser a dos colegas (ADR-0017, que substitui em parte a ADR-0016). Com isso, o C03 passa a ser
  sinalizado acima do padrão. Uma checagem de propósito (colocar a pessoa de volta na taxa) fez
  9 testes falharem, como deviam.
- **Um mínimo só servia a duas perguntas** ("a pessoa buscou o bastante?" e "a taxa da área vale?").
  Solução: dois parâmetros, um para cada pergunta (ADR-0017).
- **A seção 4.1 de `regras-de-negocio.md` tinha ficado no meio da seção 4**, separando a tabela dos
  indicadores dos casos-limite dela. Foi movida para depois dos casos-limite.
- **O texto exato da pergunta 3 não está no repositório** (fica nas orientações aos participantes).
  A regra seguiu a descrição registrada na ADR-0015 e no planejamento. Ponto a conferir na Meta 08.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 178 testes aprovados |
| Pergunta 3, base inteira | Área 1: 71,9% (41 de 57); Área 2: 23,0% (31 de 135). C01 (0,42) e C08 (0,41) abaixo do padrão; C03 (1,48) acima; os demais buscadores dentro; C09, C10 e C11 fora da comparação |
| Pergunta 3, semana 2 | C01, C02, C04 e C08 com dados insuficientes; C03 e C06 acima do padrão |

Os valores esperados completos estão em `tests/integracao/test_indicadores_base_fornecida.py`.

## Próximos passos

- **Meta 06:** controle de acesso (ADR-0018).
- **Meta 07:** a tela da pergunta 3, com a tabela completa, a conta por área e o aviso de que o
  alerta não avalia o desempenho.
