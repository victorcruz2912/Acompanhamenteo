# ADR-0023: Calcular o percurso de cada ficha num só lugar, com a fila do próximo dia útil e os alertas de fichas

- **Status:** aceita
- **Data:** 2026-12-17
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Em 17/12, o Victor pediu uma mudança de prioridade, com sete pontos:
1. um **filtro por dia** na tela Fichas: as fichas distribuídas ou buscadas no dia (encontradas,
   não encontradas, pendentes e as que chegaram a 5 tentativas), com quem buscou em cada
   tentativa e a prioridade. O filtro combina com os que já existem, e a data da distribuição, a
   da tentativa e a do achado ficam separadas;
2. a **regra da redistribuição**: a ficha não encontrada volta para a fila do próximo dia útil;
   na 5ª tentativa, ou ela é encontrada, ou fica "Não encontrada após 5 dias de busca" e não volta
   mais. Tentativa é um dia em que a ficha foi buscada de fato: vários registros no mesmo dia são
   uma tentativa, e a conferência divergente conta. Fim de semana, folga e dia sem busca não
   contam. A ficha encontrada com conferência conforme não é redistribuída;
3. **alertas com contexto**, em três níveis (URGENTE, Atenção e Informativo), nunca só pela cor,
   com os mais críticos primeiro;
4. uma **regra única**, num lugar só;
5. **nenhuma mudança destrutiva** no banco;
6. **testes** para 11 cenários;
7. trabalho em etapas (análise, plano, implementação e testes), sem quebrar o que já existe e sem
   dados fictícios na implementação.

O sistema **não distribui fichas**. Quem distribui são o chefe (DIS) e os líderes (RED); o
sistema importa o que eles registraram. "Voltar para a fila" quer dizer, então, **calcular** no
fim de cada dia quais fichas voltam no próximo dia útil e **apontar** os registros que fogem da
regra.

Como estava antes desta decisão:
- as tentativas já seguiam a regra 5 (RN-015, em `tratamento.py`), mas a situação, em
  `fichas.py`, era outra conta: encontrada (REC conforme), não localizada (tem PER) e em aberto;
- uma ficha com 5 tentativas sem achar e **sem PER** ficaria "em aberto" para sempre;
- uma busca registrada depois de a ficha ser encontrada não era apontada e aumentava as
  tentativas;
- não havia fila, filtro por dia nem alertas de fichas.

O dicionário não define cinco casos: a 5ª tentativa sem PER, a busca depois do encerramento, o
PER antes da 5ª tentativa, quem vê os alertas de fichas e os feriados.

**Como calcular, num lugar só, a situação de cada ficha em cada dia e avisar a chefia do que
precisa de ação, sem mudar o banco?**

## Fatores de decisão

- **Uma regra só** (ponto 4): a tela, os alertas, o painel, o relatório e a importação nunca
  podem discordar.
- **O dicionário:** regra 5 (tentativa), regra 7 (encontrada) e fluxo, item 7 (o PER vem depois
  de 5 dias de tentativa).
- **Nada é apagado e o banco não muda** (ponto 5 e ADR-0011).
- **A base de verificação** tem "outras inconsistências": a regra precisa tratar casos que a
  base fornecida não tem.
- **Privacidade** (ADR-0018): alertas de fichas não falam de pessoas; os de produtividade, sim.
- **Acessibilidade:** o nível do alerta nunca é dado só pela cor.

## Opções consideradas (onde a regra fica)

1. **Um módulo de serviço que calcula o percurso de cada ficha a partir dos lançamentos.**
2. Uma tabela de fila e situação no banco, atualizada a cada importação.
3. Calcular em cada tela, como antes.

## Decisões

Escolhemos a **opção 1**. O Victor decidiu os casos que o dicionário não define entre opções
apresentadas com uma recomendação: as decisões 1 a 6 do plano, que aparecem abaixo em D2, D3,
D4, D7, D8 e no fim da D5. As demais detalham o pedido.

### D1. A regra única: `backend/services/percurso.py`

O percurso acompanha a ficha dia a dia, com os lançamentos válidos até uma data de referência:

| No dia da tentativa | Resultado |
|---|---|
| REC conforme | **Encontrada**: a busca é encerrada e a ficha não volta para a fila |
| Sem REC conforme, da 1ª à 4ª tentativa | **Pendente**: volta para a fila do próximo dia útil |
| Sem REC conforme na 5ª tentativa | **Não encontrada após 5 dias de busca**: encerrada (D2) |
| PER registrado antes da 5ª tentativa | Encerrada pelo registro do chefe (D4) |

- **Tentativa:** um dia com RED, REC ou DEV válidos da ficha. Vários registros no mesmo dia (um
  repasse, uma conferência divergente seguida de devolução) são **uma** tentativa, e a
  divergente conta. Só contam os dias com registro de busca: os de fim de semana já foram
  descartados (RN-005), e folga, feriado ou dia sem busca não viram tentativa. Nenhum dia de
  trabalho é inventado.
- **Fila do próximo dia útil:** as fichas pendentes no fim do dia.
- **Situação num dia escolhido:** o mesmo cálculo, com os lançamentos até o fim desse dia
  (decisão 5 do modelo de dados: a situação é calculada, e não guardada).
- **O 5** vem de `TENTATIVAS_PARA_PER` (`parametros.py`).
- **Quem usa:** a situação das fichas (`fichas.py`, que alimenta os indicadores, o painel e o
  relatório), a tela Fichas (`consulta_de_fichas.py`), os alertas (`alertas.py`) e a importação
  (RN-015 e RN-025, em `tratamento.py`). As três situações continuam com os mesmos valores
  (encontrada, não localizada e em aberto); na tela, elas aparecem como Encontrada, Não
  encontrada e Pendente.

### D2. A 5ª tentativa sem localização encerra a ficha, mesmo sem o PER (decisão 1)

- A ficha fica "Não encontrada após 5 dias de busca" no dia da 5ª tentativa, e um alerta avisa
  que falta registrar o PER até que ele seja registrado.
- **Pergunta 8:** essa ficha conta como **não atendida** na data da 5ª tentativa (antes, só
  contava com o PER). Na base fornecida nenhum número muda: as 5 fichas que chegaram à 5ª
  tentativa sem localização receberam o PER no mesmo dia.

### D3. A busca depois do encerramento é sinalizada: RN-025 (decisão 2)

- A RED, o REC ou a DEV registrados num dia depois do encerramento (encontrada, 5ª tentativa ou
  PER) são **sinalizados** na importação. Não contam como tentativa e não devolvem a ficha para a
  fila.
- Aparecem na qualidade da base (pergunta 4) e num alerta de Atenção no dia. Como todo registro
  sinalizado, continuam contando na produção de quem buscou (pergunta 1).
- **Exceção:** se essa busca trouxe um REC conforme depois de um encerramento **sem**
  localização, a ficha passa a ser encontrada. A regra 7 define "encontrada", e esconder um achado
  real seria pior. O dia continua sem contar como tentativa.
- Na base fornecida: nenhuma ocorrência.

### D4. O PER antes da 5ª tentativa vale (decisão 3)

- Vale o registro do chefe: a ficha é encerrada como não localizada no dia do PER. A RN-015
  continua sinalizando o registro, e um alerta de Atenção mostra o caso.
- Na base fornecida: a F00085, com 2 de 5 tentativas.

### D5. A tela Fichas ganha o filtro por dia, abas novas e as tentativas (decisão 6)

- **Campo "Dia"**, com os dias que têm lançamento na base. Sem dia escolhido, a tela mostra a
  situação no fim da base, como antes, e um aviso leva aos alertas do último dia.
- **Abas:** Todas, Encontradas, Pendentes, Não encontradas e "Com 5 tentativas". As pendentes e as
  encerradas sem localização deixam de ficar juntas.
- **No fim da base:** a prioridade, a situação com o motivo, as tentativas ("3 de 5", e cada uma
  com a data, quem buscou e o resultado), a data da distribuição, quando e por quem foi encontrada.
- **Num dia escolhido:** as fichas distribuídas, buscadas ou com PER no dia, e as que estavam na
  fila e não foram buscadas, se o núcleo trabalhou no dia. Cada uma mostra a tentativa do dia,
  quem buscou (com o repasse: "Diego Fontes → Ana Ribeiro") e a situação **no fim daquele dia**.
  Um resumo conta as distribuídas, as buscadas, as encontradas, as que ficam na fila e as
  encerradas sem localização.
- A data da distribuição, a da tentativa e a do achado ficam em colunas separadas.
- O dia, a aba e o número da ficha se combinam. Um dia fora da base ou num fim de semana é
  recusado com uma mensagem que explica o motivo.
- **Nenhuma tela nova:** a lista completa de alertas fica na tela Fichas, no dia escolhido.

### D6. Alertas de fichas: três níveis e um alerta por ficha

| Nível | Quando | Como aparece |
|---|---|---|
| URGENTE | Ficha **urgente** que vai para a 5ª tentativa (vem primeiro), não foi encontrada no dia, foi encerrada sem localização, ficou na fila sem busca ou foi distribuída e não buscada | Vermelho forte, ícone, rótulo "Urgente" e título em maiúsculas; os campos Ficha, Situação, Tentativa e Próxima ação (ou Atenção) |
| Atenção | Ficha normal que vai para a 5ª tentativa ou foi encerrada sem localização; e os registros fora da regra: PER antes da 5ª tentativa, falta do PER, ficha na fila sem busca num dia de trabalho e busca depois do encerramento (RN-025) | Laranja, ícone e rótulo "Atenção" |
| Informativo | Ficha normal não encontrada nas primeiras tentativas (volta para a fila), distribuída e ainda não buscada, e ficha encontrada no dia, mesmo urgente | Discreto, recolhido em "Ver os N alertas informativos" |

- Cada ficha gera **um** alerta no dia, o mais grave. A ordem é: o nível, depois o tipo mais
  grave, depois quem tem mais tentativas, depois o número da ficha.
- As mensagens seguem os exemplos do pedido. "Ficha F00025 não encontrada na tentativa realizada
  em 13/03/2026. Disponível para nova distribuição no próximo dia útil." é o texto de um alerta
  informativo; "FICHA URGENTE NA QUINTA TENTATIVA", com "Atenção: Se não houver localização
  conforme nesta tentativa, a ficha será encerrada como não encontrada após cinco dias de busca.",
  é o de atenção máxima.
- O nível é dado pela cor, pelo ícone e pelo rótulo escrito: nunca só pela cor. O contraste do
  texto foi conferido nos dois temas (no mínimo 4,5:1).

### D7. O perfil Consulta passa a ver o sino, só com os alertas de fichas (decisão 4)

- O sino mostra os alertas **urgentes e de atenção** do último dia com lançamento na base, com o
  link "Ver todos os alertas do dia" para a tela Fichas naquele dia.
- O perfil Consulta vê só essa parte: os alertas de fichas não falam de pessoas. Os alertas de
  produtividade (quem está abaixo do padrão dos colegas) continuam **só para o Gestor**.
- O contador soma os alertas de fichas e, para o Gestor, as pessoas abaixo do padrão.
- Esta decisão substitui, na ADR-0022 (D1), o item "Quem vê" do sino.

### D8. Feriados (decisão 5)

- A base não informa feriados. As mensagens dizem "no próximo dia útil", sem prever a data.
- Um dia útil sem nenhum lançamento no núcleo (pode ter sido feriado) não gera o alerta de ficha
  sem busca, e o filtro "Dia" só oferece os dias com lançamento.

## Prós e contras das opções

### Opção 1: um módulo que calcula o percurso (escolhida)

- ✅ Uma fonte da verdade, os lançamentos: não há nada a manter sincronizado.
- ✅ Sem migração e sem apagar nada.
- ✅ Serve para qualquer data de referência: o fim da base ou um dia escolhido.
- ✅ Testável sem banco, com casos montados à mão.
- ❌ É recalculado a cada página. Com centenas de fichas é instantâneo; numa base muito maior,
  valeria guardar o resultado a cada importação.

### Opção 2: uma tabela de fila no banco

- ✅ Leitura mais rápida.
- ❌ Seria uma segunda fonte da verdade, que pode discordar dos lançamentos.
- ❌ Exige migração e precisa ser refeita a cada importação.

### Opção 3: calcular em cada tela

- ✅ Nenhum módulo novo.
- ❌ A regra ficaria repetida, e a tela e o sino poderiam discordar: o contrário do ponto 4.

### D2: encerrar na 5ª tentativa (escolhida) ou só com o PER

- ✅ Encerrar na 5ª é o que o pedido diz, e o dicionário manda registrar o não localizado depois
  de 5 dias de busca.
- ✅ Um PER esquecido não deixa a ficha na fila para sempre; o alerta mostra a pendência.
- ❌ Na pergunta 8, a ficha conta como não atendida antes de o PER existir (documentado).
- Só com o PER: conta apenas o que o chefe registrou, mas um PER esquecido deixaria a ficha
  pendente para sempre, contra a regra de que ela não volta mais para a fila.

## Consequências

- **Positivas:**
  - a tela, o sino, o painel, o relatório e a importação usam a mesma conta;
  - a chefia vê, dia a dia, o que aconteceu com cada ficha e o que precisa de ação, com o motivo;
  - nenhuma tabela, coluna ou migração mudou, e nada foi apagado;
  - na base fornecida, as respostas do desafio não mudaram (80 encontradas, 6 não localizadas,
    12 em aberto; as contagens de ocorrências por regra são as mesmas).
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - o sistema não distribui fichas nem as atribui a pessoas; ele calcula a fila a partir do que
    foi registrado. Distribuir dentro do sistema seria outro produto (melhoria futura);
  - feriados não são conhecidos (D8);
  - cada página recalcula o percurso de todas as fichas (opção 1);
  - a base fornecida não tem casos da RN-025 nem da 5ª tentativa sem PER: eles são comprovados
    por testes com casos montados à mão.
- **Como cumprir:**
  - qualquer regra nova sobre tentativas, encerramento ou fila entra em `percurso.py`, nunca numa
    tela;
  - um tipo novo de alerta precisa de uma regra decidida e do seu lugar em `ORDEM_DOS_TIPOS`.

## Referências

- Código: `backend/services/percurso.py`, `alertas.py`, `consulta_de_fichas.py`, `fichas.py`,
  `tratamento.py` (RN-015 e RN-025), `indicadores.py` (pergunta 8), `telas.py` e
  `acompanhamento_service.py`; `frontend/paginas/fichas.html`, `_macros.html` e `base.html`;
  `frontend/css/estilo.css`.
- Testes: `tests/unitarios/test_percurso.py` (os cenários da regra), `test_alertas.py`,
  `test_consulta_de_fichas.py`, `test_tratamento.py` (`test_rn025_...`), `test_indicadores.py`,
  `test_telas.py` e `test_acompanhamento_service.py`; `tests/rotas/test_acompanhamento_rotas.py`;
  `tests/integracao/test_base_fornecida.py` (o dia 13/03).
- Dicionário: regras 1, 5 e 7 e o fluxo, item 7.
- ADRs 0010, 0011, 0015, 0018, 0021 e 0022.
