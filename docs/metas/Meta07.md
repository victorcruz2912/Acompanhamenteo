# Meta 07: interface, filtros, acessibilidade e relatórios

- **Período:** 16/12/2026
- **Branch:** `meta/07-interface`
- **Status:** concluída

## Objetivo

Dar aos chefes uma tela para acompanhar a produtividade e apoiar a tomada de decisão: escolher os
filtros e os assuntos, gerar o relatório, imprimir e exportar em CSV. Tudo acessível e respeitando
os perfis da Meta 06. O relatório também precisa responder às 8 perguntas do desafio.

## O que foi feito

- **Decisões** (todas tomadas pelo Victor, com as alternativas):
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
- **Testes:** 117 novos, 385 no total. Os testes cobrem:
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
  - no gerador: tirar o 403 por assunto; tirar a conferência de permissão do service; não avisar o
    filtro ignorado; não validar a equipe e a pessoa; inverter as semanas da evolução; errar a
    semana 1 do gráfico; seguir a ordem do endereço em vez da ordem do relatório.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 385 testes aprovados |
| Entrar como gestor | Abre o gerador, com todos os assuntos marcados, menos a qualidade dos dados |
| Gerar com os filtros em branco | Pontos de atenção primeiro: C01 e C08 abaixo do padrão, C03 acima; taxas das áreas 71,9% e 23,0%. Evolução: semana 2 × semana 1 |
| Gerar só os pontos de atenção, com a pessoa C03 | Só a linha do C03, com a razão 1,48 |
| Gerar a evolução a partir de 09/03/2026 | Aviso de que o período tem uma semana só |
| Entrar como consulta | Não há o assunto "Pontos de atenção"; `/relatorios/?secao=atencao` dá 403; nenhum link de CSV |
| Clicar em "Exportar ... em CSV" e abrir no Excel | Colunas separadas e acentos corretos |
| Imprimir o relatório gerado | Sem o formulário; um assunto por folha, com os filtros e a data de emissão |

## Próximos passos

- **Meta 08:**
  - levar as limitações das ADRs 0018 e 0019 para `docs/limitacoes-e-melhorias.md`;
  - conferir as telas num navegador com um leitor de tela;
  - rodar tudo com uma base alterada.
