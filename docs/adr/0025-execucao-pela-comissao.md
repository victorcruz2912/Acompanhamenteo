# ADR-0025: Garantir que a comissão rode o projeto seguindo só o README, com qualquer base de mesma estrutura

- **Status:** aceita
- **Data:** 2026-12-18
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A comissão roda a solução **sozinha, seguindo só o README**, com a base fornecida e com uma **base
de verificação**: mesma estrutura, outros valores e "outras inconsistências". Um passo que não
funciona, ou uma base que derruba o sistema, compromete a avaliação inteira.

Como estava antes desta decisão:
- o README tinha os passos de instalação, e o CI rodava os testes numa máquina limpa, mas **não**
  rodava os passos do README (criar as tabelas, importar a base, criar os usuários);
- o sistema tinha sido testado com a base fornecida e com a base de teste
  ([ADR-0024](0024-bases-e-qualidade-dos-dados-na-tela.md)), ambas bem formadas.

Em 18/12, o sistema foi rodado com **11 bases alteradas** a partir da fornecida, como a base de
verificação poderia vir. Seis foram importadas sem erro e três foram recusadas com uma mensagem, como
deveriam. Três problemas apareceram:
1. uma linha com **mais valores do que o cabeçalho** (por exemplo, um ponto e vírgula sem aspas
   dentro da observação) derrubava a importação com um erro interno (erro 500 na tela);
2. um arquivo que **não estava em UTF-8** (o "CSV" comum do Excel) mostrava na tela a mensagem do
   Python (`'utf-8' codec can't decode byte 0xe7...`), e o comando de importação terminava com
   um erro do Python quando a produção não tinha nenhuma data válida;
3. os motivos dos avisos das tabelas de apoio apareciam **em inglês** (mensagens do Pydantic).

**Como garantir que a comissão instale e rode o projeto só com o README e que uma base com outras
inconsistências não interrompa o sistema?**

## Fatores de decisão

- **O README é a única instrução.** Ninguém vai estar presente para explicar um passo.
- **Nenhum valor da base no código.**
- **Uma base com problemas não pode derrubar o sistema.** O que não puder ser lido precisa de
  uma mensagem clara, e a base em uso não pode mudar.
- **As regras de tratamento continuam as mesmas** ([ADR-0011](0011-tratamento-no-nivel-do-campo.md),
  [ADR-0014](0014-representante-etapas-unicas-e-cadastro-por-campo.md)): nada é descartado em
  silêncio.
- **Prazo:** 18/12, às 14h.

## Opções consideradas

1. **README passo a passo** (PostgreSQL instalado, [ADR-0007](0007-postgresql-instalado-sem-docker.md)),
   conferido pelo CI, e testes com bases alteradas, corrigindo o que eles encontrarem.
2. **Um script único de instalação** (ex.: `instalar.ps1`), que faz os passos 1 a 7 de uma vez.
3. **Docker Compose**, com o banco e a aplicação em contêineres.

## Decisão

Escolhemos a **opção 1**, em quatro partes.

### D1. O README é o roteiro único

Cada passo tem o comando para copiar, o que ele faz e o resultado esperado. A base de verificação
entra de dois jeitos, ambos no README: `python -m database.seeds.importar --pasta <pasta>` ou a
tela **Bases**. A planilha online ([ADR-0026](0026-registros-pela-tela-e-planilha-online.md)) é
opcional e não é necessária para a avaliação; nenhum teste acessa a internet.

### D2. O CI segue o README

Além dos testes, o CI (GitHub Actions) roda, numa máquina limpa e a cada envio, os passos 5 a 7 do
README: `alembic upgrade head`, a importação das duas bases do projeto e a criação dos usuários. Se
um passo do README deixar de funcionar, o CI fica vermelho.

### D3. Uma base nunca para o sistema com um erro do Python

| Situação | O que o sistema faz |
|---|---|
| Linha com **valores a mais** que o cabeçalho | Os valores a mais são desconsiderados, com aviso, e o restante da linha vale, como um campo inválido (ADR-0014, P3). Um ponto e vírgula sobrando no fim da linha, sem valor, não gera aviso |
| Arquivo **fora do formato** (não está em UTF-8, separado por vírgula, sem uma coluna) | A importação é interrompida com uma mensagem que diz o arquivo e o formato esperado; a base em uso não muda. Na tela, a mensagem aparece no lugar do resumo; no comando, `ERRO: ...` e o código de saída 1 |
| Produção **sem nenhuma data válida** | O mesmo: "Não há datas válidas para inferir o período." |
| **Motivos dos avisos** | Em português (ex.: "jornada_diaria_h: acima do máximo (24)") |
| **HTML** dentro da planilha | Aparece como texto, sem executar (o Jinja escapa tudo) |

O formato continua o do dicionário: CSV em UTF-8, separado por ponto e vírgula. Ler outro formato
(ex.: Windows-1252) trocaria acentos sem aviso; por isso o arquivo é recusado com uma mensagem.

### D4. Testes com bases alteradas

Os testes montam, a partir da base fornecida, as bases da tabela abaixo
(`tests/integracao/test_bases_alteradas.py` e `tests/rotas/test_base_com_problemas_rotas.py`).
O resultado esperado não depende de valores fixos: as três primeiras precisam dar **exatamente**
o resultado da base fornecida.

| Base alterada | O que muda | Resultado obtido |
|---|---|---|
| Outros valores | Outros códigos de pessoas e de fichas, nomes, equipes e áreas, e as datas 9 semanas depois | O mesmo resultado da base fornecida: nenhum valor da base está no código |
| Fora de ordem | Linhas embaralhadas, sem BOM, fim de linha LF | O mesmo resultado |
| Colunas em outra ordem | As colunas dos 4 arquivos invertidas | O mesmo resultado |
| Com problemas | Datas e horas impossíveis, códigos desconhecidos, linha vazia, valores a mais, HTML e fórmula na produção; código repetido ou vazio, horário invertido e jornada impossível nas tabelas de apoio | Tratada, com avisos em português; as telas abrem para os dois perfis e o HTML aparece como texto |
| Windows-1252 | Arquivo salvo como o "CSV" comum do Excel | Recusada: "colaboradores.csv não está em UTF-8..." |
| Separada por vírgula | Separador vírgula | Recusada, com a dica "O arquivo parece separado por vírgula" |
| Sem uma coluna | Produção sem a coluna `area` | Recusada: "producao.csv: colunas ausentes: area" |
| Produção vazia | Só o cabeçalho | Recusada: "Não há datas válidas para inferir o período." |

Também foram conferidas com um script, fora dos testes automáticos, abrindo cerca de 100 telas por
perfil em cada base, sem erro: datas no formato `dd/mm/aaaa` (convertidas pela RN-002), um dia só
de produção e o arquivo de ausências vazio. Sem as ausências, as coberturas deixam de
ser justificadas e são sinalizadas (RN-017), como manda a regra.

## Prós e contras das opções

### Opção 1: README passo a passo, conferido pelo CI e por testes com bases alteradas

- ✅ É o que a comissão vai fazer: o README e o CI seguem os mesmos passos.
- ✅ Cada passo pode ser conferido sozinho, e o erro aparece no passo em que acontece.
- ✅ Os testes com bases alteradas acharam um erro real antes da entrega.
- ❌ São 9 passos, e o PostgreSQL precisa ser instalado antes.

### Opção 2: script único de instalação

- ✅ Menos comandos para quem instala.
- ❌ Esconde os passos: quando algo falha, é mais difícil saber onde.
- ❌ O PowerShell pode bloquear scripts (política de execução), e a senha do `postgres` precisaria
  passar pelo script.
- ❌ Mais um arquivo para manter igual ao README.

### Opção 3: Docker Compose

- ✅ O ambiente fica igual em qualquer máquina.
- ❌ Já descartada pela [ADR-0007](0007-postgresql-instalado-sem-docker.md): exige o Docker na
  máquina da avaliação.

## Consequências

- **Positivas:**
  - o CI confere o README a cada envio, numa máquina limpa;
  - a base de verificação pode ter outras inconsistências sem derrubar o sistema; o que não puder
    ser lido tem uma mensagem clara, e a base em uso não muda;
  - os testes provam que o resultado não depende dos valores da base fornecida.
- **Negativas e limitações** (em [limitacoes-e-melhorias.md](../limitacoes-e-melhorias.md)):
  - um arquivo em Windows-1252 é recusado, e não convertido; a mensagem diz como salvar em UTF-8;
  - os valores a mais de uma linha são desconsiderados: se o ponto e vírgula estava no meio da
    linha, os campos seguintes ficam deslocados, e o tratamento os trata como campos inválidos;
  - o servidor da aplicação é o de desenvolvimento do Flask, adequado à avaliação, e não à produção.
- **Como cumprir:**
  - uma mudança na instalação muda o README **e** o CI;
  - uma regra nova de leitura tem um teste em `tests/integracao/test_bases_alteradas.py`;
  - nenhum erro do Python chega à tela ou ao comando: o leitor converte o problema em
    `ErroDeImportacao`, com o nome do arquivo e o formato esperado.

## Referências

- [ADR-0007](0007-postgresql-instalado-sem-docker.md): PostgreSQL instalado, sem Docker.
- [ADR-0014](0014-representante-etapas-unicas-e-cadastro-por-campo.md): campo inválido fica vazio, com aviso (P3).
- [ADR-0024](0024-bases-e-qualidade-dos-dados-na-tela.md): a base de teste, com o esperado × obtido.
- Dicionário de dados, seção 1: formato dos arquivos.
