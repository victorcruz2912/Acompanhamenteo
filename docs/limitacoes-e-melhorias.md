# Limitações e melhorias

O que o protótipo **não faz**, o que ele faz **com uma premissa** e o que seria feito numa próxima
versão. Cada item cita a ADR onde a limitação foi decidida. Nenhum desses pontos muda as respostas
das 8 perguntas na base fornecida; eles explicam até onde as respostas valem.

As premissas de cálculo também estão em [regras-de-negocio.md](regras-de-negocio.md) (seção
"Premissas"). O relatório mostra, junto de cada número, a nota que se aplica a ele.

## 1. O que a base não informa

| Limitação | Efeito | Onde foi decidido |
|---|---|---|
| **Feriados** não estão na base | Um feriado aparece como dia útil sem registro na pergunta 7. Os alertas de fichas dizem "no próximo dia útil", sem prever a data. Um dia sem nenhum lançamento no núcleo não gera o alerta de ficha sem busca | [ADR-0015](adr/0015-definicoes-dos-indicadores.md), [ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md) (D8) |
| A **dificuldade de cada ficha** não está na base | Se as fichas mais difíceis vão sempre para a mesma pessoa, ela aparece abaixo do padrão dos colegas. Por isso o alerta de disparidade é um desvio para análise, e não um julgamento | [ADR-0016](adr/0016-regra-de-disparidade.md), [ADR-0017](adr/0017-comparar-com-os-colegas-e-separar-os-minimos.md) |
| O **tempo de coordenação** de líderes e chefe não é registrado | As horas em busca medem só quem busca. Os líderes e o chefe recebem crédito pelos registros que fazem, não pelo tempo | [ADR-0015](adr/0015-definicoes-dos-indicadores.md) |
| **Buscas sem hora** | Ficam fora das horas em busca daquele dia, que podem ficar menores do que as reais | [ADR-0015](adr/0015-definicoes-dos-indicadores.md) |
| A base não diz **em qual ficha** a pessoa estava em cada minuto | Os minutos com várias fichas abertas são divididos igualmente entre elas (premissa) | [ADR-0015](adr/0015-definicoes-dos-indicadores.md) |
| **Fim de semana** | A média do painel considera só os dias úteis. A produção num fim de semana entra no total, mas não aumenta o número de dias | [ADR-0020](adr/0020-telas-de-acompanhamento.md) |
| **Arredondamento dos grupos** | Nas equipes, as horas em busca são a soma dos valores por pessoa, já arredondados a 2 casas (diferença de alguns segundos por pessoa) | [ADR-0020](adr/0020-telas-de-acompanhamento.md) |

## 2. O que o sistema não faz

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **Distribuir fichas** | O sistema calcula a fila do próximo dia útil a partir do que foi registrado, mas não atribui fichas a ninguém. Distribuir dentro do sistema seria outro produto | [ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md) |
| **Corrigir ou excluir** um registro pela tela | Colaboradores e registros de fichas só podem ser **adicionados**. Uma correção é feita na planilha | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Comparar dois períodos quaisquer** na tela | O cálculo existe (`IndicadoresService.comparacao`). Nas telas, aparece como "Última semana × anterior" (painel) e "Evolução semana a semana" (relatório) | [ADR-0021](adr/0021-cinco-telas-e-painel-de-produtividade.md) |
| **Situação das fichas num período** | A tela Fichas mostra a situação no fim da base ou no fim de um dia escolhido (filtro Dia), e não num período qualquer | [ADR-0021](adr/0021-cinco-telas-e-painel-de-produtividade.md), [ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md) |
| **Gráficos interativos** | Os gráficos são SVG simples, sem zoom e sem dica ao passar o mouse. O valor aparece escrito ao lado de cada barra | [ADR-0019](adr/0019-interface-dos-relatorios.md) |
| **Totais por função com filtro** | Os totais por função são sempre do núcleo inteiro (com uma nota), mesmo com filtro de equipe ou pessoa | [ADR-0019](adr/0019-interface-dos-relatorios.md) |
| **Períodos longos no relatório** | A produção por dia fica larga (rolagem horizontal). Com mais de 6 semanas, as cores da evolução se repetem; o valor escrito ao lado continua distinguindo as semanas | [ADR-0019](adr/0019-interface-dos-relatorios.md) |
| **Relatório em PDF** | O PDF não é "marcado" para leitor de tela (a biblioteca fpdf2 não gera PDF acessível); a página do relatório é a versão acessível. Numa tabela muito larga, a letra do PDF pode chegar a 6 pontos, e um dado com mais de 300 caracteres é cortado com "…" (a página e o CSV o mostram inteiro). O navegador decide onde salvar o arquivo e se o abre sozinho | [ADR-0027](adr/0027-relatorio-em-pdf-e-impressao.md) |
| **Tempo médio no painel** | O tempo médio até encontrar está no relatório, a um clique. No painel, o cartão mostra as buscas até encontrar | [ADR-0022](adr/0022-sino-de-alertas-e-cartao-de-buscas.md) |

## 3. Bases e importação

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **Uma base por vez** | Trocar a base troca para todos os usuários | [ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md) |
| **Sem desfazer** | A importação não pede confirmação e não guarda no banco as bases anteriores. As bases da pasta continuam na lista, e os registros adicionados pela tela ficam guardados com a base deles | [ADR-0020](adr/0020-telas-de-acompanhamento.md), [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Base enviada pela tela** | Ela é usada, mas não entra na lista de bases (a lista mostra as pastas de `database/dados/`) | [ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md) |
| **Base de teste sintética** | Ela testa as regras, não o comportamento real de uma equipe | [ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md) |
| **Formato dos arquivos** | CSV em UTF-8, separado por ponto e vírgula, como diz o dicionário de dados. Um arquivo em outro formato é recusado com uma mensagem, e a base em uso não muda | [ADR-0025](adr/0025-execucao-pela-comissao.md) |
| **Adicionar um registro** | Trata a base inteira de novo (cerca de 1 segundo com a base fornecida) | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |

## 4. Planilha online

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **"Tempo real"** | Uma mudança na planilha aparece em até 30 segundos, com uma tela do sistema aberta. Sem nenhuma tela aberta, a planilha é lida quando alguém abre o sistema | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Link aberto** | Quem tem o link consegue ler a planilha. Por isso ela é opcional, e o padrão continua sendo a base em CSV | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Correções do Google** | O Google Planilhas transforma em data ou hora o que reconhece (ex.: `03/03/2026`). Numa planilha online, esse tipo de inconsistência pode chegar já corrigido e não aparecer na Qualidade dos dados | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Internet** | Sem internet, a base em uso continua a última lida, e a tela Bases mostra o erro | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Duas conferências ao mesmo tempo** | Podem importar a mesma versão duas vezes. Não causa erro: a segunda importação espera a primeira | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Planilha igual a uma base da lista** | Se tem exatamente o mesmo conteúdo, ela **é** aquela base (mesma impressão digital): os registros adicionados vêm juntos | [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |

## 5. Segurança e privacidade

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **Senha no `.env`** | A senha inicial fica em texto no `.env` até alguém apagá-la (o README orienta apagar depois de criar os usuários) | [ADR-0018](adr/0018-controle-de-acesso.md) |
| **Sem token CSRF** | A proteção contra formulários enviados por outro site é o cookie `SameSite=Lax`, que os navegadores atuais respeitam | [ADR-0018](adr/0018-controle-de-acesso.md), [ADR-0020](adr/0020-telas-de-acompanhamento.md) |
| **Sem registro de auditoria** | O sistema não guarda quem entrou, quem errou a senha ou quem abriu o alerta da pergunta 3. Os registros adicionados pela tela guardam quem e quando | [ADR-0018](adr/0018-controle-de-acesso.md), [ADR-0026](adr/0026-registros-pela-tela-e-planilha-online.md) |
| **Bloqueio por usuário** | Quem conhece o login do Gestor pode bloqueá-lo por 15 minutos, errando a senha 5 vezes | [ADR-0018](adr/0018-controle-de-acesso.md) |
| **Troca de senha** | É feita pelo `.env` e pelo comando, e não pela tela | [ADR-0018](adr/0018-controle-de-acesso.md) |
| **HTTPS** | O servidor de desenvolvimento do Flask não tem HTTPS. Em produção, seria preciso um servidor com HTTPS na frente (o cookie já é `Secure` com `AMBIENTE=producao`) | [ADR-0018](adr/0018-controle-de-acesso.md) |
| **Dados reais** | O protótipo usa só dados fictícios. Com dados reais de servidores, seria preciso definir com a Prefeitura a base legal, o prazo de guarda e quem pode ver o quê (LGPD) | README |

## 6. Desempenho

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **Cálculo a cada página** | Cada página do Gestor refaz a comparação entre colegas, e cada página recalcula o percurso de todas as fichas. A base é lida do banco uma vez por requisição. Com a base fornecida, isso é rápido; numa base muito maior, valeria guardar o resultado a cada importação | [ADR-0022](adr/0022-sino-de-alertas-e-cartao-de-buscas.md), [ADR-0023](adr/0023-percurso-da-ficha-fila-e-alertas.md) |

## 7. Acessibilidade e aparência

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **Leitor de tela** | A acessibilidade foi verificada pela estrutura das páginas e por testes automáticos, e não com um leitor de tela real nem com uma auditoria externa | [ADR-0019](adr/0019-interface-dos-relatorios.md) |
| **Fonte** | A fonte Poppins tem só os caracteres latinos; símbolos raros aparecem na fonte do sistema | [ADR-0021](adr/0021-cinco-telas-e-painel-de-produtividade.md) |

## 8. Execução

| Limitação | Hoje | Onde foi decidido |
|---|---|---|
| **Sem Docker** | É preciso instalar o PostgreSQL 17 antes. A instalação depende de seguir o README | [ADR-0007](adr/0007-postgresql-instalado-sem-docker.md), [ADR-0025](adr/0025-execucao-pela-comissao.md) |
| **Servidor de desenvolvimento** | `python -m backend.server.main` usa o servidor do Flask, feito para desenvolvimento e avaliação, e não para produção | [ADR-0025](adr/0025-execucao-pela-comissao.md) |

## Melhorias sugeridas

Em ordem de prioridade, considerando o uso pela chefia e o esforço:

| # | Melhoria | O que resolve | Esforço |
|---|---|---|---|
| 1 | **Cadastro de feriados** (importado com a base ou cadastrado pelo Gestor) | Pergunta 7 e alertas de fichas sem o efeito dos feriados | Baixo |
| 2 | **Planilha do Microsoft 365 da Prefeitura** (Microsoft Graph), com login e permissão | O link aberto da planilha online | Médio |
| 3 | **Corrigir e excluir** registros pela tela, com histórico de quem mudou o quê | Correções sem precisar mexer na planilha | Médio |
| 4 | **Registro de auditoria** (entradas, senhas erradas, quem viu o alerta da pergunta 3) e **token CSRF** | Rastreabilidade de acessos e proteção também em navegadores antigos | Baixo |
| 5 | **Guardar as bases anteriores** e permitir desfazer uma importação | Uma importação errada sem volta | Médio |
| 6 | **Guardar o cálculo** a cada importação, em vez de refazer a cada página | Bases muito maiores | Médio |
| 7 | **Servidor de produção com HTTPS** (ex.: waitress atrás de um proxy) e troca de senha pela tela | Uso fora da avaliação | Baixo |
| 8 | **Avaliação com leitor de tela** (NVDA) e com usuários reais da chefia | Acessibilidade comprovada na prática | Baixo |
| 9 | **Distribuição de fichas** pela tela, usando a fila que o sistema já calcula | Hoje a fila é só consultada | Alto |
| 10 | **Gráficos interativos** e comparação livre de períodos na tela | Análises além das telas atuais | Baixo |
