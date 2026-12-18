# Acompanhamento de Produtividade

Protótipo de ferramenta para acompanhar a produtividade diária de um núcleo de
desarquivamento: consultar a produção por período, comparar períodos, sinalizar
diferenças explicando o motivo, tratar dados ausentes e duplicados e gerar um
relatório de rotina.

> Protótipo para avaliação técnica. Usa **apenas dados fictícios** e não deve ser
> usado em produção.

## Tecnologias

| Para quê | Tecnologia | Por quê |
|---|---|---|
| Arquitetura | Monólito em camadas | [ADR-0002](docs/adr/0002-monolito-em-camadas.md) |
| Aplicação web | Flask 3 | [ADR-0003](docs/adr/0003-framework-web-flask.md) |
| Banco de dados | PostgreSQL 17 | [ADR-0004](docs/adr/0004-banco-de-dados-postgresql.md), [ADR-0007](docs/adr/0007-postgresql-instalado-sem-docker.md) |
| Acesso a dados e migrations | SQLAlchemy 2 e Alembic | [ADR-0005](docs/adr/0005-acesso-a-dados-sqlalchemy-alembic.md) |
| Validação de entrada | Pydantic 2 | [ADR-0006](docs/adr/0006-validacao-de-entrada-pydantic.md) |
| Testes | pytest | [ADR-0008](docs/adr/0008-testes-com-pytest.md) |

Todas as decisões estão em [`docs/adr/`](docs/adr/README.md).
O histórico da construção está em [`docs/metas/`](docs/metas/README.md).
O modelo de dados, as regras e o tratamento da base estão em
[`docs/modelo-de-dados.md`](docs/modelo-de-dados.md), [`docs/regras-de-negocio.md`](docs/regras-de-negocio.md)
e [`docs/tratamento-dos-dados.md`](docs/tratamento-dos-dados.md).
O que o protótipo não faz e as melhorias sugeridas estão em
[`docs/limitacoes-e-melhorias.md`](docs/limitacoes-e-melhorias.md), e o uso de inteligência
artificial está declarado em [`docs/declaracao-uso-ia.md`](docs/declaracao-uso-ia.md).

## Pré-requisitos

- **Python 3.11 ou superior.** Confira com `python --version`.
- **PostgreSQL 17**, instalado com o instalador oficial, incluindo as *Command Line Tools*.
  Tenha em mãos a senha do usuário `postgres`, definida na instalação.

## Como instalar e rodar (Windows, PowerShell)

Todos os comandos são executados **na pasta raiz do projeto**.

### 1. Criar e ativar o ambiente virtual do Python

O ambiente virtual isola as bibliotecas deste projeto das de outros projetos.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear a ativação, rode uma vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` e tente de novo.
Com o ambiente ativo, o terminal mostra `(.venv)` no início da linha.

### 2. Instalar as dependências

```powershell
pip install -r requirements.txt
```

### 3. Criar o usuário e os bancos no PostgreSQL

Escolha uma senha para o usuário da aplicação e troque `ESCOLHA_UMA_SENHA` abaixo.
O psql vai pedir a senha do usuário `postgres`.

```powershell
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres -v senha_app="ESCOLHA_UMA_SENHA" -f database/criar_banco.sql
```

Isso cria o usuário `produtividade_app` (sem poderes de administrador), o banco
`produtividade` e o banco de testes `produtividade_teste`. As tabelas **não** são
criadas aqui (veja o passo 5).

### 4. Configurar o arquivo `.env`

```powershell
Copy-Item .env.example .env
```

Abra o `.env` e:

- troque `SUA_SENHA_AQUI` (nas duas URLs) pela senha escolhida no passo 3;
- troque `SECRET_KEY` por uma chave gerada com:
  `python -c "import secrets; print(secrets.token_hex(32))"`
  (a aplicação não sobe com a chave de exemplo);
- preencha `GESTOR_SENHA` e `CONSULTA_SENHA` (pelo menos 8 caracteres, com letra e número).
  Os logins já vêm preenchidos (`chefe` e `consulta`) e podem ser trocados. Elas são usadas no passo 7.

O `.env` contém senhas e **nunca** vai para o repositório (está no `.gitignore`).

### 5. Criar as tabelas (migrations)

```powershell
alembic upgrade head
```

### 6. Importar a base

```powershell
python -m database.seeds.importar
```

Lê os 4 CSVs de `database/dados/` (a base padrão do sistema, parâmetro `PASTA_DAS_BASES`),
aplica o tratamento dos dados e grava no banco. Ao final, mostra um resumo: lançamentos
descartados e sinalizados, situação das fichas e a verificação de coerência.

Para importar **outra base** com a mesma estrutura, há quatro jeitos
([ADR-0024](docs/adr/0024-bases-e-qualidade-dos-dados-na-tela.md)). Todos substituem a base
inteira:

1. pelo comando, indicando a pasta:

   ```powershell
   python -m database.seeds.importar --pasta C:\caminho\da\outra\base
   ```

2. pela tela **Bases** (perfil Gestor): salve os 4 CSVs numa subpasta de `database/dados/` e clique
   em "Usar esta base";
3. pela tela **Bases**, enviando os 4 arquivos;
4. pela tela **Bases**, conectando uma **planilha online** do Google Planilhas (opcional, precisa de
   internet; veja "Adicionar dados pela tela e planilha online", abaixo).

O período é inferido dos dados. Para informá-lo: `--inicio 2026-03-02 --fim 2026-03-15`.

Uma linha com problema **não interrompe** a importação: ela é tratada pelas regras e aparece na tela
**Qualidade dos dados**. Um arquivo fora do formato do dicionário (que não está em UTF-8, separado
por vírgula ou sem uma coluna) é recusado com uma mensagem que diz qual arquivo e por quê, e nada é
gravado: a base anterior continua em uso
([ADR-0025](docs/adr/0025-execucao-pela-comissao.md)). No Excel, salve como **"CSV UTF-8
(delimitado por vírgulas)"**: com o Windows em português, o Excel separa os campos com ponto e vírgula.

O projeto traz uma **base de teste**, em `database/dados/base-de-teste/`: outra equipe, 3 semanas
e 32 inconsistências plantadas, com o resultado esperado no `LEIAME.md` da pasta. Para usá-la:
`python -m database.seeds.importar --pasta database/dados/base-de-teste`, ou "Usar esta base" na
tela Bases. Para gerá-la de novo: `python -m database.seeds.gerar_base_de_teste` (o resultado é
sempre o mesmo).

### 7. Criar os usuários

```powershell
python -m database.seeds.criar_usuarios
```

Cria os dois usuários do `.env`, gravando no banco só o hash da senha
([ADR-0018](docs/adr/0018-controle-de-acesso.md)):

| Perfil | Vê |
|---|---|
| Gestor (`GESTOR_LOGIN`) | Tudo, inclusive o alerta da pergunta 3, o tipo das ausências e a exportação |
| Consulta (`CONSULTA_LOGIN`) | Os indicadores das perguntas 1, 2 e 4 a 8 e os alertas de fichas |

Depois disso, as senhas podem ser apagadas do `.env`. Para trocar uma senha (ou desbloquear um
usuário depois de 5 senhas erradas), mude-a no `.env` e rode o comando de novo.

### 8. Rodar os testes

```powershell
python -m pytest
```

O resultado esperado é **854 passed**. Os testes usam só o banco de teste
(`DATABASE_URL_TESTE`) e não acessam a internet. Entre eles, a base de teste e bases alteradas a partir
da fornecida (outros códigos e datas, linhas com problemas, arquivos fora do formato), que conferem
que o sistema funciona com uma base de verificação
([ADR-0025](docs/adr/0025-execucao-pela-comissao.md)).

Para ver também a cobertura: `python -m pytest --cov=backend --cov-report=term-missing`.

O CI do GitHub roda os mesmos testes e os passos 5 a 7 deste README numa máquina limpa, a cada envio.

### 9. Rodar a aplicação

```powershell
python -m backend.server.main
```

Abra <http://127.0.0.1:5000/saude>. A resposta esperada é:

```json
{"aplicacao": "ok", "banco": "ok"}
```

Se aparecer `"banco": "indisponivel"`, confira se o serviço do PostgreSQL está
rodando e se a senha no `.env` está correta.

Depois, abra <http://127.0.0.1:5000/> e entre com um dos usuários criados no passo 7.
O menu tem seis telas ([ADR-0021](docs/adr/0021-cinco-telas-e-painel-de-produtividade.md) e
[ADR-0024](docs/adr/0024-bases-e-qualidade-dos-dados-na-tela.md)):

| Tela | O que mostra |
|---|---|
| **Acompanhar produtividade** (página inicial) | O painel do período (atalhos: período todo, última semana, último dia, ou outras datas): fichas encontradas por dia, fichas **ainda em busca** (pendências), em qual busca as fichas foram encontradas, resultado por área e as buscas de cada pessoa. Para o Gestor, também quem está fora do padrão dos colegas |
| **Operadores** | A lista com os nomes; ao escolher um, a produção da pessoa no período: buscas por dia, fichas encontradas, dias disponíveis, jornada em busca e dias sem registro. Para o Gestor, o botão **Adicionar colaborador** |
| **Fichas** | Cada ficha com a prioridade, a situação (encontrada, pendente ou não encontrada), as tentativas (a data, quem buscou e o resultado de cada uma), a data da distribuição, quando foi encontrada e quem a encontrou; abas e busca pelo número. Com o filtro **Dia**: as fichas daquele dia, a situação de cada uma no fim do dia e os **alertas do dia**, do mais grave para o menos grave ([ADR-0023](docs/adr/0023-percurso-da-ficha-fila-e-alertas.md)). Para o Gestor, o botão **Adicionar ficha** |
| **Qualidade dos dados** | O que o tratamento fez com a planilha da base em uso: o resumo, cada regra com o que veio e o que o sistema fez, e cada registro tratado (a linha da planilha, a ficha, o valor que veio e o valor usado, o motivo), em abas: problemas, descartados, sinalizados, corrigidos e situações válidas. Para o Gestor, o CSV com todos os registros |
| **Relatório** | Monta o relatório de rotina: escolha os filtros e os assuntos e clique em **Baixar relatório em PDF** (o arquivo vai para a pasta de downloads do computador) ou em **Imprimir relatório** (o relatório abre numa nova aba, já com a janela de impressão). Nada aparece embaixo do formulário ([ADR-0027](docs/adr/0027-relatorio-em-pdf-e-impressao.md)) |
| **Bases** (só o Gestor) | Quantas bases o sistema tem (as pastas e a planilha online), qual está em uso e qual é a padrão (o parâmetro `PASTA_DAS_BASES`); "Usar esta base" troca a base em uso, e o envio dos 4 CSVs também. As duas formas **substituem a base** e mostram o resumo do tratamento (o mesmo que o passo 6). Também conecta a **planilha online** |

Nas telas, os números aparecem simplificados (sem casas desnecessárias); o relatório e o CSV
mantêm as casas completas. O tema escuro e o tamanho da letra ficam nos botões do topo.

O **sino** no topo de todas as telas mostra os alertas de fichas urgentes e de atenção do último
dia da base, com o link para todos os alertas do dia
([ADR-0023](docs/adr/0023-percurso-da-ficha-fila-e-alertas.md)). Para o Gestor, ele também avisa
quem está abaixo do padrão dos colegas no período todo da base, com os números, o link para a
pessoa e o link para o cálculo ([ADR-0022](docs/adr/0022-sino-de-alertas-e-cartao-de-buscas.md)).

- **PDF e impressão:** o PDF do Relatório tem um sumário com a página de cada assunto, um
  marcador por assunto e as mesmas contas da tela; cada perfil recebe só os assuntos que pode ver.
  As outras telas imprimem sem o menu e sem os formulários (Ctrl+P). Os links "Ver o cálculo no
  relatório" abrem a página do relatório, que também tem **Baixar em PDF**;
- **CSV** (só o perfil Gestor): um link em cada tabela do Relatório, com os filtros aplicados,
  pronto para o Excel em português.

Onde está a resposta de cada pergunta do desafio:

| Pergunta | Onde |
|---|---|
| 1 | Relatório → Produção por pessoa, dia, semana e tipo de atividade; também em Operadores |
| 2 | Relatório → Evolução semana a semana (com a base inteira: semana 2 × semana 1); no painel, "Última semana" |
| 3 | Relatório → Pontos de atenção; também em Acompanhar produtividade e em Operadores (só o Gestor) |
| 4 | Tela Qualidade dos dados (registro por registro); Relatório → Qualidade dos dados (vem desmarcado: marque para ver); e o resumo na tela Bases, depois de importar |
| 5 e 6 | Relatório → Tempo em busca e distribuição da jornada; o % da jornada também no painel e em Operadores |
| 7 | Relatório → Dias sem lançamento e sem ausência; também no painel e em Operadores |
| 8 | Relatório → Solicitações atendidas e não atendidas; no painel (encontradas e ainda em busca) e em Fichas |

### Adicionar dados pela tela e planilha online (opcional)

[ADR-0026](docs/adr/0026-registros-pela-tela-e-planilha-online.md). Nada disso é preciso para
avaliar o sistema com a base fornecida ou com outra base.

- **Adicionar ficha** (tela Fichas) e **Adicionar colaborador** (tela Operadores), só para o Gestor:
  o registro vira uma linha a mais da planilha e passa pelas **mesmas regras de tratamento**. A tela
  mostra na hora se ele entrou nos cálculos, foi sinalizado ou foi descartado. Os registros **ficam
  com a base**: somem se outra base for usada e voltam quando ela for usada de novo.
- **Planilha online**, na tela Bases:
  1. no Google Planilhas, crie uma planilha com 4 abas chamadas `colaboradores`, `tipos_atividade`,
     `producao` e `ausencias`, cada uma com o cabeçalho na linha 1 e as colunas dos CSVs (dá para
     importar os CSVs de `database/dados/`: Arquivo > Importar > Inserir nova página);
  2. Compartilhar > Acesso geral: "Qualquer pessoa com o link" (Leitor) > Copiar link;
  3. na tela Bases, cole o link em "Adicionar uma base online" e clique em "Conectar e usar esta base".

  A planilha passa a ser a base em uso. Com uma tela do sistema aberta, ele confere a planilha a
  cada 30 segundos: digite uma linha nova na aba `producao` e, em até 30 segundos, a tela avisa e se
  atualiza. "Sincronizar agora" confere na hora. Com a planilha em uso, os botões "Adicionar" ficam
  desligados: os dados entram pela planilha.

Toda página, menos `/entrar` e `/saude`, exige login. A sessão expira depois de 30 minutos
sem uso, e 5 senhas erradas seguidas bloqueiam o usuário por 15 minutos.

## Organização do código

O fluxo de uma requisição atravessa as camadas sempre na mesma ordem
([ADR-0002](docs/adr/0002-monolito-em-camadas.md)):

```text
routes → controllers → services → repositories → PostgreSQL
```

| Pasta | Responsabilidade |
|---|---|
| `backend/server/` | Cria a aplicação (`create_app`), controla a sessão do banco por requisição e o controle de acesso (login, perfis, expiração) |
| `backend/config/` | Lê o `.env` e cria a conexão com o banco |
| `backend/routes/` | Liga cada URL ao controller (sem lógica) |
| `backend/controllers/` | Recebe a requisição, monta as dependências, chama o service e responde |
| `backend/services/` | Regras de negócio e etapas do ETL |
| `backend/repositories/` | Único ponto de acesso ao banco |
| `backend/models/` | Tabelas (SQLAlchemy) |
| `backend/validators/` | Validação da entrada (Pydantic) |
| `database/` | Script de criação do banco, migrations, as bases (`dados/`: a fornecida e a de teste) e os comandos de importação, de usuários e o gerador da base de teste (`seeds/`) |
| `frontend/` | Páginas (modelos Jinja em `paginas/`), estilo da tela e da impressão (`css/`), a impressão do relatório (`javascript/`) e as fontes (`fontes/`: a Poppins da tela e a DejaVu Sans do PDF, com as licenças) |
| `tests/` | Testes unitários, de integração e de rotas |
| `docs/` | ADRs, Metas e demais documentos |

## Comandos úteis

| Comando | O que faz |
|---|---|
| `alembic upgrade head` | Aplica as migrations pendentes |
| `alembic revision --autogenerate -m "descricao"` | Gera uma migration a partir dos modelos (sempre revisar) |
| `alembic current` | Mostra em qual migration o banco está |
| `python -m database.seeds.importar` | Importa a base padrão, `database/dados` (substitui a anterior) |
| `python -m database.seeds.importar --pasta database/dados/base-de-teste` | Importa a base de teste |
| `python -m database.seeds.gerar_base_de_teste` | Gera de novo a base de teste (sempre os mesmos arquivos) |
| `python -m database.seeds.criar_usuarios` | Cria os usuários do `.env` (ou redefine a senha e desbloqueia) |
| `python -m pytest` | Roda todos os testes |
| `python -m backend.server.main` | Sobe a aplicação em modo de desenvolvimento |