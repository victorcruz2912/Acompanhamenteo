# ADR-0022: Sino de alertas no topo e cartão de buscas no lugar do tempo médio

- **Status:** aceita. Em D1, o item "Quem vê" foi **substituído em parte pela
  [ADR-0023](0023-percurso-da-ficha-fila-e-alertas.md)**: o perfil Consulta passa a ver o sino, só
  com os alertas de fichas; os alertas de produtividade continuam só para o Gestor.
- **Data:** 2026-12-17
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Ao conferir as telas da [ADR-0021](0021-cinco-telas-e-painel-de-produtividade.md), o Victor
aprovou o painel e pediu dois ajustes:
1. **tirar do painel o tempo até encontrar** ("31 h"), mantendo as informações de baixo (em qual
   busca as fichas foram encontradas);
2. **um sino no topo** que avise quando a produtividade de uma pessoa está abaixo.

O sino precisa de uma regra: o que é "abaixo", em qual período e para quem.

**Como avisar a chefia, de qualquer tela, sem criar uma regra nova e sem julgar ninguém?**

## Fatores de decisão

- **Nenhuma regra nova de cálculo:** "abaixo do padrão" já está definido na pergunta 3 (ADRs 0016
  e 0017), com o limite e os mínimos em `parametros.py`.
- **O alerta não avalia ninguém** (ADR-0016): ele vem com os números e com o aviso.
- **Privacidade** (ADR-0018): comparar pessoas é um dado sensível, só para o perfil Gestor.
- **Funcionar com a base fornecida e com a base de verificação**, que tem outros valores.

## Opções consideradas (período do sino)

1. **O período todo da base**: o mesmo do painel ao abrir e do relatório sem filtro.
2. A última semana da base.
3. O período escolhido na tela que está aberta.

O que cada opção mostraria na base fornecida, com a conta da pergunta 3 e os mínimos da ADR-0017:

| Período | Abaixo do padrão | Buscadores com dados insuficientes |
|---|---|---|
| Período todo (02/03 a 15/03) | Ana Ribeiro e Hugo Campos (3 encontradas cada; o esperado era 7,2) | nenhum |
| Última semana (09/03 a 15/03) | ninguém | 4 dos 8 (menos de 10 tentativas na semana) |

## Decisões

### D1. O sino avisa quem está abaixo do padrão dos colegas, no período todo da base

- **Regra:** a da pergunta 3, sem mudança. A pessoa está abaixo quando encontrou 60% ou menos do
  que se esperava pela taxa dos colegas nas mesmas áreas (`LIMITE_DE_DISPARIDADE` e os mínimos,
  em `parametros.py`).
- **Só "abaixo" vira alerta.** Estar acima do padrão não é um problema a avisar. O painel
  continua mostrando os dois casos em "Buscas por pessoa", como na ADR-0021.
- **Período:** sempre o período todo da base importada (opção 1). O sino escreve esse período,
  para não ser confundido com o período escolhido na tela.
- **Quem vê:** só quem tem a permissão de ver a disparidade (o Gestor). Para o Consulta, o sino
  não aparece e nem é calculado. Sem base importada, também não há sino.
- **O que mostra:** um contador com o número de pessoas. Ao abrir, aparece cada pessoa, em ordem
  alfabética (não é uma classificação), com o texto "Encontrou N fichas; pela taxa dos colegas
  nas mesmas áreas, o esperado era X." e o link para a tela dela. No fim vêm o aviso da ADR-0016
  e o link para o cálculo no relatório.
- **Onde:** no topo de todas as telas, ao lado das ferramentas. É um elemento `<details>`, que
  abre e fecha sem JavaScript; o JavaScript só o fecha ao clicar fora ou com Esc. Nada de script
  ou estilo dentro do HTML (política de conteúdo da ADR-0018).

### D2. O cartão "Tempo até encontrar" vira "Buscas até encontrar"

- O tempo médio ("31 h") sai do painel. O cartão mostra em qual busca as fichas foram
  encontradas, da 1ª à "5ª ou depois", e destaca o percentual encontrado já na 1ª busca (59% na
  base fornecida).
- O tempo médio continua calculado e aparece no relatório, no assunto "Solicitações atendidas e
  não atendidas" (ADRs 0010 e 0015).
- Esta decisão substitui a linha "Tempo até encontrar" da tabela de cartões da ADR-0021 (D2).

## Prós e contras das opções

### Opção 1: o período todo da base (escolhida)

- ✅ Com mais dados, a comparação vale: os mínimos da ADR-0017 são alcançados.
- ✅ É o período do painel ao abrir e do relatório sem filtro, então os nomes batem nos três.
- ✅ Usa uma regra já testada: não há nada novo para a comissão conferir.
- ❌ Não destaca uma queda recente. Quem foi bem na primeira semana e mal na segunda pode não
  aparecer. Para isso existem a "Última semana" no painel e a "Evolução semana a semana" no
  relatório.

### Opção 2: a última semana

- ✅ Mais atual.
- ❌ Na base fornecida, o sino nunca tocaria: metade dos buscadores fica com dados insuficientes.
  Justamente quem buscou pouco sairia do alerta.

### Opção 3: o período da tela aberta

- ✅ Acompanha o que a pessoa está olhando.
- ❌ O mesmo sino mostraria pessoas diferentes em cada tela. Num período curto, cai no problema
  da opção 2.

## Consequências

- **Positivas:**
  - o Gestor vê, de qualquer tela, quem precisa de atenção, com o motivo e o caminho até o
    cálculo;
  - nenhuma regra, tabela ou migração mudou;
  - o painel fica mais simples.
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - cada página do Gestor refaz a comparação. A base é lida do banco uma vez por requisição
    (`controllers/apoio.py` a guarda em `g`). Numa base muito maior, valeria guardar o resultado
    a cada importação;
  - o tempo médio até encontrar deixa de aparecer de relance; está a um clique, no relatório.
- **Como cumprir:** um alerta novo no sino precisa vir de uma regra já decidida. Se não vier,
  ele exige uma ADR.

## Referências

- `backend/services/telas.py` (`sino` e `_cartao_buscas`), `acompanhamento_service.py`
  (`sino`), `backend/controllers/sino_controller.py`, `controllers/apoio.py` e
  `backend/server/paginas.py`.
- `frontend/paginas/base.html`, `produtividade.html` e `_icones.html`;
  `frontend/css/estilo.css`; `frontend/javascript/interface.js`.
- Testes: `tests/unitarios/test_telas.py`, `test_acompanhamento_service.py` e
  `test_acompanhamento.py`; `tests/rotas/test_acompanhamento_rotas.py`.
- ADRs 0010, 0015 a 0018 e 0021.
