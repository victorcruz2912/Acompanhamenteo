# Meta 07: telas de acompanhamento, relatórios, filtros e acessibilidade

- **Período:** 16/12/2026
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
    com o resumo do tratamento ([ADR-0020](../adr/0020-telas-de-acompanhamento.md), D5);
  - **Relatório**: o gerador (abaixo), com o visual novo.
- **Ajustes pedidos pelo Victor na conferência**
  ([ADR-0022](../adr/0022-sino-de-alertas-e-cartao-de-buscas.md)):
  - um **sino no topo** de todas as telas, só para o Gestor, que avisa quem está abaixo do padrão
    dos colegas no período todo da base. Mostra o número de pessoas, os números de cada uma, o
    link para a pessoa e o aviso de que o alerta não avalia ninguém;
  - o cartão "Tempo até encontrar" perdeu o tempo médio e virou **"Buscas até encontrar"**. O
    tempo médio continua no relatório;
  - o **Relatório** passou a levar direto ao resultado (ver os problemas encontrados).
- **Os números das telas, sem cálculo novo:** `backend/services/acompanhamento.py` junta os
  indicadores existentes do jeito que cada tela precisa; `consulta_de_fichas.py` monta a lista de
  fichas com as regras de `fichas.py`; `telas.py` escreve os textos; `graficos.py` desenha os
  gráficos (SVG feito pelo servidor); `formatacao.py` ganhou os números simplificados (inteiros,
  % sem casas, 1 casa no máximo, durações por extenso).
- **Web:** `acompanhamento_service.py`, os controllers `acompanhamento_controller.py`,
  `importacao_controller.py` e `apoio.py` (o que eles têm em comum), as rotas
  `acompanhamento_routes.py` e as páginas `produtividade.html`, `operadores.html`, `fichas.html`,
  `importar.html`, `entrar.html` e `proibido.html`.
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
- **Testes:** 281 novos, 549 no total. Os testes cobrem:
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
  - a impressão, a estrutura acessível e a ausência de script e estilo dentro do HTML.

## Problemas encontrados e soluções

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
    semana 1 do gráfico; seguir a ordem do endereço em vez da ordem do relatório.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 549 testes aprovados |
| Entrar como gestor | Abre Acompanhar produtividade, no período todo: 80 fichas encontradas (melhor dia 02/03, com 12); 12 ainda em busca (a mais antiga, F00066) e 6 não localizadas; 2 de 7 urgentes ainda em busca; 59% das fichas encontradas já na 1ª busca; Área 1 com 73% e Área 2 com 25%; fora do padrão dos colegas: Ana Ribeiro e Hugo Campos (abaixo) e Carla Mendes (acima) |
| Sino, no topo (gestor) | Contador 2; ao abrir: Ana Ribeiro e Hugo Campos abaixo do padrão dos colegas ("Encontrou 3 fichas; ... o esperado era 7,2"), no período todo da base (02/03/2026 a 15/03/2026). O mesmo em todas as telas, inclusive com outro período escolhido |
| Atalho "Último dia" | 13/03/2026, com os 4 dias úteis anteriores mais claros nos gráficos e a média dos dias anteriores (8,8) |
| Operadores → Carla Mendes | 19 fichas encontradas em 24 buscas; 3 buscas por dia disponível; 8 de 10 dias úteis (2 ausências); acima do padrão dos colegas (esperadas 12,8; foram 19) |
| Operadores → Sérgio Andrade | 263 etapas registradas, por dia (o chefe não busca fichas) |
| Fichas | Todas 98, Encontradas 80, Não encontradas 18; F00001 encontrada em 02/03/2026 às 09:25 por Elisa Prado; F00097 com "hora não registrada" |
| Fichas → Não encontradas, buscar "f0006" | Só a F00066 (urgente, ainda em busca) |
| Importar dados, com os 4 CSVs da pasta `database/dados` | "Importação concluída", com o resumo do tratamento |
| Relatório | O gerador, com todos os assuntos marcados, menos a qualidade dos dados |
| Gerar relatório | A página desce sozinha até o relatório gerado |
| Gerar com os filtros em branco | Pontos de atenção primeiro: C01 e C08 abaixo do padrão, C03 acima; taxas das áreas 71,9% e 23,0%. Evolução: semana 2 × semana 1 |
| Gerar só os pontos de atenção, com a pessoa C03 | Só a linha do C03, com a razão 1,48 |
| Gerar a evolução a partir de 09/03/2026 | Aviso de que o período tem uma semana só |
| Entrar como consulta | Menu com quatro telas, sem "Importar dados" (e `/importar` dá 403); sem sino; nenhuma comparação com os colegas no painel nem em Operadores; no relatório, sem "Pontos de atenção" (`/relatorios/?secao=atencao` dá 403) e sem CSV |
| Botões do topo | Tema escuro e letra maior; a escolha continua ao trocar de tela |
| Celular (ou a janela estreita) | Uma coluna; o menu rola de lado; a tabela de fichas vira cartões |
| Clicar em "Exportar ... em CSV" e abrir no Excel | Colunas separadas e acentos corretos |
| Imprimir o relatório gerado | Sem o formulário; um assunto por folha, com os filtros e a data de emissão |

## Próximos passos

- **Meta 08:**
  - levar as limitações das ADRs 0018 e 0019 para `docs/limitacoes-e-melhorias.md`;
  - conferir as telas num navegador com um leitor de tela;
  - rodar tudo com uma base alterada.
