# ADR-0026: Adicionar colaboradores e registros de fichas pela tela e acompanhar uma planilha online

- **Status:** aceita
- **Data:** 2026-12-18
- **Decisores:** Victor Moreira Cruz (as quatro decisões de negócio abaixo, em 18/12 às 08:17)

## Contexto e problema

Em 17/12, o Victor pediu:
1. um botão para **adicionar fichas** manualmente e outro para **adicionar colaboradores**;
2. uma opção para o sistema **se conectar a uma planilha online**. Quando ela for atualizada, o
   sistema também se atualiza. A planilha segue o padrão da base, e ele vai digitar dados nela para
   ver a sincronização funcionar;
3. na tela Bases, **quantas bases** o sistema tem e a opção de **adicionar a base online**.

Como estava antes desta decisão:
- uma base é uma pasta com os 4 CSVs. Cada importação **substitui** a base inteira e grava a
  impressão digital (SHA-256) de cada arquivo (ADR-0020 e ADR-0024);
- o tratamento (ADR-0011) julga cada linha **da planilha**. Nada entrava no sistema por outro
  caminho;
- a base enviada pela tela ficava numa pasta temporária, apagada logo depois da importação.

**Como deixar o Gestor adicionar dados pela tela e acompanhar uma planilha online sem criar um
segundo caminho para os dados (que fugiria das regras de tratamento) e sem perder nada na troca de
base?**

## Fatores de decisão

- **As mesmas regras para tudo:** um registro digitado na tela é julgado como uma linha da planilha.
- **Nada é apagado** (ADR-0011): o que foi digitado não pode sumir ao trocar a base.
- **Uma fonte da verdade:** com a planilha online em uso, os dados entram só por ela.
- **A comissão roda seguindo só o README:** as funções novas são opcionais. Sem internet e sem
  planilha, tudo funciona como antes (`alembic upgrade head` cria as tabelas novas).
- **Nenhum valor da base no código:** as listas dos formulários vêm da própria base.
- **Segurança:** só o Gestor muda dados. O servidor não pode baixar um endereço qualquer (SSRF). O
  link da planilha dá acesso aos dados, então não deve aparecer. Uma tela esquecida aberta precisa
  expirar do mesmo jeito.
- **Testes sem internet.**
- **Prazo:** entrega em 18/12, às 14h.

## Decisões de negócio (do Victor)

Perguntadas em 17/12 e respondidas em 18/12, às 08:17:

| Pergunta | Opções | Escolha |
|---|---|---|
| Qual serviço de planilha online? | Google Planilhas; Excel Online pessoal; Excel da Prefeitura (Microsoft 365) | **Google Planilhas** |
| O que acontece com os registros da tela quando a base muda? | Ficam com a base; somam com a planilha; são apagados na troca | **Ficam com a base** |
| Quem adiciona? | Só o Gestor; Gestor e Consulta | **Só o Gestor** |
| Fazer o commit do que estava pronto antes? | Sim; só o commit; deixar para o fim | **Sim** (commits 8e6d9d7 e 3ffabfb) |

## Decisões técnicas

### D1. Um registro da tela é uma linha a mais da planilha

O formulário vira **uma linha de texto** com as colunas do dicionário (datas `aaaa-mm-dd`, horas
`hh:mm`), guardada na tabela nova `registro_manual`, com:
- a **impressão digital da base** em que foi adicionado (o SHA-256 das 4 impressões dos arquivos);
- quem adicionou e quando.

Na importação, as linhas da tela daquela base entram **no fim** do arquivo, como se alguém as
tivesse acrescentado à planilha. Depois passam pelo **mesmo tratamento**: uma pessoa ausente no dia
ou um horário fora do expediente são sinalizados como na planilha. A impressão digital da base
continua sendo a dos arquivos originais. Por isso a tela Bases reconhece a base, e os registros
voltam quando ela é usada de novo.

A tabela `registro_manual` **não é apagada** na troca de base. É a decisão "ficam com a base": os
registros somem das telas quando outra base é usada e voltam com ela.

Alternativas: gravar direto nas tabelas tratadas (pularia as regras e seria apagado na próxima
importação) ou guardar os registros num arquivo da pasta da base (mexeria nos dados da comissão).

### D2. Os formulários

- **Adicionar ficha** (tela Fichas): um registro de uma etapa (distribuição, busca, recebimento...).
  Seguindo o dicionário, toda etapa tem área, só as etapas de busca (RED, REC e DEV) têm buscador e
  só o recebimento (REC) tem o resultado da conferência. A data precisa estar **no período da base
  em uso**: fora dele, o registro não entraria em nenhum cálculo. A pessoa precisa estar no cadastro.
  O `id_lancamento` é o maior da base + 1.
- **Adicionar colaborador** (tela Operadores): código único, nome, função, equipe, expediente
  (almoço dentro dele), jornada de 1 a 24 horas, folga e início na equipe. Usa a mesma validação da
  leitura do CSV, então a linha entra sem aviso.
- As listas (pessoas, etapas, áreas, funções, equipes) vêm da base em uso.
- Depois de gravar, a tela mostra **como o tratamento julgou** o registro: entrou nos cálculos, foi
  sinalizado ou foi descartado, com o motivo.
- **Só o Gestor** (permissão `importar`, a mesma de trocar a base).

### D3. A base em uso guarda o texto dos seus arquivos

A coluna nova `importacao.conteudo` guarda o texto dos 4 arquivos. Para adicionar um registro, o
sistema remonta a base a partir dele (os mesmos bytes, a mesma impressão digital) e trata tudo de
novo. Funciona até com uma base enviada pela tela, cuja pasta temporária já não existe. Se a base
remontada não der os mesmos bytes, nada é gravado.

### D4. A planilha online: Google Planilhas, lida pelo link

- A planilha tem **4 abas**, com os nomes dos arquivos do dicionário (`colaboradores`,
  `tipos_atividade`, `producao`, `ausencias`). Em cada aba, o cabeçalho fica na linha 1, com as
  colunas dos CSVs. Ela é compartilhada como **"Qualquer pessoa com o link" (Leitor)**.
- O Gestor cola o link na tela Bases. O sistema guarda **só o identificador** da planilha e monta
  sozinho o endereço de exportação do Google (`.../export?format=xlsx`).
- Cada aba vira o texto de um CSV, que passa pela **mesma importação** de uma pasta. O Google entrega
  datas e horas como datas, e elas voltam ao formato da base.
- **Em uso** quer dizer que a base em uso é a última versão lida da planilha (mesma impressão
  digital). Se o Gestor escolher outra base, a sincronização para sozinha, sem nenhum controle a mais.
- Com a planilha em uso, os botões "Adicionar" ficam **desligados**. Os dados entram pela planilha.
- A tela Bases conta a planilha no total ("3 bases no sistema: 2 em pastas e 1 planilha online") e
  oferece "Sincronizar agora", "Usar esta base" e "Desconectar".

Alternativas: Excel Online pessoal (a Microsoft muda o formato do download com frequência) e Excel da
Prefeitura (exige um aplicativo registrado pela TI no Microsoft 365, o que não dava para fazer até o
prazo). As duas ficaram como melhoria futura.

### D5. A sincronização: a tela aberta confere a planilha

Com a planilha em uso, toda tela aberta pergunta ao servidor, a cada `SEGUNDOS_ENTRE_VERIFICACOES`
(30 s), se a planilha mudou. O servidor baixa a planilha e compara a impressão digital. Se mudou,
importa, e a tela avisa e recarrega (se a pessoa estiver digitando num campo, só avisa).

- O servidor confere **no máximo uma vez a cada 15 s**, mesmo com várias telas abertas.
- A conferência **não conta como atividade**: a sessão expira 30 minutos depois do último clique, como
  antes. Depois de 30 minutos sem ninguém mexer, a tela para de perguntar.
- A conferência é aberta aos dois perfis, porque não recebe nada de quem chama: só confere a planilha
  que o Gestor conectou. Conectar, sincronizar e desconectar são só do Gestor.

Alternativas: uma tarefa no servidor, que conferiria mesmo sem tela aberta (o servidor de
desenvolvimento roda o código duas vezes, e a tarefa ficaria duplicada), ou um aviso do próprio Google
quando a planilha muda (exige um endereço público com HTTPS e login com OAuth).

## Segurança

- **SSRF:** o servidor só aceita links `https://docs.google.com/spreadsheets/d/<id>` (ou o
  identificador puro, só letras, números, - e _), e monta o endereço sozinho. Os redirecionamentos
  só são seguidos para servidores do Google, por HTTPS.
- O arquivo baixado precisa ser um `.xlsx` (assinatura `PK`). A página de login do Google é recusada
  com a mensagem "a planilha não está aberta para leitura". Há também tempo máximo (20 s) e tamanho
  máximo (10 MB).
- **O link dá acesso aos dados:** a tela mostra o identificador mascarado (`1AbC…9-ab`), e as
  mensagens de erro não o incluem.
- O download fica isolado em `repositories/google_planilhas.py`, o único ponto que usa a internet. Nos
  testes, ele é trocado por uma função que só dá erro: nenhum teste depende da internet.

## Consequências

Positivas:
- uma regra só para tudo: planilha, tela e planilha online passam pelo mesmo tratamento;
- nada se perde na troca de base; cada registro da tela tem autor e data;
- para a comissão, nada muda: as funções novas só aparecem para quem as usa.

Negativas e limitações (vão para `docs/limitacoes-e-melhorias.md`):
- **"Tempo real" é "até 30 segundos, com uma tela aberta".** Sem nenhuma tela aberta, a planilha só
  é lida quando alguém abre o sistema.
- **Link aberto:** quem tem o link lê a planilha. Em produção, o caminho é o Microsoft 365 da
  Prefeitura, com login e permissão.
- **O Google corrige datas e horas que reconhece** (ex.: `03/03/2026` vira data). Numa planilha online,
  esse tipo de inconsistência pode chegar já corrigido e não aparecer na Qualidade dos dados.
- Os registros da tela só podem ser **adicionados**: corrigir ou excluir pela tela fica para depois.
- Duas conferências ao mesmo tempo podem importar a mesma versão duas vezes. Não causa erro: a
  segunda importação espera a primeira (ADR-0020).
- Adicionar um registro trata a base inteira de novo (cerca de 1 segundo com a base fornecida, nos testes).
- Uma planilha com **exatamente** o conteúdo de uma base da lista **é** aquela base (mesma impressão
  digital, ADR-0024): os registros adicionados nela vêm juntos, e as duas aparecem "em uso". Foi o que
  o teste mostrou ao montar a planilha a partir da base fornecida: os CSVs saem iguais, byte a byte.

## Referências

- ADR-0011 (tratamento no nível do campo), ADR-0018 (acesso), ADR-0020 (importação pela tela),
  ADR-0024 (bases e impressão digital).
- Código: `services/registros_manuais.py`, `services/planilha_online.py`,
  `repositories/google_planilhas.py`, `repositories/planilha_online_repository.py`,
  `controllers/cadastro_controller.py` e a migration `0003`.
- Testes: `tests/unitarios/test_registros_manuais.py`, `tests/unitarios/test_planilha_online.py`,
  `tests/rotas/test_registros_e_planilha_rotas.py` e `tests/integracao/test_registros_e_planilha_banco.py`.
