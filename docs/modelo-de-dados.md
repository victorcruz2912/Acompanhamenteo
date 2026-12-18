# Modelo de dados

Este documento descreve como os dados foram organizados e relacionados no banco
(PostgreSQL, [ADR-0004](adr/0004-banco-de-dados-postgresql.md)). As tabelas são
criadas pelas migrations em `database/migrations/versions/` (0001: as tabelas da base;
0002: a tabela de usuários, [ADR-0018](adr/0018-controle-de-acesso.md)) e descritas em código
em `backend/models/`.

## Diagrama

erDiagram
    COLABORADOR ||--o{ AUSENCIA : "tem"
    COLABORADOR |o--o{ LANCAMENTO : "creditado como buscador"
    COLABORADOR |o--o{ LANCAMENTO : "creditado como responsável"
    TIPO_ATIVIDADE |o--o{ LANCAMENTO : "classifica"
    FICHA |o--o{ LANCAMENTO : "tem etapas"
    IMPORTACAO ||--o{ LANCAMENTO : "carregou"
    LANCAMENTO ||--o{ OCORRENCIA : "tem motivos"

    COLABORADOR {
        string id_colaborador PK
        string nome
        string funcao
        string equipe
        time horario_inicio
        time horario_fim
        time inicio_almoco
        int jornada_diaria_h
        string folga_semanal
        date data_inicio
    }
    TIPO_ATIVIDADE {
        string codigo PK
        string descricao
        string responsavel
        string momento_do_registro
        int ordem_etapa
    }
    AUSENCIA {
        int id PK
        string id_colaborador FK
        date data
        string tipo
    }
    FICHA {
        string id_ficha PK
        string prioridade
    }
    IMPORTACAO {
        int id PK
        timestamptz realizada_em
        string origem
        json arquivos
        date periodo_inicio
        date periodo_fim
        bool periodo_informado
        json avisos
    }
    LANCAMENTO {
        int id PK
        int id_importacao FK
        int linha_arquivo
        json valores_originais
        bool gerado_pelo_tratamento
        bigint id_lancamento_origem
        date data
        time hora
        bool hora_imputada
        string id_ficha FK
        string codigo_atividade FK
        string id_responsavel_creditado FK
        string id_buscador_creditado FK
        string area
        string resultado_conferencia
        string observacao
        bool descartado
        bool sinalizado
    }
    OCORRENCIA {
        int id PK
        int id_lancamento FK
        string regra
        string acao
        string campo
        string valor_original
        string valor_usado
        string descricao
    }
    USUARIO {
        int id PK
        string login UK
        string perfil
        string senha_hash
        int falhas_seguidas
        timestamptz bloqueado_ate
    }

## Tabelas

| Tabela | Origem | O que guarda |
|---|---|---|
| `colaborador` | colaboradores.csv | Cadastro da equipe: função, equipe, horários e data de início (só o id é obrigatório) |
| `tipo_atividade` | tipos_atividade.csv | As etapas do fluxo e a função que registra cada uma |
| `ausencia` | ausencias.csv | Folgas e férias; no máximo uma por pessoa por dia |
| `importacao` | gerada | A carga atual: origem, data, impressão digital dos arquivos, período, avisos e o texto dos 4 arquivos (`conteudo`, [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md)) |
| `ficha` | producao.csv | Cada ficha de busca, com a prioridade consolidada |
| `lancamento` | producao.csv | Cada linha do arquivo, com os valores usados e as decisões do tratamento |
| `ocorrencia` | gerada | Os motivos de cada tratamento, uma linha por regra aplicada |
| `usuario` | `.env`, pelo comando `criar_usuarios` | Quem pode entrar no sistema: login, perfil, hash da senha e o estado do bloqueio por tentativas ([ADR-0018](adr/0018-controle-de-acesso.md)). Não se liga às outras tabelas e não é apagada por uma nova importação |
| `registro_manual` | tela (Adicionar ficha e Adicionar colaborador) | Cada linha adicionada pela tela, como texto com as colunas do dicionário, com a impressão digital da base em que foi adicionada, quem e quando ([ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md)). **Não é apagada** na troca de base: volta quando a base é usada de novo |
| `planilha_online` | tela Bases | A planilha do Google Planilhas conectada (no máximo uma): o identificador, quem conectou, a última conferência, a última mudança lida, a impressão digital da versão importada e o último erro ([ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md)). Não é apagada por uma nova importação |

## Decisões de modelagem

**1. Duas camadas no lançamento.** `valores_originais` guarda a linha **exatamente** como veio
no arquivo. As demais colunas guardam os valores **usados** nos cálculos, já tratados. O que
mudou de uma camada para a outra, e por quê, fica na tabela `ocorrencia`.

**2. O lançamento tem chave própria.** O `id_lancamento` do arquivo se repete em registros
diferentes (RN-010). Usá-lo como chave faria o banco recusar um registro real. Ele fica
guardado em `id_lancamento_origem` (inteiro de 64 bits), como informação.

**3. Pessoas: só o crédito vira coluna.** O arquivo pode trazer um buscador que não existe
ou que estava de folga. A coluna guarda **quem recebeu o crédito** (`id_buscador_creditado`,
`id_responsavel_creditado`), com chave estrangeira para o cadastro: o banco garante que todo
crédito aponta para alguém que existe. O valor informado fica em `valores_originais`, e a
troca fica registrada na ocorrência da RN-019 (valor original → valor usado).

**4. Cada dado mora num lugar só.** A prioridade é da **ficha** e fica só na tabela `ficha`
(RN-014). A área é do **dia de busca**, e não da ficha, por isso fica no lançamento (a RN-022
garante que os lançamentos do mesmo dia concordem).

**5. A situação da ficha é calculada, e não guardada.** Situação (encontrada, não localizada,
em aberto), tempo de busca e tentativas dependem da **data de referência da consulta**: uma
ficha encontrada na semana 2 estava "em aberto" no fim da semana 1. Por isso são calculadas
a cada consulta (`backend/services/fichas.py`), a partir dos lançamentos válidos.

**6. Já `descartado` e `sinalizado` são guardados.** São decisões do tratamento sobre o
**próprio registro**, não dependem da data da consulta, e só a importação escreve nesta tabela.
Um teste confere, após cada importação, que elas coincidem com as ocorrências registradas.

**7. Registros gerados são identificáveis.** A RED ausente inserida pelo tratamento
([ADR-0012](adr/0012-inserir-red-ausente.md)) tem `gerado_pelo_tratamento = verdadeiro`,
sem linha do arquivo e sem valores originais (o `NULL` do banco).

**8. Textos sem limite de tamanho.** Colunas que recebem valores do arquivo não têm limite de
tamanho. Um limite faria um único valor estranho na base derrubar a importação inteira, o que
foi testado e confirmado. O formato é validado na **entrada** (`csv_schemas.py`), onde um valor
inválido vira aviso.

**9. No cadastro, só o identificador é obrigatório.** Um campo inválido do arquivo fica vazio,
com aviso, e a pessoa ou o tipo de atividade continua existindo
([ADR-0014](adr/0014-representante-etapas-unicas-e-cadastro-por-campo.md)). Sem isso, um único
horário errado apagaria uma pessoa, e toda a produção dela sumiria dos indicadores.

**10. Nada é apagado.** Registros descartados continuam na tabela, com `descartado = verdadeiro`
e o motivo em `ocorrencia`.

## Restrições de integridade

O banco recusa dados incoerentes, mesmo que o código erre. Cada restrição tem um teste em
`tests/integracao/test_restricoes_do_banco.py`.

| Tabela | Restrição | Garante que |
|---|---|---|
| `colaborador` | `ck_colaborador_expediente_coerente` | O expediente está vazio (os três horários), ou começa antes de terminar com o almoço dentro dele |
| `colaborador` | `ck_colaborador_jornada_valida` | A jornada diária está vazia ou fica entre 1 e 24 horas |
| `ausencia` | `uq_ausencia_id_colaborador_data` | Uma pessoa tem no máximo uma ausência por dia |
| `lancamento` | `uq_lancamento_id_importacao_linha_arquivo` | Cada linha do arquivo aparece uma vez por importação |
| `lancamento` | `ck_lancamento_origem_coerente` | Gerado pelo tratamento ⇔ sem linha do arquivo e sem valores originais |
| `lancamento` | `ck_lancamento_valido_tem_campos_essenciais` | Registro que entra nos cálculos tem data, ficha e etapa |
| `lancamento` | `ck_lancamento_hora_imputada_tem_hora` | Uma hora completada não está vazia |
| `lancamento` | `ck_lancamento_descartado_nao_sinalizado` | O que não entra nos cálculos não é marcado para análise |
| `ocorrencia` | `uq_ocorrencia_id_lancamento_regra` | Uma regra é aplicada no máximo uma vez a cada lançamento |
| `ocorrencia` | `ck_ocorrencia_acao_valida` | A ação é uma das previstas em `parametros.ACOES_DE_OCORRENCIA` |
| `ocorrencia` | `ck_ocorrencia_regra_no_formato` | A regra começa com "RN-" seguido de 3 caracteres |
| `usuario` | `uq_usuario_login` | Cada login existe uma vez |
| `usuario` | `ck_usuario_perfil_valido` | O perfil é um dos previstos em `parametros.PERFIS` |
| `usuario` | `ck_usuario_falhas_nao_negativas` | O contador de senhas erradas nunca fica abaixo de zero |
| `registro_manual` | `ck_registro_manual_arquivo_valido` | Só `colaboradores.csv` e `producao.csv` recebem linhas pela tela |
| `planilha_online` | `ck_planilha_online_uma_so` | O sistema tem no máximo uma planilha online (id = 1) |

As restrições de `colaborador` repetem as validações de entrada: uma linha inválida vira aviso
antes de chegar ao banco, e o banco é a última linha de defesa.

**Atenção ao escrever um CHECK:** o banco só recusa um resultado **falso**. Uma comparação com
um valor vazio (NULL) dá resultado **desconhecido**, que é aceito. Por isso a regra do expediente
exige explicitamente `IS NOT NULL` nos três horários; sem isso, um expediente pela metade passaria.
Um teste comprova esse caso.

**Atenção na manutenção:** o `alembic revision --autogenerate` **não** detecta mudanças em
restrições CHECK. Se uma delas mudar nos modelos, a migration precisa ser escrita à mão.
Os testes das ações e dos perfis apontam a divergência.

## Índices

O PostgreSQL não cria índices para chaves estrangeiras automaticamente; os índices abaixo
foram escolhidos pelas consultas que a solução faz.

| Índice | Para quê |
|---|---|
| `ix_lancamento_data_codigo` (data, codigo_atividade) | Filtros por período e por tipo de atividade ([ADR-0004](adr/0004-banco-de-dados-postgresql.md)) |
| `ix_lancamento_id_ficha` | Reconstruir o histórico de cada ficha |
| `ix_lancamento_buscador_data` | Produção de cada buscador por dia (pergunta 1) |
| `ix_lancamento_responsavel_data` | Produção de líderes e chefe por dia (pergunta 1) |
| `uq_ocorrencia_id_lancamento_regra` | Também serve de índice para juntar cada motivo ao seu lançamento |
| `ix_ocorrencia_regra` | Contagens por regra no relatório de qualidade |
| `ix_registro_manual_base` | Achar as linhas da tela de uma base, a cada importação |

## Carga

`python -m database.seeds.importar` lê os 4 CSVs, aplica o tratamento e grava tudo numa
única transação: ou a base nova entra inteira, ou nada muda. Uma importação substitui a
anterior. A importação começa travando a tabela `importacao`, para que duas importações ao
mesmo tempo sejam feitas uma depois da outra, e não se atrapalhem.

A tabela `importacao` guarda a impressão digital (SHA-256) de cada arquivo lido: é possível
provar exatamente qual base gerou os números apresentados.

Registros adicionados pela tela ([ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md)): na
importação, as linhas de `registro_manual` com a impressão digital da base entram no fim do arquivo
e passam pelo mesmo tratamento. A impressão digital gravada continua sendo a dos arquivos originais.
A planilha online usa a mesma importação: cada aba vira o texto de um CSV.
