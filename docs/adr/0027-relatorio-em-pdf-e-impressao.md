# ADR-0027: Relatório baixado em PDF e impresso numa nova aba; a tela Relatório só monta o pedido

- **Status:** aceita. Substitui, da [ADR-0019](0019-interface-dos-relatorios.md), a parte da D1 em
  que "o relatório sai abaixo do formulário" e a D5 (impressão do relatório gerado). Os filtros, os
  assuntos, os gráficos, o CSV e as permissões da ADR-0019 continuam valendo.
- **Data:** 2026-12-18
- **Decisores:** Victor Moreira Cruz (pedido) e candidato(a) responsável pelo protótipo

## Contexto e problema

Até aqui, o botão **Gerar relatório** mostrava o relatório embaixo do formulário, na própria tela
(ADR-0019, D1), e a impressão era feita dessa página (D5). Na manhã da entrega (18/12), o Victor
pediu outro comportamento:

- ao clicar no botão, **nada deve aparecer embaixo**, no sistema;
- o relatório deve ser **baixado automaticamente**, como um arquivo que a pessoa abre no computador;
- deve haver **outra opção, para imprimir** o relatório.

**Em que formato entregar o arquivo, como gerá-lo e como imprimir?**

## Fatores de decisão

- **Uso pela chefia:** um arquivo que abre em qualquer computador, que se guarda e se encaminha, e
  que sai no papel do mesmo jeito.
- **Os mesmos números em todo lugar** (ADR-0019): página, impressão, CSV e arquivo.
- **Segurança:** os perfis da ADR-0018 (cada um só recebe o que pode ver), a política de conteúdo
  (nenhum script dentro do HTML), nenhum dado da base no nome do arquivo e nada guardado no navegador.
- **A comissão instala tudo com `pip install -r requirements.txt`** (ADR-0025): nenhuma biblioteca
  que exija programas do sistema operacional.
- **Base de verificação:** caracteres inesperados, textos longos e muitas linhas não podem
  interromper o arquivo.
- **Prazo:** a mudança entra no mesmo dia, com testes.

## Decisões

### D1. A tela Relatório só monta o pedido

A tela continua com os filtros e os assuntos, e o botão **Gerar relatório** dá lugar a dois:

| Botão | O que faz |
|---|---|
| **Baixar relatório em PDF** (o principal; também o Enter num campo) | O navegador salva o arquivo na pasta de downloads, e a pessoa continua na mesma tela |
| **Imprimir relatório** | Abre o relatório numa nova aba, já com a janela de impressão (D3) |

Nada aparece embaixo do formulário. Um pedido recusado (filtro inválido, nenhum assunto marcado ou
sem base importada) volta à tela com o motivo **no topo**, com o código 400 e nenhum número. Como o
download não troca de página, esse motivo sai da tela quando o formulário é enviado de novo
(`imprimir.js`); senão, depois de corrigir e baixar, pareceria que o novo pedido também falhou. Um
endereço antigo com os assuntos (`/relatorios/?secao=...`, de um favorito) abre o formulário
preenchido com essas escolhas.

### D2. O PDF é montado no servidor, com a biblioteca fpdf2

`GET /relatorios/baixar?...` (os mesmos parâmetros do formulário) devolve o arquivo com
`Content-Disposition: attachment`, o tipo `application/pdf` e o nome
`relatorio-de-produtividade-AAAA-MM-DD-HHhMM.pdf` (a data e a hora da emissão, sem nenhum dado da
base). Como toda página com dados, sai com `Cache-Control: no-store`. As permissões são as mesmas da
página: um assunto proibido dá 403, e cada perfil recebe só os assuntos que pode ver. O perfil
Consulta também baixa o PDF, porque é o mesmo conteúdo que ele já podia imprimir; o CSV continua só
do Gestor.

O arquivo é montado por `backend/services/relatorio_pdf.py`, a partir do **mesmo
`RelatorioGerado`** da página; nenhum número é calculado ali. O conteúdo:

- **1ª página:** o título, o período, os filtros, a data da emissão e o usuário, e o sumário com
  a página de cada assunto. Para saber essas páginas, o arquivo é montado duas vezes;
- **cada assunto numa página nova:** o título, "Como é calculado", os avisos, o resumo, os
  gráficos (as mesmas barras da tela, desenhadas com retângulos, com a legenda das cores e o valor
  escrito ao lado) e as tabelas;
- **tabelas:** folha A4 em pé; o assunto com uma tabela que não cabe nela vai em folhas deitadas.
  Numa tabela larga, a letra diminui (de 7,5 até 6 pontos) para as palavras caberem inteiras, e um
  texto longo (mais de 40 caracteres, o mesmo limite da tela), como o motivo, passa para baixo da
  linha, na largura toda. O cabeçalho da tabela se repete em cada folha;
- **navegação:** cada assunto é um marcador do PDF (o painel lateral do leitor), e o rodapé traz
  "Emitido em ..., por ..." e "Página X de Y". O documento tem título, autor e idioma (pt-BR);
- **fonte:** DejaVu Sans, de licença livre, guardada em `frontend/fontes/` com a licença. Ela tem
  os acentos, os símbolos usados (→, −) e quase qualquer caractere. Um caractere que ela não tiver
  sai em branco, com um aviso no log, sem interromper o arquivo. Um dado com mais de 300 caracteres
  é cortado com "…" no PDF; a página e o CSV o mostram inteiro.

**Desempenho:** a tabela pronta da fpdf2 quebra o texto de cada célula duas vezes e levava 5
segundos com a base fornecida. As tabelas passaram a ser desenhadas pelo próprio módulo, medindo
os textos pela tabela de larguras da fonte. O arquivo inteiro, com as duas montagens, leva cerca
de 1 segundo com a base fornecida e com a base de teste.

### D3. Imprimir: a página do relatório numa nova aba, com a janela de impressão

O botão **Imprimir relatório** envia o formulário para `GET /relatorios/ver?...&imprimir=1` numa
nova aba (`formtarget="_blank"`). A página mostra o relatório (o mesmo da ADR-0019, sem o
formulário) e, marcada com `data-imprimir-ao-abrir`, chama a impressão sozinha depois de carregar
(`imprimir.js`, arquivo separado por causa da política de conteúdo). A versão impressa é a da
ADR-0019: sem menu nem botões, cada assunto numa folha, o cabeçalho das tabelas repetido. Na tela,
a página tem **Baixar em PDF** e **Montar outro relatório** (volta ao formulário com as mesmas
escolhas). Sem JavaScript, a página abre normalmente e o Ctrl+P imprime.

Os links **Ver o cálculo no relatório** (sino, painel de produtividade e Operadores) e
**Relatório completo desta pessoa** (Operadores) passam a abrir essa página, sem imprimir.

## Opções consideradas

**Formato do arquivo:**
- **PDF (escolhida):** é o formato esperado para um relatório; abre igual em qualquer computador
  e imprime do mesmo jeito;
- **página HTML num arquivo só:** sem biblioteca nova, mas abre no navegador como uma página do
  sistema, e a aparência no papel depende do navegador;
- **planilha Excel** (a openpyxl já está no projeto): boa para os números, mas não para os textos
  ("Como é calculado", avisos) nem para os gráficos. O CSV de cada tabela já atende quem quer os
  números numa planilha.

**Como gerar o PDF:**
- **fpdf2 (escolhida):** Python puro, mantida, licença LGPL-3.0; depende do Pillow e do fontTools,
  que têm pacotes prontos para Windows, Linux e macOS;
- **WeasyPrint** (converte o HTML com o CSS): o PDF seria igual à página, mas exige bibliotecas
  do sistema (Pango/GTK), difíceis de instalar no Windows. A comissão poderia não conseguir rodar;
- **xhtml2pdf ou ReportLab:** CSS limitado; com a ReportLab, o desenho seria refeito do mesmo jeito,
  com mais dependências.

**Como imprimir:**
- **a página numa nova aba, com a janela de impressão (escolhida):** funciona em qualquer navegador
  e reaproveita a versão impressa já testada;
- **abrir o PDF no leitor do navegador:** mais um clique, e o leitor muda de navegador para navegador;
- **imprimir num quadro escondido (iframe):** a política `frame-ancestors 'none'` (ADR-0018)
  bloqueia quadros, de propósito.

## Consequências

- **Positivas:** o relatório vira um arquivo para guardar e encaminhar; a tela Relatório fica limpa;
  imprimir é um clique; os números do PDF, da página e do CSV são os mesmos (testado: os valores dos
  resumos da página aparecem no PDF); cada perfil recebe só o que pode ver (testado: o PDF do
  Consulta não tem os pontos de atenção); o PDF é lido de volta nos testes (biblioteca pypdf) e é
  gerado também com a base de teste e com a base com problemas.
- **Negativas e limitações** (registradas em `docs/limitacoes-e-melhorias.md`):
  - duas dependências novas (fpdf2, que traz o Pillow e o fontTools; e a pypdf, só nos testes) e
    1,4 MB de fontes no repositório;
  - o PDF não é "marcado" para leitor de tela (a fpdf2 não gera PDF acessível). Por isso, a página
    do relatório continua sendo a versão acessível, e os links das outras telas levam a ela;
  - o navegador decide onde salvar e se abre o arquivo sozinho: o site não pode abrir um arquivo no
    computador da pessoa. Abrir o PDF baixado é um clique;
  - com uma tabela muito larga, a letra do PDF pode chegar a 6 pontos;
  - a janela de impressão automática depende do JavaScript (sem ele, Ctrl+P).

## Referências

- `backend/services/relatorio_pdf.py`; `backend/controllers/relatorios_controller.py`;
  `backend/routes/relatorios_routes.py`; `frontend/paginas/gerador.html`, `relatorio.html` e
  `_macros.html` (formulário); `frontend/javascript/imprimir.js`; `frontend/fontes/` (DejaVu Sans e
  `LICENSE_DEJAVU.txt`).
- Testes: `tests/unitarios/test_relatorio_pdf.py`, `tests/rotas/test_relatorios_rotas.py`,
  `test_base_de_teste_rotas.py` e `test_base_com_problemas_rotas.py`.
- fpdf2: <https://py-pdf.github.io/fpdf2/>; pypdf: <https://pypdf.readthedocs.io/>.
