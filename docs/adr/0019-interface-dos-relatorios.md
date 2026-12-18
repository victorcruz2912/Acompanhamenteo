# ADR-0019: Gerador de relatório: filtros e assuntos escolhidos pela pessoa, com gráficos em SVG, CSV e impressão

- **Status:** aceita. A página inicial (D1) foi **substituída pela
  [ADR-0021](0021-cinco-telas-e-painel-de-produtividade.md)**: a página inicial passou a ser
  Acompanhar produtividade, e o gerador fica em `/relatorios/` (no menu, "Relatório"). O relatório
  embaixo do formulário (D1) e a impressão (D5) foram **substituídos pela
  [ADR-0027](0027-relatorio-em-pdf-e-impressao.md)**: o relatório é baixado em PDF ou impresso
  numa nova aba.
- **Data:** 2026-12-16
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Até a Meta 06, os indicadores das 8 perguntas existiam só no código e nos testes. Quem usa os
relatórios (os chefes) precisa vê-los numa tela, escolher o período e outras fatias, entender como
cada número foi calculado, imprimir e levar os dados para uma planilha. O objetivo é **apoiar a
tomada de decisão** no acompanhamento da produtividade. O desafio avalia a usabilidade e os
relatórios, além da acessibilidade.

**Como organizar a tela, quais filtros oferecer, como mostrar os números e como imprimir e exportar?**

## Fatores de decisão

- **Apoio à decisão:** o chefe escolhe o que quer acompanhar, e o que pede atenção vem primeiro.
- **A comissão precisa achar a resposta de cada pergunta do desafio**, mesmo sem a tela falar
  em "perguntas" (a relação assunto → pergunta está na tabela de D1).
- **Acessibilidade** (WCAG 2.1 AA): leitor de tela, teclado, contraste, nada só pela cor.
- **Segurança:** respeitar os perfis da ADR-0018 e a política de conteúdo (sem script nem estilo
  dentro do HTML).
- **Nenhum valor da base no código:** as listas dos filtros vêm da base importada.
- **Prazo e simplicidade:** nenhuma dependência nova; o servidor monta as páginas (Jinja).
- **Os mesmos números em todo lugar:** tela, CSV e impressão não podem divergir.

## Decisões

### D1. Uma tela só: o gerador de relatório

A página inicial é o gerador (`/relatorios/`). A pessoa:
1. escolhe os **filtros** (período, equipe, pessoa e tipo de atividade);
2. marca os **assuntos** que quer ver;
3. clica em **Gerar relatório**.

O relatório sai abaixo do formulário, numa estrutura única: um cabeçalho com os filtros escolhidos,
a data da emissão e o usuário; um sumário; e uma seção por assunto, cada uma com o título, o
parágrafo **"Como é calculado"**, os avisos, o resumo, os gráficos e as tabelas. O endereço guarda
os filtros e os assuntos (`?inicio=...&secao=producao&secao=jornada`), então um relatório pode ser
salvo nos favoritos e aberto de novo.

Os assuntos, na ordem do relatório (primeiro o que pede atenção):

| Assunto (nome no endereço) | Pergunta do desafio | Vem marcado |
|---|---|---|
| Pontos de atenção: buscadores fora do padrão do grupo (`atencao`) | 3 | sim (só o Gestor vê) |
| Produção por pessoa, dia, semana e tipo de atividade (`producao`) | 1 | sim |
| Evolução semana a semana (`evolucao`) | 2 | sim |
| Tempo em busca e distribuição da jornada (`jornada`) | 5 e 6 | sim |
| Dias sem lançamento e sem ausência (`dias-sem-registro`) | 7 | sim |
| Solicitações atendidas e não atendidas (`solicitacoes`) | 8 | sim |
| Qualidade dos dados (`qualidade`) | 4 | não |

A qualidade dos dados vem desmarcada porque descreve a base, não o trabalho das pessoas. O perfil
Consulta não vê o assunto "Pontos de atenção" no formulário, e pedir esse assunto pelo endereço dá
403 (ADR-0018).

Opções consideradas:
- **uma página por pergunta do desafio:** foi a primeira versão. Ela foi construída e mostrada ao
  Victor, que a recusou: organizar a tela pelas perguntas do desafio não serve a quem acompanha a
  produtividade no dia a dia;
- **um painel fixo**, que abre com tudo, e filtros que o atualizam: mais simples, mas a pessoa não
  escolhe o que quer ver, e a página fica longa;
- **um montador livre** (a pessoa escolhe o indicador e o agrupamento): mais flexível, mas não serve
  aos cálculos mais complexos (a comparação com o grupo e as horas em busca) e não cabia no prazo;
- **o gerador de relatório (escolhida):** a pessoa monta o relatório de que precisa, e cada número
  continua vindo de um cálculo já testado.

### D2. Evolução semana a semana

Com uma tela só, não há mais dois campos de período para comparar. A evolução divide o período
escolhido em semanas (segunda a domingo, cortadas no início e no fim do período) e **compara cada
semana com a anterior**, com a mesma conta da ADR-0015 (quantidades e taxa por hora disponível;
variação da taxa, com a semana anterior como base). Com a base inteira, é a semana 2 × semana 1.
Se o período escolhido tem uma semana só, a seção explica que é preciso um período maior.

Opções consideradas: semana a semana (escolhida); comparar com o período anterior de mesmo tamanho
(com a base inteira não haveria período anterior, e a seção ficaria vazia); manter um campo
opcional "comparar com" (mais um campo no formulário, que quase ninguém preencheria).

### D3. Filtros: período, equipe, pessoa e tipo de atividade

Os filtros valem para o relatório inteiro e são conferidos uma vez, antes de qualquer cálculo.

| Filtro | Assuntos que o usam |
|---|---|
| Período (data inicial e final) | Todos, menos a qualidade dos dados (base inteira) |
| Tipo de atividade | Produção e evolução |
| Equipe e pessoa | Pontos de atenção, produção, evolução, tempo em busca e dias sem registro |

Regras de uso (em `relatorios_service.py`):
- **equipe e pessoa só escolhem as linhas mostradas.** O cálculo continua com todos. Nos pontos de
  atenção, a pessoa filtrada continua comparada com o grupo inteiro (o C03 tem razão 1,48 com ou
  sem o filtro). Os totais por função, na evolução e no tempo em busca, continuam sendo do núcleo,
  com uma nota quando há filtro;
- um assunto que **não usa** um filtro escolhido diz isso num aviso ("Esta seção não usa o filtro
  de equipe."), em vez de ignorá-lo calado;
- as listas de equipes, pessoas e atividades vêm da **base importada**;
- um filtro inválido (data em outro formato, fora da base, equipe ou pessoa que não existe,
  assunto desconhecido, nenhum assunto marcado) mostra a mensagem do motivo, com o código 400, e
  **nenhum número**.

Opção também considerada: o filtro de função (não escolhida).

### D4. Gráficos de barras em SVG, desenhados pelo servidor

Sem biblioteca e sem JavaScript. As barras são SVG com a largura calculada no servidor, e as cores
vêm do CSS (classes `serie-N`). Quatro tipos:

| Tipo | Onde | O que mostra |
|---|---|---|
| Razão | Pontos de atenção | A razão de cada buscador, com linhas verticais em 0,60, 1,00 e 1,40 |
| Empilhado | Produção; tempo em busca | Buscador + responsável por pessoa; distribuição da jornada |
| Agrupado | Evolução | Lançamentos de cada pessoa, uma barra por semana |
| Simples | Dias sem registro; solicitações; qualidade | Dias por pessoa; atendidas, não atendidas e em aberto; ocorrências por regra |

Acessibilidade: a barra é decorativa para o leitor de tela (`aria-hidden`). O rótulo e o valor de
cada barra estão escritos em texto ao lado (na evolução, "22 → 16"), e os números completos estão
na tabela. Cada cor tem legenda. Os gráficos saem na impressão.

Opções consideradas: barras em SVG (escolhida); só tabelas (menos visual); uma biblioteca como o
Chart.js (dependência nova, exige JavaScript, mais difícil de tornar acessível e de imprimir).

### D5. Impressão do relatório gerado

O relatório imprime limpo: sem o formulário, os botões nem o sumário; com o cabeçalho dos filtros,
a data da emissão e o usuário. Cada assunto começa numa folha nova, e o cabeçalho das tabelas se
repete em cada folha. O botão "Imprimir ou salvar em PDF" só aparece com o JavaScript ligado
(arquivo `imprimir.js`); sem ele, o Ctrl+P dá o mesmo resultado.

### D6. CSV de cada tabela, só para quem pode exportar

Cada tabela tem um link "Exportar em CSV" (`/relatorios/csv/<assunto>/<n>`), com os mesmos filtros
da tela. Só aparece para o perfil Gestor (permissão `exportar`, ADR-0018), e a rota recusa os
demais (403).

Formato, para abrir certo no Excel em português:
- separador `;` e vírgula decimal, sem separador de milhar;
- UTF-8 com BOM (a marca que avisa o Excel dos acentos);
- valor ausente = célula vazia;
- **proteção contra fórmulas:** uma célula que começa com `=`, `+`, `-` ou `@` (e não é um número)
  recebe um apóstrofo na frente, para o Excel não a executar como fórmula.

### Medidas complementares

- **Números no padrão brasileiro** na tela (1.234,5; 71,9%; dd/mm/aaaa), com as mesmas casas
  decimais do cálculo. Um valor ausente nunca é uma célula vazia: aparece escrito ("não
  calculável", "não exibida", "sem hora", "não se aplica").
- **Tabelas acessíveis:** `<caption>`, cabeçalhos com `scope`, a primeira coluna como cabeçalho da
  linha, e a tabela larga numa região rolável que recebe o foco pelo teclado.
- **Página:** `lang="pt-BR"`, link "Pular para o conteúdo", foco visível, rótulo em todos os campos
  e em cada caixa de assunto, grupos do formulário com `<fieldset>` e `<legend>`, erros anunciados
  (`role="alert"`).
- **Uma estrutura para tudo:** a mesma `Tabela` gera a tela, o CSV e a impressão.
- **Defesa em dobro nas permissões:** o controller devolve 403 para um assunto proibido, e o service
  nunca calcula um assunto que o perfil não pode ver.
- **Sem base importada**, a página explica o comando que falta, em vez de um erro.

## Consequências

- **Positivas:** o chefe monta o relatório de que precisa, e o endereço guarda a escolha; os
  números são os mesmos na tela, no CSV e no papel; nenhuma dependência nova; os cálculos das
  Metas 04 e 05 foram reaproveitados sem mudança (a evolução reutiliza a comparação); tudo testado,
  inclusive as permissões, os filtros inválidos, o formato do CSV e a ausência de script e estilo
  dentro do HTML.
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - os gráficos não são interativos (sem zoom ou dica ao passar o mouse);
  - os totais por função não acompanham o filtro de equipe ou pessoa (são do núcleo, com uma nota);
  - a produção por dia pode ficar larga com períodos longos (rolagem horizontal), e a evolução
    ganha uma linha por semana;
  - com mais de 6 semanas, as cores do gráfico da evolução se repetem (o valor escrito ao lado
    continua distinguindo as semanas);
  - a acessibilidade foi verificada pela estrutura e pelos testes automáticos, não com um leitor de
    tela real nem com uma auditoria externa.

## Referências

- `backend/services/relatorios.py`, `relatorios_service.py` e `formatacao.py`;
  `backend/services/indicadores.py` (`semanas_do_periodo` e `evolucao`);
  `backend/controllers/relatorios_controller.py`; `frontend/paginas/`; `frontend/css/estilo.css`.
- Testes: `tests/rotas/test_relatorios_rotas.py`, `tests/unitarios/test_relatorios.py`,
  `test_formatacao.py` e `test_indicadores.py`.
- WCAG 2.1 (W3C); OWASP, "CSV Injection".
