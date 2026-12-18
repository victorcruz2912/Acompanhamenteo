# ADR-0024: Mostrar as bases e a qualidade dos dados na tela, com uma base de teste gerada por simulação

- **Status:** aceita
- **Data:** 2026-12-17
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Em 17/12, o Victor pediu três coisas:
1. na tela de importação, **quantas bases** o sistema tem e **qual base está como parâmetro** do
   sistema;
2. uma **nova base de dados**, criada a partir da que existe, para testar o sistema com outra base;
3. uma aba **"Qualidade dos dados"** com as informações que foram tratadas da planilha.

Como estava antes desta decisão:
- o banco guarda uma base por vez, e cada importação substitui a base inteira (ADR-0020);
- a tela "Importar dados" só recebia os 4 CSVs;
- a pasta `database/dados` estava fixa no comando de importação, e não era um parâmetro;
- cada importação já gravava a origem, o período, os avisos e a impressão digital (SHA-256) de cada
  arquivo (Meta 03);
- o tratamento grava, campo a campo, o que fez com cada registro (ADR-0011), mas a interface só
  mostrava as contagens da pergunta 4, no relatório. O registro por registro não aparecia;
- o sistema só tinha sido testado com a base fornecida. A base de verificação da comissão tem
  "outras inconsistências".

**Como mostrar quantas bases existem e qual está em uso, testar o sistema com uma segunda base e
mostrar, registro por registro, o que o tratamento fez? Tudo sem mudar o banco e sem valores da
base no código.**

## Fatores de decisão

- **A comissão roda o sistema seguindo só o README**, com a base de verificação. Escolher a base não
  pode exigir passos novos.
- **Nenhum valor da base no código.**
- **O banco não muda** (nenhuma migração) e **nada é apagado** (ADR-0011), como na ADR-0023.
- **Segurança:**
  - o formulário não pode deixar escolher um caminho qualquer do computador;
  - a tela não mostra o caminho completo do computador.
- **Privacidade** (ADR-0018): o tipo da ausência só aparece para o Gestor. A exportação (CSV) só
  fica para quem pode exportar.
- **Testes:** a base nova precisa de um resultado esperado calculado **sem** o sistema. Só assim
  existe um teste de verdade de esperado × obtido.

## Opções consideradas

Onde ficam as bases:
1. **Catálogo de pastas:**
   - a pasta `database/dados` (parâmetro `PASTA_DAS_BASES`) é a base padrão;
   - cada subpasta dela que tenha os 4 CSVs é outra base;
   - a base em uso é a importada no banco, reconhecida pela impressão digital dos arquivos.
2. Catálogo no banco: uma tabela das bases enviadas, que guarda os arquivos.
3. Várias bases no banco ao mesmo tempo, com um seletor em cada tela.

Como criar a base de teste:
- A. **Simulação:**
  - um gerador simula outra equipe trabalhando e planta inconsistências conhecidas;
  - o próprio gerador calcula o resultado esperado.
- B. Copiar a base fornecida e trocar valores à mão.
- C. Embaralhar a base fornecida (trocar códigos e datas).

Onde mostrar o que foi tratado:
- I. **Uma tela própria**, com as ocorrências gravadas na importação.
- II. Ampliar a seção da pergunta 4 do relatório.

## Decisões

Escolhemos a **opção 1**, a **opção A** e a **opção I**.

### D1. As bases: catálogo de pastas

- **O parâmetro:**
  - `PASTA_DAS_BASES`, em `backend/config/parametros.py`, aponta para `database/dados`, a **base
    padrão** do sistema;
  - é a pasta que o comando `python -m database.seeds.importar` carrega quando não recebe `--pasta`.
- **As outras bases:**
  - cada subpasta de `PASTA_DAS_BASES` que tenha os 4 CSVs é outra base;
  - o nome e a descrição vêm do título e do primeiro parágrafo do `LEIAME.md` da pasta. Sem
    `LEIAME.md`, vale o nome da pasta.
- **A contagem** ("N bases no sistema") inclui só as bases completas. Uma pasta incompleta aparece
  na lista, com o que falta, e não pode ser usada.
- **A base em uso** é a importada no banco. Ela é reconhecida comparando a impressão digital
  (SHA-256) dos 4 arquivos: se um único byte mudou, é outra base.
  - Se a base em uso não está na lista, a tela avisa. Isso acontece quando ela foi enviada pela
    tela, veio de outra pasta ou teve os arquivos mudados depois da importação.
- **"Usar esta base"** (só o Gestor, permissão `importar`):
  - o formulário envia só a **chave** da base, que é o nome da subpasta;
  - o servidor confere a chave contra a lista que ele mesmo montou, então ninguém escolhe um
    caminho qualquer do computador;
  - a importação é a mesma do comando: trata os dados e **substitui a base inteira**, para todos;
  - a origem gravada é "<nome da base>, escolhida na tela Bases por <login>".
- **O envio dos 4 CSVs pela tela** (ADR-0020) continua, na mesma tela. A base enviada fica em uso,
  mas não entra na lista. Para guardá-la, os 4 arquivos vão numa subpasta.
- **Os caminhos:** a tela mostra só caminhos relativos ao projeto (`database/dados/...`). Fora do
  projeto, mostra só o nome da pasta.
- **No menu:** "Importar dados" passa a se chamar **"Bases"**. O endereço antigo (`GET /importar`)
  leva à tela nova.

### D2. A base de teste: simulação

O gerador é o `database/seeds/gerar_base_de_teste.py`. Ele grava a base de teste em
`database/dados/base-de-teste/`, com um `LEIAME.md` que traz o resultado esperado e a lista das
inconsistências plantadas.

- **Do modelo, o gerador lê só a estrutura:** as colunas, os tipos de atividade e a função de quem
  registra cada etapa. Os valores são outros:
  - outro período: 3 semanas, em maio de 2026;
  - outra equipe: 12 pessoas com outros códigos e nomes fictícios;
  - outras folgas;
  - férias de um líder (o chefe cobre) e de um buscador;
  - um buscador que entra no meio do período.
- **32 inconsistências plantadas no arquivo de produção**, em linhas conhecidas:
  - pelo menos uma de cada uma das 19 regras ativas;
  - o alerta da ADR-0023 (ficha com 5 tentativas sem PER).
- **Mais 4 inconsistências nas tabelas de apoio:** jornada "8h", folga com data em outro formato,
  ausência repetida e pessoa inexistente.
- **Semente fixa:** o sorteio dá sempre os mesmos arquivos. Um teste confere que os arquivos da
  pasta são iguais aos que o gerador produz.
- **Esperado × obtido:**
  - `tests/integracao/test_base_de_teste.py` compara o que a simulação calculou com o que o sistema
    calcula: as ocorrências de cada linha plantada, a situação de cada ficha, o período, os avisos
    e a pergunta 7;
  - `tests/rotas/test_base_de_teste_rotas.py` abre todas as telas e o relatório completo com essa
    base, nos dois perfis.
- **A aplicação não usa o gerador.** Ele é uma ferramenta de teste.

### D3. A qualidade dos dados: uma tela própria

- **Endereços e permissões:**
  - a tela fica em `/qualidade` e os dois perfis a veem (permissão `ver_indicadores`);
  - o CSV com todos os registros (`/qualidade.csv`) é só de quem pode exportar, ou seja, o Gestor.
- **O que a tela mostra:**
  - **o resumo:** as mesmas contas da pergunta 4. Cada linha conta uma vez: descartada; senão,
    sinalizada; senão, corrigida;
  - **uma tabela por regra:** o que veio na planilha, o que o sistema fez, quantos registros e o
    link para eles;
  - **cada registro tratado:** a linha da planilha, a data, a ficha, a etapa, a regra, o que foi
    feito, o valor que veio → o valor usado e o motivo;
  - **os avisos das tabelas de apoio.**
- **As abas** separam pelo que foi feito:
  - Problemas, a aba aberta ao entrar: os descartados, os sinalizados e os corrigidos juntos;
  - Descartados, Sinalizados e Corrigidos;
  - **Situações válidas:** a cobertura do chefe (RN-017), que não é problema
    (`ACOES_SEM_PROBLEMA`).
- **Os filtros:** por regra, e uma busca pela ficha ou pela linha.
- **Nada é recalculado:** a tela lê as ocorrências gravadas na importação.
- **Privacidade:**
  - sem a permissão `ver_ausencias`, o tipo da ausência sai do motivo: "estava ausente (folga)"
    vira "estava ausente";
  - quem faltou continua aparecendo, porque a ADR-0018 restringe o tipo da ausência, e não o nome.
- **Campo sem valor usado:** a tela diz o que aconteceu com ele:
  - hora: "desconsiderada";
  - responsável: "sem crédito";
  - buscador: "não identificado";
  - id_lancamento: "chave própria do sistema";
  - registro descartado: "fora dos cálculos".

### D4. A ordem do menu

A ordem fica: Acompanhar produtividade, Operadores, Fichas, **Qualidade dos dados**, Relatório e
**Bases**. A tela Bases só aparece para o Gestor.

Bases fica no fim por dois motivos:
- é a tela menos usada (uma vez por base);
- é a única que muda os dados de todos.

## Prós e contras das opções

### Opção 1: catálogo de pastas (escolhida)

- ✅ Nenhuma migração nem tabela nova, e a base em uso continua vindo da importação: uma fonte da
  verdade só.
- ✅ A comissão pode usar a base de verificação de três jeitos, todos no README:
  - uma subpasta escolhida na tela;
  - o envio dos arquivos;
  - o comando com `--pasta`.
- ✅ A impressão digital prova quais arquivos geraram os números.
- ❌ Uma base enviada pela tela não fica guardada na lista.
- ❌ Duas pastas com os mesmos arquivos aparecem as duas "Em uso", porque são a mesma base.
- ❌ A lista lê os arquivos a cada vez que a tela abre. Hoje isso leva milissegundos.

### Opção 2: catálogo no banco

- ✅ Guardaria as bases enviadas.
- ❌ Exige migração e guardar arquivos no banco: mais código e mais superfície de ataque.

### Opção 3: várias bases ao mesmo tempo

- ✅ Permitiria comparar duas bases lado a lado.
- ❌ Toda consulta e toda tela precisariam de um filtro de base. Seria uma mudança grande a um dia
  da entrega, e o desafio é de um núcleo, com uma base.

### Opção A: simulação (escolhida)

- ✅ O resultado esperado é calculado sem o sistema: é um esperado × obtido de verdade.
- ✅ Cobre todas as regras, inclusive as que a base fornecida não tem: RN-016, RN-024, RN-025 e a
  5ª tentativa sem PER.
- ✅ Gera sempre os mesmos arquivos (semente fixa).
- ❌ O gerador é mais um código para manter. Se uma regra mudar, o esperado dele também muda, e é
  para isso que ele serve: o teste falha quando a regra muda.

### Opção B: editar à mão

- ✅ É simples.
- ❌ Não tem um esperado independente, cobre poucos casos e é fácil errar.

### Opção C: embaralhar a base fornecida

- ✅ É rápido.
- ❌ Repete as inconsistências da base fornecida, então não testa "outras inconsistências".

### Opção I (escolhida) e opção II

- I:
  - ✅ um lugar só, para os dois perfis, com o detalhe de cada registro;
  - ❌ é uma tela a mais.
- II:
  - ✅ nenhuma tela nova;
  - ❌ o relatório é sobre produtividade, e a lista de registros se perderia nele.

## Consequências

- **Positivas:**
  - a chefia vê qual base está em uso e troca de base com um clique;
  - a comissão pode usar a base de verificação de três jeitos;
  - cada registro tratado aparece com o valor que veio e o valor usado;
  - os testes rodam o sistema inteiro com uma segunda base (714 testes na entrega da Meta 07).
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - a base enviada pela tela não fica na lista;
  - trocar a base troca para todos, porque o sistema tem uma base por vez;
  - a base de teste é sintética: ela testa as regras, não o comportamento real de uma equipe.
- **Como cumprir:**
  - uma regra nova de tratamento precisa da sua linha em `qualidade.REGRAS` (um teste confere) e,
    se possível, de uma inconsistência plantada no gerador;
  - uma ação nova de ocorrência precisa do seu nome em `qualidade.ACOES` (um teste confere).

## Referências

- **Código:**
  - `backend/services/`: `bases.py`, `qualidade.py`, `importacao_service.py`
    (`impressao_digital`) e `acompanhamento_service.py`;
  - `backend/controllers/`: `importacao_controller.py`, `acompanhamento_controller.py` e
    `apoio.py`;
  - `backend/routes/acompanhamento_routes.py` e `backend/validators/telas_schemas.py`;
  - `backend/config/parametros.py` (`PASTA_DAS_BASES`);
  - `database/seeds/`: `gerar_base_de_teste.py` e `importar.py`;
  - `frontend/paginas/`: `bases.html`, `qualidade.html`, `base.html`, `_macros.html` e
    `_icones.html`;
  - `frontend/css/estilo.css`.
- **Dados:** `database/dados/LEIAME.md` e `database/dados/base-de-teste/`.
- **Testes:**
  - `tests/unitarios/`: `test_bases.py` e `test_qualidade.py`;
  - `tests/rotas/`: `test_bases_e_qualidade_rotas.py`, `test_base_de_teste_rotas.py` e
    `test_acompanhamento_rotas.py`;
  - `tests/integracao/test_base_de_teste.py`.
- **ADRs:** 0011, 0018, 0020, 0021 e 0023.
