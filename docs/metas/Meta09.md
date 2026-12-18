# Meta 09: relatório baixado em PDF e impressão numa nova aba

- **Período:** 18/12/2026
- **Branch:** `meta/09-relatorio-pdf`
- **Status:** concluída

## Objetivo

Atender ao pedido do Victor na manhã da entrega, depois da Meta 08: na tela Relatório, nada deve
aparecer embaixo do formulário; o relatório deve ser **baixado como arquivo**, para a pessoa abrir
no computador, e deve haver **outra opção, para imprimir**.

## O que foi feito

Tudo decidido na [ADR-0027](../adr/0027-relatorio-em-pdf-e-impressao.md), que substitui a parte da
[ADR-0019](../adr/0019-interface-dos-relatorios.md) sobre o relatório embaixo do formulário e a
impressão.

- **Tela Relatório** (`gerador.html` e o formulário em `_macros.html`): só os filtros e os
  assuntos, com dois botões no lugar de "Gerar relatório":
  - **Baixar relatório em PDF** (o principal; também o Enter): o navegador salva o arquivo e a
    pessoa continua na mesma tela;
  - **Imprimir relatório**: abre o relatório numa nova aba, já com a janela de impressão.
  Um pedido recusado (filtro inválido, nenhum assunto ou sem base) volta à tela com o motivo no
  topo e nenhum número.
- **O PDF** (`backend/services/relatorio_pdf.py`, biblioteca fpdf2), montado com o mesmo relatório
  da página, sem calcular nada de novo:
  - 1ª página com o período, os filtros, a emissão e o sumário com a página de cada assunto;
  - cada assunto numa página nova, com "Como é calculado", avisos, resumo, gráficos (as mesmas
    barras, com legenda) e tabelas;
  - folha deitada para as tabelas largas, letra que diminui até as palavras caberem, texto longo
    (como o motivo) abaixo da linha e cabeçalho repetido em cada folha;
  - marcadores por assunto, "Página X de Y", título e idioma do documento;
  - fonte DejaVu Sans em `frontend/fontes/`, com a licença.
- **Rotas** (`relatorios_routes.py` e `relatorios_controller.py`): `/relatorios/` (o formulário),
  `/relatorios/baixar` (o PDF, como anexo, sem dado da base no nome do arquivo) e `/relatorios/ver`
  (a página do relatório; com `imprimir=1`, a impressão abre sozinha). As permissões são as mesmas
  de antes: um assunto proibido dá 403, e o PDF do Consulta não tem os pontos de atenção.
- **Página do relatório** (`relatorio.html`): a mesma da ADR-0019, sem o formulário, com
  **Baixar em PDF** e **Montar outro relatório**. O `imprimir.js` abre a janela de impressão depois
  de a página carregar. Os links "Ver o cálculo no relatório" (sino, painel e Operadores) e
  "Relatório completo desta pessoa" passaram a abrir essa página.
- **Dependências:** `fpdf2==2.9.0` (traz o Pillow e o fontTools) e, só para os testes,
  `pypdf==7.4.1`, que lê o texto do PDF de volta.
- **Testes:** 19 testes de unidade do PDF (os quatro tipos de gráfico, tabela larga, texto longo,
  tabela vazia, 150 linhas com o cabeçalho repetido, caracteres que a fonte não tem, campo gigante,
  larguras das colunas) e os testes de rotas do formulário, do PDF e da impressão, inclusive com a
  base de teste e com a base com problemas.
- **Documentos:** ADR-0027, a situação da ADR-0019, os índices, o README, as limitações e a
  declaração de uso de IA.

## Problemas encontrados e soluções

- **O PDF levava 5,4 segundos com a base fornecida e 8,6 com a de teste.** A tabela pronta da
  fpdf2 quebra o texto de cada célula duas vezes, e cada medida de largura prepara a página
  inteira. → As tabelas passaram a ser desenhadas pelo próprio módulo, com a largura medida direto
  na tabela de larguras da fonte (a mesma conta da biblioteca) e o texto escrito com `text()`, 4
  vezes mais rápido que `cell()`. Hoje: cerca de 1 segundo, com as duas montagens do sumário.
- **A tabela "Resultado por pessoa" (16 colunas) ficou ilegível:** palavras quebradas ao meio
  ("Pesso/a") e o motivo espremido e cortado. → A letra diminui até as palavras caberem; o título
  da coluna pode ocupar duas linhas; numa tabela larga, o texto longo vai abaixo da linha; e a
  sobra de largura vai primeiro para as colunas que precisam de pouco para caber numa linha só
  ("Equipe 1" deixou de quebrar).
- **Linhas do resumo com o fundo laranja dos avisos:** a tabela pronta herdava a cor do aviso
  anterior. → O resumo passou a ser desenhado pelo mesmo código das tabelas.
- **O "Como é calculado" saiu cortado ("... em que a pesso…").** O limite de 300 caracteres, feito
  para dados estranhos da base, valia também para os textos do sistema. → O limite só vale para as
  células e os rótulos.
- **Título de tabela sozinho no pé da página.** → Antes do título, o PDF reserva o espaço do
  título, do cabeçalho e da primeira linha.
- **Erro de arredondamento:** a soma das colunas passou da largura da folha por 0,0000001 mm, e a
  biblioteca recusou a tabela. → A largura é limitada à da folha.
- **O aviso de um pedido recusado continuava na tela depois de corrigir e baixar o PDF**, porque o
  download não troca de página. → Ao enviar o formulário, o `imprimir.js` tira esse aviso da tela.
- **O botão "Imprimir" da página do relatório aparecia mesmo sem JavaScript** (vinha da Meta 07): a
  regra `button { display: inline-flex }` do estilo vencia o atributo `hidden`. → Regra
  `button[hidden] { display: none; }`.
- **Testes:** o botão Sair do topo também é um formulário (o teste procurava `<form`), e o PDF não
  pode ser lido como texto. → Os testes procuram o formulário dos filtros e pulam a leitura do PDF
  como texto.
- **Conferência visual:** as páginas do PDF foram transformadas em imagens (PyMuPDF, fora do
  projeto) e conferidas uma a uma; os problemas acima foram achados assim.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `pip install -r requirements.txt` | Instala também a fpdf2 e a pypdf |
| `python -m pytest` | 854 testes aprovados |
| Relatório | Só o formulário, com **Baixar relatório em PDF** e **Imprimir relatório**; nada embaixo |
| Relatório → Baixar relatório em PDF | O arquivo `relatorio-de-produtividade-AAAA-MM-DD-HHhMM.pdf` na pasta de downloads; a tela continua a mesma |
| Abrir o PDF | Sumário com as páginas, um marcador por assunto, "Página X de Y" e os mesmos números da tela |
| Relatório → Imprimir relatório | Nova aba com o relatório e a janela de impressão aberta |
| Relatório sem nenhum assunto marcado → Baixar | "Marque pelo menos um assunto para gerar o relatório.", no topo, sem arquivo |
| Como consulta, `/relatorios/baixar?secao=atencao` | 403 |
| Sino → "Ver o cálculo no relatório" | A página do relatório, sem abrir a impressão |

## Próximos passos

O protótipo está entregue. A apresentação é em 05/01/2027.
