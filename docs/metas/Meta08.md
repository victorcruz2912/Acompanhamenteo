# Meta 08: entrega

- **Período:** 18/12/2026
- **Branch:** `meta/08-entrega`
- **Status:** concluída

## Objetivo

Deixar o protótipo pronto para a comissão: atender aos últimos pedidos do Victor (adicionar
fichas e colaboradores pela tela e acompanhar uma planilha online), garantir que o sistema rode só
com o README e com uma base de verificação diferente da fornecida, e completar a documentação da
entrega (limitações, declaração de uso de IA).

## O que foi feito

- **Registros pela tela e planilha online**
  ([ADR-0026](../adr/0026-registros-pela-tela-e-planilha-online.md)), pedidos pelo Victor em 17/12,
  com as decisões dele em 18/12:
  - **Adicionar ficha** (tela Fichas) e **Adicionar colaborador** (tela Operadores), só para o
    Gestor. Cada registro vira uma linha a mais da planilha e passa pelas mesmas regras de
    tratamento; a tela mostra o que o tratamento fez com ele (entrou nos cálculos, sinalizado ou
    fora dos cálculos, com o motivo). Os campos são conferidos antes, com mensagens em português
    (ex.: "No recebimento (REC), informe o resultado da conferência.");
  - os registros **ficam com a base** em que foram adicionados (pela impressão digital), com quem
    e quando: se outra base for usada, eles saem; se a base voltar, eles voltam;
  - **planilha online** (Google Planilhas, pelo link "Qualquer pessoa com o link"): conectada na
    tela Bases; com uma tela aberta, o sistema a confere a cada 30 segundos e, se ela mudou,
    importa de novo e avisa na tela. Enquanto ela está em uso, os botões de adicionar ficam
    desligados (a planilha é a fonte única);
  - **tela Bases:** quantas bases o sistema tem ("3 bases no sistema: 2 em pastas e 1 planilha
    online"), o cartão da planilha (conectada por quem, última conferência, última mudança lida) e
    a seção "Adicionar uma base online";
  - **segurança:** o sistema só acessa o endereço de exportação do próprio Google, com o código da
    planilha conferido, limite de tempo e de tamanho, e redirecionamentos só para o Google; a
    conferência automática não conta como atividade, para a sessão continuar expirando;
  - **banco:** a migração `0003` cria as tabelas `registro_manual` e `planilha_online` e guarda o
    texto dos arquivos de cada importação (`importacao.conteudo`), para remontar a base com os
    registros ([modelo-de-dados.md](../modelo-de-dados.md)).
- **Execução pela comissão** ([ADR-0025](../adr/0025-execucao-pela-comissao.md)):
  - o sistema rodou com **11 bases alteradas** a partir da fornecida (outros códigos e datas,
    linhas fora de ordem, colunas em outra ordem, linhas com problemas, arquivos fora do formato);
    os três problemas encontrados foram corrigidos (ver abaixo);
  - testes novos com essas bases: `tests/integracao/test_bases_alteradas.py` e
    `tests/rotas/test_base_com_problemas_rotas.py`. Com outros códigos de pessoas e de fichas,
    outros nomes e as datas 9 semanas depois, o resultado é **exatamente** o da base fornecida:
    nenhum valor da base está no código;
  - o CI passou a rodar também os passos 5 a 7 do README (tabelas, importação das duas bases do
    projeto e criação dos usuários), numa máquina limpa.
- **Documentação da entrega:**
  - [limitacoes-e-melhorias.md](../limitacoes-e-melhorias.md): as limitações registradas nas ADRs,
    por assunto, e as melhorias sugeridas, em ordem de prioridade;
  - [declaracao-uso-ia.md](../declaracao-uso-ia.md): as ferramentas de IA usadas, para quê e como o
    resultado foi conferido;
  - README: a quarta forma de usar uma base (planilha online), o que acontece com um arquivo fora
    do formato, o resultado esperado dos testes e os documentos novos;
  - [regras-de-negocio.md](../regras-de-negocio.md): as premissas dos registros pela tela, da
    planilha online, dos valores a mais numa linha e do formato dos arquivos.

## Problemas encontrados e soluções

- **Uma linha com valores a mais derrubava a importação.** Um ponto e vírgula sem aspas dentro da
  observação cria uma coluna a mais, e o leitor passava esse valor sem nome adiante, o que dava
  um erro interno (erro 500 na tela). A base de verificação pode ter exatamente isso. Solução: os
  valores a mais são desconsiderados, com aviso, e o restante da linha vale, como um campo
  inválido (ADR-0014, P3). Um ponto e vírgula sobrando no fim da linha, sem valor, não gera aviso.
- **A mensagem de arquivo fora do UTF-8 nunca aparecia.** A tela já tinha uma mensagem clara, mas o
  erro de codificação do Python é um tipo de `ValueError`, que era tratado antes. A tela mostrava
  "'utf-8' codec can't decode byte 0xe7...". Solução: o leitor converte o problema numa mensagem
  com o nome do arquivo e o formato esperado, e a tela e o comando a mostram. O comando de
  importação também deixou de terminar com um erro do Python quando a produção não tem nenhuma
  data válida.
- **Os motivos dos avisos estavam em inglês.** As mensagens do Pydantic ("String should have at
  least 1 character") chegavam à tela Qualidade dos dados. Solução: os tipos de erro mais comuns
  são traduzidos ("equipe: vazio", "jornada_diaria_h: acima do máximo (24)").
- **O teste do HTML escapado não provava nada na primeira versão.** Ele procurava
  `<script>alert(1)</script>`, mas o sistema grava os códigos de ficha em maiúsculas. Solução: o
  teste procura o código como ele é gravado e confere que ele aparece **escrito** na tela Fichas.
- **Os registros da tela precisavam voltar com a mesma base.** A base é identificada pela
  impressão digital dos arquivos, mas a base em uso nem sempre está numa pasta (pode ter sido
  enviada pela tela). Solução: cada importação guarda o texto dos 4 arquivos; ao adicionar um
  registro, o sistema remonta a base com esse texto e confere que a impressão digital é a mesma
  antes de gravar. Se não for, nada é gravado, para o registro não ficar sem base.
- **O Google transforma datas e horas.** A planilha online devolve datas e horas como valores do
  próprio Google, e não como o texto digitado. Solução: o sistema os escreve de volta no formato do
  dicionário (`aaaa-mm-dd`, `hh:mm`). O teste com a base fornecida montada numa planilha deu os
  mesmos arquivos, byte a byte. Consequência registrada na ADR-0026: uma planilha igual a uma base
  da lista **é** aquela base.
- **A conferência automática manteria a sessão aberta para sempre.** Ela roda a cada 30 segundos,
  e cada requisição renovava a sessão. Solução: a conferência não conta como atividade, e a tela
  para de conferir depois de 30 minutos sem uso; um teste confere que a sessão continua expirando.
- **Conferência visual das telas novas** (capturas do navegador): a coluna "Em" vazia, a data no
  formato `aaaa-mm-dd`, o título da tabela encostado na borda e o campo "Nome" esticado. Todos
  corrigidos antes da entrega.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 821 testes aprovados |
| `alembic upgrade head` | A migração `0003` (`a6c2d8f41e93`) aplicada |
| Fichas, como gestor | O botão **Adicionar ficha**; como consulta, o botão não aparece (e `/fichas/adicionar` dá 403) |
| Adicionar ficha: uma RED, num dia útil da base, com uma ficha nova, um líder e um buscador do cadastro | "Registro da ficha ... adicionado." e "O registro entrou nos cálculos, sem nenhum problema."; o link "Ver a ficha" leva à ficha, na tela Fichas |
| Adicionar ficha: um REC sem o resultado da conferência | "No recebimento (REC), informe o resultado da conferência.", com os valores preenchidos mantidos |
| Operadores → Adicionar colaborador | A pessoa nova aparece na lista de Operadores e pode ser escolhida no formulário de ficha |
| Bases | "2 bases no sistema", com "2 em pastas e nenhuma planilha online" |
| Bases → "Usar esta base" na Base de teste e depois na Base fornecida | Os registros adicionados na base fornecida saem e voltam com ela |
| Bases → Conectar uma planilha online com um link que não é do Google Planilhas | "A planilha não foi conectada.", com o motivo |
| `python -m database.seeds.importar --pasta <pasta com um CSV salvo em Windows-1252>` | "ERRO: ... não está em UTF-8 ..." e "Nada foi gravado: a base anterior continua no banco." |
| Tela Qualidade dos dados | O cartão "Avisos da leitura dos arquivos"; na base fornecida, "Nenhum aviso: os arquivos foram lidos sem problemas." |
| CI no GitHub | Verde, com o passo "Seguir o README (tabelas, as duas bases do projeto e os usuários)" |

## Próximos passos

O protótipo está entregue. As melhorias sugeridas, em ordem de prioridade, estão em
[limitacoes-e-melhorias.md](../limitacoes-e-melhorias.md). A apresentação é em 05/01/2027.
