# Meta 07: telas de acompanhamento, relatórios, filtros e acessibilidade

- **Período:** 16 e 17/12/2026
- **Branch:** `meta/07-interface`
- **Status:** concluída

## Objetivo

Dar aos chefes uma ferramenta para acompanhar a produtividade e apoiar a tomada de decisão: um
painel que uma pessoa leiga entenda de relance, a produção de cada operador, a situação de cada
ficha, o relatório de rotina e a importação da base pela tela. Tudo acessível, respeitando os
perfis da Meta 06 e respondendo às 8 perguntas do desafio.

## O que foi feito

- **Cinco telas, num menu** ([ADR-0021](../adr/0021-cinco-telas-e-painel-de-produtividade.md)),
  pedidas pelo Victor depois de usar a versão anterior (ver os problemas encontrados):
  - **Acompanhar produtividade** (página inicial): cinco cartões, cada um responde a uma
    pergunta da chefia: fichas encontradas por dia, fichas ainda em busca (pendências), em qual
    busca as fichas foram encontradas, resultado por área e as buscas de cada pessoa. Atalhos de
    período (período todo, última semana, último dia) e outras datas. Para o Gestor, quem está
    fora do padrão dos colegas, com o link para o cálculo;
  - **Operadores**: só os nomes; ao escolher um, a produção da pessoa no período;
  - **Fichas**: cada ficha com a situação, quando foi encontrada e quem a encontrou, com abas e
    busca pelo número;
  - **Importar dados**: os 4 CSVs pela tela, só o Gestor (permissão nova `importar`), direto,
    com o resumo do tratamento ([ADR-0020](../adr/0020-telas-de-acompanhamento.md), D5). Depois,
    virou a tela **Bases** (abaixo);
  - **Relatório**: o gerador (abaixo), com o visual novo.
- **Ajustes pedidos pelo Victor na conferência**
  ([ADR-0022](../adr/0022-sino-de-alertas-e-cartao-de-buscas.md)):
  - um **sino no topo** de todas as telas, só para o Gestor, que avisa quem está abaixo do padrão
    dos colegas no período todo da base. Mostra o número de pessoas, os números de cada uma, o
    link para a pessoa e o aviso de que o alerta não avalia ninguém;
  - o cartão "Tempo até encontrar" perdeu o tempo médio e virou **"Buscas até encontrar"**. O
    tempo médio continua no relatório;
  - o **Relatório** passou a levar direto ao resultado (ver os problemas encontrados).
- **O percurso das fichas e os alertas de fichas**
  ([ADR-0023](../adr/0023-percurso-da-ficha-fila-e-alertas.md)), pedidos pelo Victor em 17/12, com
  as decisões dele sobre o que o dicionário não define:
  - `percurso.py`: **a regra única** das tentativas, do encerramento e da fila do próximo dia útil.
    A ficha não encontrada volta para a fila; a 5ª tentativa sem localização a encerra como "não
    encontrada após 5 dias de busca", mesmo sem o PER; o PER antes da 5ª vale. A situação das
    fichas (indicadores, painel e relatório), a tela Fichas, os alertas e a importação usam essa
    mesma conta;
  - **RN-025:** a busca registrada depois do encerramento é sinalizada e não conta como tentativa
    (exceção: o REC conforme depois de um encerramento sem localização torna a ficha encontrada);
  - **tela Fichas:** o filtro **Dia** (as fichas do dia, a tentativa do dia, quem buscou e a
    situação no fim do dia, com um resumo), as abas Pendentes, Não encontradas e "Com 5 tentativas"
    e, no fim da base, a prioridade, as tentativas e a data da distribuição;
  - **alertas de fichas** (`alertas.py`): três níveis (URGENTE, Atenção e Informativo), um por
    ficha, do mais grave para o menos grave, com ícone e rótulo além da cor;
  - **sino:** os alertas urgentes e de atenção do último dia, para os dois perfis; os de
    produtividade continuam só para o Gestor;
  - nenhuma tabela, coluna ou migração mudou, e as respostas do desafio na base fornecida são as
    mesmas.
- **As bases e a qualidade dos dados na tela**
  ([ADR-0024](../adr/0024-bases-e-qualidade-dos-dados-na-tela.md)), pedidas pelo Victor em 17/12:
  - **tela Bases** (no lugar de "Importar dados", só o Gestor):
    - quantas bases o sistema tem, qual está em uso e qual é a padrão (o parâmetro novo
      `PASTA_DAS_BASES`, `database/dados`);
    - cada subpasta com os 4 CSVs é outra base. "Usar esta base" troca a base em uso, e o envio
      dos 4 CSVs continua;
    - a base em uso é reconhecida pela impressão digital (SHA-256) dos arquivos, gravada desde a
      Meta 03 (`bases.py`);
  - **base de teste** (`database/dados/base-de-teste/`), gerada por simulação
    (`database/seeds/gerar_base_de_teste.py`):
    - outra equipe, 3 semanas de maio de 2026;
    - 32 inconsistências plantadas no arquivo de produção (todas as 19 regras ativas e a ficha sem
      o PER depois da 5ª tentativa) e 4 nas tabelas de apoio;
    - o resultado esperado é calculado sem o sistema e está no `LEIAME.md` da pasta;
  - **tela Qualidade dos dados** (os dois perfis; `qualidade.py`):
    - o que o tratamento fez com a planilha: o resumo, cada regra com o que veio e o que o sistema
      fez, e cada registro tratado (a linha, a ficha, o valor que veio → o valor usado, o motivo);
    - abas Problemas, Descartados, Sinalizados, Corrigidos e Situações válidas, o filtro por regra
      e a busca pela ficha ou pela linha;
    - o CSV com todos os registros, só para o Gestor. Sem a permissão de ver as ausências, o tipo
      da ausência sai do motivo;
  - o menu ficou com seis telas: Acompanhar produtividade, Operadores, Fichas, Qualidade dos
    dados, Relatório e Bases;
  - nenhuma tabela, coluna ou migração mudou.
- **Os números das telas, sem cálculo novo:** `backend/services/acompanhamento.py` junta os
  indicadores existentes do jeito que cada tela precisa; `consulta_de_fichas.py` monta a lista de
  fichas com as regras de `fichas.py`; `telas.py` escreve os textos; `graficos.py` desenha os
  gráficos (SVG feito pelo servidor); `formatacao.py` ganhou os números simplificados (inteiros,
  % sem casas, 1 casa no máximo, durações por extenso).
- **Web:** `acompanhamento_service.py`, os controllers `acompanhamento_controller.py`,
  `importacao_controller.py` e `apoio.py` (o que eles têm em comum), as rotas
  `acompanhamento_routes.py` e as páginas `produtividade.html`, `operadores.html`, `fichas.html`,
  `qualidade.html`, `bases.html` (antes `importar.html`), `entrar.html` e `proibido.html`.
- **Visual:** tema claro no padrão da imagem de referência, com a fonte Poppins (servida pela
  própria aplicação) e ícones em SVG (`_icones.html`); tema escuro e tamanho da letra escolhidos
  pela pessoa (`preferencias.js` e `interface.js`); dicas ao passar o mouse nos gráficos;
  responsivo, do celular (390 px) à tela larga.
- **Gerador de relatório** (decisões do Victor, com as alternativas),
  [ADR-0019](../adr/0019-interface-dos-relatorios.md):
  - um **gerador de relatório**: a pessoa escolhe os filtros, marca os assuntos e gera um relatório
    único, com os pontos de atenção primeiro;
  - a **evolução semana a semana** no lugar da comparação de dois períodos digitados;
  - filtros de período, equipe, pessoa e tipo de atividade;
  - barras em SVG desenhadas pelo servidor; impressão do relatório gerado; CSV de cada tabela.
- **Cálculo:** `indicadores.py` ganhou `semanas_do_periodo` e `evolucao`. A evolução só divide o
  período em semanas e reaproveita a comparação da Meta 04, sem conta nova.
- **Apresentação, sem Flask e sem banco:**
  - `backend/services/relatorios.py`: os assuntos (`SECOES`) e o conteúdo de cada um (resumo,
    gráficos, tabelas, a explicação do cálculo);
  - `relatorios_service.py`: confere os filtros, escolhe os assuntos e aplica a equipe e a pessoa;
  - `formatacao.py`: o padrão brasileiro e o CSV.
- **Web:**
  - `backend/controllers/relatorios_controller.py` e `routes/relatorios_routes.py`:
    `/relatorios/` (o gerador) e `/relatorios/csv/<assunto>/<n>`;
  - a página inicial (`/`) leva ao gerador;
  - `validators/filtros_schemas.py`: o formato dos filtros e dos assuntos;
  - `server/paginas.py`: a data de emissão e o filtro de números brasileiros.
- **Páginas:** `frontend/paginas/` (`base.html`, `_macros.html`, `gerador.html`),
  `frontend/css/estilo.css` (tela e impressão) e `frontend/javascript/imprimir.js`.
- **O repositório dos indicadores passou a vir de `app.extensions`:** na aplicação é o do banco; nos
  testes de rota, um que lê os CSVs fornecidos, sem precisar importar a base no banco de teste.
- **Testes:** 446 novos, 714 no total. Os testes cobrem:
  - os números do painel e dos operadores, com as contas feitas à mão numa base pequena
    (`base_de_acompanhamento`, em `tests/fabricas.py`): situação das fichas, em qual busca cada
    ficha foi encontrada, números de cada dia, áreas, pessoas e os dias de contexto de um período
    curto;
  - o sino: só quem está abaixo do padrão, em ordem alfabética, sempre no período todo, em todas
    as telas do Gestor; sem sino para o Consulta, na página de entrada e sem base importada;
  - os textos das telas (`test_telas.py`), a lista de fichas (`test_consulta_de_fichas.py`), a
    geometria dos gráficos (`test_graficos.py`) e os números simplificados (`test_formatacao.py`);
  - as rotas das cinco telas: o menu com as cinco na ordem, os números com a base fornecida, as
    permissões, os filtros inválidos, a busca de fichas e a tela sem base importada;
  - a importação: o resumo, o período informado, o nome do arquivo ignorado, os envios recusados
    (sem trocar a base) e o limite de tamanho; e uma importação de verdade pela tela no banco de
    teste, conferida à mão e apagada em seguida;
  - cada assunto para o gestor e os 6 do consulta;
  - o 403 dos pontos de atenção (pelo endereço e no CSV) para o consulta;
  - o formulário (assuntos marcados por padrão, volta preenchido, nenhum assunto marcado);
  - cada filtro e cada filtro inválido (código 400, mensagem e nenhum número na tela);
  - o aviso do assunto que não usa um filtro escolhido;
  - o filtro de pessoa nos pontos de atenção (a razão continua sendo a do grupo);
  - a evolução: semanas cortadas, semana 2 × semana 1, três semanas, uma semana só;
  - o formato do CSV (BOM, `;`, vírgula decimal, proteção contra fórmulas);
  - a impressão, a estrutura acessível e a ausência de script e estilo dentro do HTML;
  - o percurso das fichas (`test_percurso.py`), com casos montados à mão para cada cenário pedido:
    encontrada na 1ª tentativa, não encontrada na 1ª, 4 tentativas sem localização, encontrada na
    5ª, não encontrada na 5ª, vários registros no mesmo dia, conferência divergente, ficha
    encerrada que não volta para a fila, fim de semana e feriado, PER antes da 5ª e o REC conforme
    depois do encerramento;
  - os alertas (`test_alertas.py`): cada tipo e nível, os textos, um alerta por ficha e a ordem;
  - a RN-025 (`test_tratamento.py`), a pergunta 8 com a 5ª tentativa sem PER
    (`test_indicadores.py`) e o dia 13/03 da base fornecida (`test_base_fornecida.py`);
  - a tela Fichas num dia: as três datas separadas, a situação daquele dia, os filtros
    combinados, a ordem dos alertas, o dia inválido e o sino dos dois perfis;
  - a base de teste, esperado × obtido (`tests/integracao/test_base_de_teste.py`):
    - os arquivos são os que o gerador produz;
    - cada linha plantada recebe exatamente as ocorrências esperadas, e nenhuma outra tem problema;
    - a situação das 145 fichas, o período, os avisos e a pergunta 7 batem;
    - todas as 19 regras são exercitadas;
  - todas as telas e o relatório completo abrem com a base de teste, nos dois perfis
    (`test_base_de_teste_rotas.py`);
  - a lista de bases (`test_bases.py`): a base padrão e as subpastas, a base incompleta, o
    `LEIAME.md`, a impressão digital (um byte a mais é outra base) e os caminhos sem a parte do
    computador;
  - a qualidade dos dados (`test_qualidade.py`): cada ação na sua aba, o valor que veio e o usado,
    os filtros, o tipo da ausência escondido sem a permissão, o CSV e toda regra do tratamento
    explicada na tela;
  - as rotas das telas Bases e Qualidade dos dados (`test_bases_e_qualidade_rotas.py`): a
    contagem, a base em uso, "Usar esta base", a chave fora da lista recusada, as permissões e o
    CSV.

## Problemas encontrados e soluções

- **O tipo da ausência quase levou junto quem faltou.** A primeira versão do filtro de privacidade
  da tela Qualidade dos dados tirava qualquer parêntese depois de "ausente". Com isso, "Líder de
  equipe ausente (L2)" perdia o "(L2)", que diz quem, e não por quê. Solução: o filtro só vale para
  o texto "estava ausente (tipo)", que é o único com o tipo; um teste confere os dois casos.
- **O botão secundário sumia no tema escuro.** A regra do tema escuro para os botões era mais forte
  que a do botão secundário, e o texto ficava escuro sobre o fundo escuro. Apareceu na conferência
  visual do botão "Baixar todos os registros (CSV)". Solução: uma regra própria para o secundário
  no tema escuro.
- **"17 sinalizadas" na importação e "16" na tela Qualidade dos dados.** As duas contas estão
  certas: a importação conta registros, inclusive a RED inserida pelo tratamento; a pergunta 4
  conta linhas da planilha e mostra a inserida à parte. Solução: as duas contas ficaram explicadas
  em `docs/tratamento-dos-dados.md`, e a tela diz o que é cada número.
- **O id_lancamento repetido (RN-010) aparecia como "desconsiderado".** Os dois registros continuam
  valendo, com a chave própria do sistema. Solução: o valor usado passou a ser "chave própria do
  sistema".
- **A base de teste precisava de um esperado que não viesse do sistema.** Solução: o gerador
  simula o trabalho da equipe e anota, ao plantar cada inconsistência, a regra que deve tratá-la. A
  revisão do gerador, antes da primeira execução, achou dois riscos: plantar um problema numa linha
  de cobertura do chefe e plantar duas inconsistências na mesma pessoa e no mesmo dia, o que
  misturaria as regras. Ele passou a escolher só linhas comuns e a evitar a pessoa e o dia de outra
  inconsistência. Na primeira execução, a comparação esperado × obtido bateu em todas as linhas e
  em todas as fichas.
- **A regra das tentativas estava em dois lugares.** A importação contava as tentativas (RN-015),
  e a situação das fichas tinha a sua própria conta. Uma tela de fila feita por cima poderia
  discordar das duas. Solução: `percurso.py`, usado por todos (ADR-0023, D1).
- **Uma ficha com 5 tentativas sem localização e sem PER ficaria "em aberto" para sempre.** A
  base fornecida não tem esse caso, mas a de verificação pode ter. Solução: a 5ª tentativa
  encerra a ficha, e um alerta avisa que falta o PER (decisão do Victor, ADR-0023, D2).
- **A aba "Não encontradas" misturava as pendentes com as encerradas.** Solução: abas separadas
  (Pendentes e Não encontradas) e a aba "Com 5 tentativas".
- **A situação de um dia passado precisava ser a daquele dia.** A F00052 foi encontrada em 13/03;
  em 12/03, ela estava pendente, com 4 de 5 tentativas. Solução: o percurso é calculado com os
  lançamentos até o fim do dia escolhido, como a decisão 5 do modelo de dados já previa.
- **A base não informa feriados.** Um "próximo dia útil" com data poderia estar errado. Solução:
  as mensagens não preveem a data, e um dia sem nenhum lançamento não gera o alerta de ficha sem
  busca (decisão do Victor, ADR-0023, D8).
- **A ordem de quem buscou num repasse.** Na F00077, em 13/03, a RED da Ana Ribeiro ("ficha
  repassada no meio do dia") não tem hora e vem no arquivo antes da RED das 08:30 do Diego Fontes.
  Pela ordem do arquivo, o repasse sairia invertido. Solução: a ordem segue a hora dos registros, e
  o registro sem hora fica por último, como na premissa "Quem tinha a ficha": Diego Fontes → Ana
  Ribeiro.

- **"A função de gerar relatório não está funcionando."** O relatório era gerado (o servidor
  respondeu 200 às duas tentativas do Victor), mas a página recarregava no topo, com o relatório
  abaixo do formulário, fora da tela, e parecia que nada tinha acontecido. Os testes não pegavam
  o problema, porque conferiam o HTML, e não o que aparece na tela. Solução: o formulário leva
  direto ao resultado (`#resultado`). As mensagens de erro ficam no mesmo lugar, e os links das
  outras telas para o relatório também levam até lá.
- **Linhas enormes na tabela "Resultado por pessoa".** O motivo (até 163 letras) era espremido
  numa coluna estreita, e cada linha ocupava uns 300 px. Solução: os valores curtos ficam numa
  linha só (a tabela rola de lado, dentro da caixa), e o texto longo ganha uma largura mínima. Na
  impressão, a tabela volta a quebrar as linhas para caber na página.
- **Um sino com a última semana nunca tocaria.** Na base fornecida, metade dos buscadores tem
  menos de 10 tentativas na semana (o mínimo da ADR-0017). Solução: o sino olha o período todo da
  base e escreve qual é esse período (ADR-0022).
- **As telas da ADR-0020 eram difíceis de ler.** Ao usá-las, o Victor achou que havia cartões e
  números demais, repetidos e com muitas casas decimais. Ele pediu cinco telas, um painel que um
  leigo entenda e uma tela de fichas. Solução: a ADR-0021. Como os cálculos estavam separados das
  telas, a troca mexeu só na apresentação: nenhuma tabela, regra ou migração mudou.
- **Números com casas demais.** Solução: os números simplificados (D4 da ADR-0021). Os
  percentuais são calculados das contagens, e não de um valor já arredondado, para não arredondar
  duas vezes. Um float como 1,15 é guardado como 1,1499...; lido pelo texto, ele arredonda certo
  para 1,2.
- **Um gráfico de um dia só não diz nada.** Solução: com menos de 5 dias no período, os gráficos
  mostram antes os dias úteis anteriores, mais claros, sem entrar nos números do período.
- **"0 tentativas no período" ao lado de "2 buscas".** O motivo de "dados insuficientes" da
  pergunta 3 contava só as tentativas em áreas com dados dos colegas. Solução: quando parte fica
  fora da conta, a frase mostra os dois números. A regra não mudou.
- **Uma ausência num sábado desalinharia "8 de 10 dias úteis · 2 ausências".** Solução: a tela
  conta só as ausências em dias úteis do período.
- **Por área, o painel mostra 73% e o relatório, 71,9%.** Os dois estão certos: o painel conta as
  buscas de todas as pessoas, e a pergunta 3 conta só os buscadores (o grupo comparado). A
  diferença ficou explicada na ADR-0021 e nas regras de negócio.
- **Código que sobrou das telas retiradas** (a soma por grupo da tela Comparar, a variação
  percentual do painel do dia, as colunas lado a lado). Solução: removido, porque nunca chegou a
  ser entregue; o cálculo de comparação da Meta 04 continua.
- **O navegador sem janela (usado para conferir as telas) não abre com menos de 500 px.** Para
  ver o celular (390 px), as telas foram abertas dentro de um quadro de 390 px.
- **Uma tela só não bastava.** Ao ler o material do desafio, o Victor viu que ele pede uma
  ferramenta de acompanhamento "dia a dia" e "onde há pendências", que compare "períodos ou
  grupos". Solução: as telas da ADR-0020. Como os cálculos estavam separados das telas, as novas
  só juntam indicadores que já existiam; o % em busca por função da tela de grupos bate com o da
  jornada (78,9%, 26,7% e 0,0%).
- **O fim da base é um domingo.** Abrir o painel no último dia do período mostraria um dia sem
  produção. Solução: o painel abre no último dia com algum lançamento válido.
- **A importação pela tela gravaria como origem uma pasta temporária**, apagada logo depois.
  Solução: a origem registra quem enviou ("enviada pela tela por chefe").
- **O teste da importação não podia trocar a base do banco de teste**, porque outro teste espera
  o banco sem base. Solução: o repositório da importação também vem de `app.extensions`, e o teste
  de rota usa um falso; a importação de verdade pela tela foi conferida à parte e o banco foi
  limpo depois.

- **A primeira versão foi recusada.** Ela tinha uma página por pergunta do desafio. O Victor a viu
  e decidiu que organizar a tela pelas perguntas não serve a quem acompanha a produtividade.
  Solução: o gerador de relatório. Como os cálculos e a apresentação de cada assunto estavam
  separados das páginas, a troca mexeu só na organização (service, controller e telas), e os
  números continuaram os mesmos. A relação assunto → pergunta ficou na ADR-0019, para a comissão.
- **Sem os dois campos de período, a pergunta 2 perderia a comparação.** Solução: a evolução semana
  a semana, que, com a base inteira, já mostra a semana 2 × semana 1 sem a pessoa fazer nada.
- **Um filtro escolhido podia ser ignorado calado** (a equipe não vale para as solicitações, por
  exemplo). Solução: a seção diz qual filtro não usa.
- **Testes que passariam por engano.** Com "/" redirecionando ao gerador, os testes da Meta 06 que
  esperavam um 302 para "sem sessão" continuariam passando com a sessão ativa. Eles passaram a usar
  uma página protegida que responde 200 a quem entrou.
- **A política de conteúdo da Meta 06 bloqueia `style="..."` e `<script>` no HTML.** Os gráficos
  precisavam de larguras variáveis. Solução:
  - a largura vai como atributo do SVG (`width="21%"`), que não é estilo;
  - as cores vêm de classes do CSS;
  - o botão de imprimir é ligado por um arquivo `.js`.
- **O mesmo número aparecia em três lugares** (tela, CSV, impressão), com risco de divergir.
  Solução: uma única estrutura `Tabela` gera os três; só a escrita muda (padrão brasileiro na tela,
  formato de planilha no CSV).
- **Um filtro de pessoa podia mudar o resultado da pergunta 3**, se a comparação fosse refeita só
  com a pessoa. Solução: o filtro escolhe as linhas depois do cálculo; um teste confere que a razão
  do C03 continua 1,48.
- **As situações das fichas chegavam como códigos** (`nao_localizada`). Foram traduzidas na tela e
  no CSV.
- **Um teste falhou por causa do módulo `csv`**, que escreve `""` numa linha com uma única célula
  vazia (para não confundir com uma linha em branco). O comportamento estava certo; o caso de teste
  foi trocado.
- **Os testes conferem o que dizem conferir?** Erros foram plantados de propósito, um de cada vez,
  e todos foram pegos:
  - na primeira versão: ignorar o filtro de pessoa; mostrar a pergunta 3 ao consulta; liberar o CSV
    para o consulta; escrever os números no formato americano;
  - nas telas da ADR-0020: liberar a importação ao consulta; mostrar o grupo no painel do
    consulta; incluir o próprio dia na média; tirar a ordem das pendências; contar na taxa do grupo
    quem não tem horas; gravar com o nome enviado pelo navegador; ignorar a equipe na comparação;
    tratar a pessoa ausente como sem registro;
  - no gerador: tirar o 403 por assunto; tirar a conferência de permissão do service; não avisar o
    filtro ignorado; não validar a equipe e a pessoa; inverter as semanas da evolução; errar a
    semana 1 do gráfico; seguir a ordem do endereço em vez da ordem do relatório;
  - no percurso e nos alertas (ADR-0023): contar cada registro como tentativa, em vez de cada
    dia; encerrar só depois da 5ª; não contar a divergente; tirar a exceção da regra 7; contar a
    busca depois do encerramento; o PER não encerrar a ficha; pôr as encerradas na fila; ordenar o
    repasse pelo arquivo, e não pela hora; inverter a ordem dos níveis; avisar ficha sem busca num
    dia sem expediente; mais de um alerta por ficha; a urgente não encontrada virar informativo.
    Na primeira rodada, a ordem do repasse só era pega por um teste de rota; ganhou um teste
    unitário próprio;
  - nas telas Bases e Qualidade dos dados (ADR-0024), 15 erros, todos pegos: marcar a base em uso
    sem conferir a impressão digital; contar as bases incompletas; mostrar o caminho completo do
    computador (na pasta e na origem); juntar todos os parágrafos do LEIAME; aceitar a base
    incompleta; não gravar quem escolheu a base; mostrar o tipo da ausência ao consulta; pôr as
    situações válidas na aba Problemas; tratar a cobertura como problema; ignorar o filtro de regra;
    tirar as situações válidas do CSV; voltar o "desconsiderado" do id repetido; liberar o CSV e a
    tela Bases ao consulta.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 714 testes aprovados |
| Entrar como gestor | Abre Acompanhar produtividade, no período todo: 80 fichas encontradas (melhor dia 02/03, com 12); 12 ainda em busca (a mais antiga, F00066) e 6 não localizadas; 2 de 7 urgentes ainda em busca; 59% das fichas encontradas já na 1ª busca; Área 1 com 73% e Área 2 com 25%; fora do padrão dos colegas: Ana Ribeiro e Hugo Campos (abaixo) e Carla Mendes (acima) |
| Sino, no topo (gestor) | Contador 6. Fichas, último dia da base (13/03/2026): F00066 e F00079 (urgentes), F00053 e F00085 (atenção), e o link "Ver todos os alertas do dia". Produtividade: Ana Ribeiro e Hugo Campos abaixo do padrão dos colegas ("Encontrou 3 fichas; ... o esperado era 7,2"), no período todo da base (02/03/2026 a 15/03/2026). O mesmo em todas as telas, inclusive com outro período escolhido |
| Atalho "Último dia" | 13/03/2026, com os 4 dias úteis anteriores mais claros nos gráficos e a média dos dias anteriores (8,8) |
| Operadores → Carla Mendes | 19 fichas encontradas em 24 buscas; 3 buscas por dia disponível; 8 de 10 dias úteis (2 ausências); acima do padrão dos colegas (esperadas 12,8; foram 19) |
| Operadores → Sérgio Andrade | 263 etapas registradas, por dia (o chefe não busca fichas) |
| Fichas | Todas 98, Encontradas 80, Pendentes 12, Não encontradas 6, Com 5 tentativas 11; F00001 encontrada em 02/03/2026 às 09:25 por Elisa Prado; F00097 com "hora não registrada"; o aviso dos alertas do último dia (2 urgentes · 2 de atenção · 17 informativos) |
| Fichas → Pendentes, buscar "f0006" | Só a F00066 (urgente, 4 de 5: "vai para a 5ª e última tentativa") |
| Fichas → Dia 13/03/2026 (sex) | 21 fichas; 6 distribuídas, 21 buscadas, 7 encontradas, 12 na fila e 2 encerradas sem localização. Alertas, nesta ordem: "FICHA URGENTE NA QUINTA TENTATIVA" (F00066), "FICHA URGENTE NÃO ENCONTRADA NO DIA 13/03/2026" (F00079), F00053 e F00085 (atenção) e os 17 informativos recolhidos. A F00052: distribuída em 09/03, tentativa 5 de 5, Marina Couto, encontrada em 13/03/2026 às 10:05. A F00077: "Diego Fontes → Ana Ribeiro" |
| Fichas → Dia 12/03/2026 | A F00052 pendente, com 4 de 5 tentativas: a situação daquele dia |
| `/fichas?dia=2026-03-14` | "14/03/2026 cai num fim de semana, sem expediente (regra 1 do dicionário). Escolha um dia útil." |
| Bases | "2 bases no sistema": Base fornecida ("Em uso" e "Padrão do sistema") e Base de teste (04/05/2026 a 24/05/2026, 1.111 linhas) |
| Bases → "Usar esta base" na Base de teste | "A base "Base de teste" agora está em uso", com o resumo do tratamento; Fichas: 145 (114 encontradas, 18 pendentes, 13 não encontradas); para voltar, "Usar esta base" na Base fornecida |
| Bases → enviar os 4 CSVs da pasta `database/dados` | "A base enviada agora está em uso", com o resumo do tratamento; a Base fornecida volta a aparecer "Em uso" |
| Qualidade dos dados (base fornecida) | 695 linhas, 40 com algum problema (15 descartadas, 16 sinalizadas, 9 corrigidas) e 1 inserida; 16 regras na tabela; abas Problemas 41, Descartados 15, Sinalizados 17, Corrigidos 9 e Situações válidas 79 (a cobertura do chefe) |
| Qualidade dos dados (base de teste) | As 19 regras na tabela; a linha 57 com o id_lancamento 213 repetido → "chave própria do sistema" |
| Relatório | O gerador, com todos os assuntos marcados, menos a qualidade dos dados |
| Gerar relatório | A página desce sozinha até o relatório gerado |
| Gerar com os filtros em branco | Pontos de atenção primeiro: C01 e C08 abaixo do padrão, C03 acima; taxas das áreas 71,9% e 23,0%. Evolução: semana 2 × semana 1 |
| Gerar só os pontos de atenção, com a pessoa C03 | Só a linha do C03, com a razão 1,48 |
| Gerar a evolução a partir de 09/03/2026 | Aviso de que o período tem uma semana só |
| Entrar como consulta | Menu com cinco telas, sem "Bases" (e `/bases` dá 403); o sino só com os alertas de fichas (contador 4), sem a parte de produtividade; nenhuma comparação com os colegas no painel nem em Operadores; no relatório, sem "Pontos de atenção" (`/relatorios/?secao=atencao` dá 403) e sem CSV; na Qualidade dos dados, o motivo sem o tipo da ausência e sem o botão do CSV |
| Botões do topo | Tema escuro e letra maior; a escolha continua ao trocar de tela |
| Celular (ou a janela estreita) | Uma coluna; o menu rola de lado; a tabela de fichas vira cartões |
| Clicar em "Exportar ... em CSV" e abrir no Excel | Colunas separadas e acentos corretos |
| Imprimir o relatório gerado | Sem o formulário; um assunto por folha, com os filtros e a data de emissão |

## Próximos passos

- **Meta 08** (a ADR da entrega passou a ser a 0025):
  - levar as limitações das ADRs 0018, 0019, 0022, 0023 e 0024 para `docs/limitacoes-e-melhorias.md`
    (entre elas: o sistema calcula a fila, mas não distribui fichas; a base não informa feriados; a
    base enviada pela tela não fica na lista de bases);
  - conferir as telas num navegador com um leitor de tela;
  - rodar tudo com uma base alterada (a base de teste já faz parte disso, nos testes).
