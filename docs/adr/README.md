# Registro de Decisões de Arquitetura (ADRs)

Cada arquivo desta pasta registra **uma** decisão importante do projeto: o
contexto, as alternativas avaliadas, a escolha feita e suas consequências.
O porquê do formato está na [ADR-0001](0001-registrar-decisoes-com-adr.md).

As ADRs 0001 a 0008 foram decididas entre 07 e 09/12/2026, em um repositório anterior,
e tiveram a data atualizada para 10/12/2026 a pedido da comissão. A data original de
cada uma está registrada no próprio arquivo, no campo "Decisão original".

Para criar uma nova ADR, copie o [modelo](0000-modelo.md) com o próximo número livre.

| Nº | Decisão | Status | Data |
|---|---|---|---|
| [0001](0001-registrar-decisoes-com-adr.md) | Registrar decisões com ADRs no formato MADR | aceita | 2026-12-10 |
| [0002](0002-monolito-em-camadas.md) | Adotar monólito em camadas organizado por tipo técnico | aceita (item 6, autenticação fora do escopo, substituído pela 0018) | 2026-12-10 |
| [0003](0003-framework-web-flask.md) | Usar Flask como framework web | aceita | 2026-12-10 |
| [0004](0004-banco-de-dados-postgresql.md) | Usar PostgreSQL como banco de dados | aceita (execução com Docker substituída pela 0007) | 2026-12-10 |
| [0005](0005-acesso-a-dados-sqlalchemy-alembic.md) | Usar SQLAlchemy para acesso a dados e Alembic para migrations | aceita | 2026-12-10 |
| [0006](0006-validacao-de-entrada-pydantic.md) | Usar Pydantic para validar e normalizar os dados de entrada | aceita | 2026-12-10 |
| [0007](0007-postgresql-instalado-sem-docker.md) | Executar o PostgreSQL 17 instalado diretamente, sem Docker | aceita | 2026-12-10 |
| [0008](0008-testes-com-pytest.md) | Usar pytest para os testes automatizados | aceita | 2026-12-10 |
| [0009](0009-politica-de-tratamento-dos-dados.md) | Tratar os problemas da base sem apagar registros, com status e motivo | substituída pela 0011 | 2026-12-10 |
| [0010](0010-fichas-em-aberto-no-tempo-de-busca.md) | Contar as fichas em aberto até o fim do período, separadas das encontradas | aceita | 2026-12-10 |
| [0011](0011-tratamento-no-nivel-do-campo.md) | Tratar os problemas no nível do campo, usando o fluxo da ficha como evidência | aceita (RN-021 alterada pela 0012; RN-018 refinada pela 0014) | 2026-12-11 |
| [0012](0012-inserir-red-ausente.md) | Inserir a RED ausente como registro gerado pelo tratamento | aceita | 2026-12-11 |
| [0013](0013-estrategia-de-branches.md) | Usar GitHub Flow, com uma branch por Meta de desenvolvimento | aceita | 2026-12-11 |
| [0014](0014-representante-etapas-unicas-e-cadastro-por-campo.md) | Refinar o representante, tratar etapas únicas da ficha e aplicar o tratamento por campo ao cadastro | aceita | 2026-12-11 |
| [0015](0015-definicoes-dos-indicadores.md) | Definir como cada indicador é calculado | aceita | 2026-12-14 |
| [0016](0016-regra-de-disparidade.md) | Sinalizar quem está fora do padrão comparando as encontradas com as esperadas pela área | aceita (taxa da área e mínimos substituídos pela 0017) | 2026-12-15 |
| [0017](0017-comparar-com-os-colegas-e-separar-os-minimos.md) | Comparar cada pessoa só com os colegas e separar os mínimos da pessoa e da área | aceita | 2026-12-16 |
| [0018](0018-controle-de-acesso.md) | Controlar o acesso com dois perfis, senhas com hash, bloqueio por tentativas e sessão que expira | aceita | 2026-12-16 |
| [0019](0019-interface-dos-relatorios.md) | Gerador de relatório: filtros e assuntos escolhidos pela pessoa, com gráficos em SVG, CSV e impressão | aceita (página inicial substituída pela 0021; relatório embaixo do formulário e impressão, pela 0027) | 2026-12-16 |
| [0020](0020-telas-de-acompanhamento.md) | Telas de acompanhamento: painel do dia, operadores, comparação e importação pela tela | aceita (telas D1 a D4 substituídas pela 0021; a importação continua, na tela Bases da 0024) | 2026-12-16 |
| [0021](0021-cinco-telas-e-painel-de-produtividade.md) | Reorganizar a interface em cinco telas, com o painel de produtividade como página inicial | aceita (cartão "Tempo até encontrar" substituído pela 0022; a lista de telas, pela 0024) | 2026-12-16 |
| [0022](0022-sino-de-alertas-e-cartao-de-buscas.md) | Sino de alertas no topo e cartão de buscas no lugar do tempo médio | aceita (quem vê o sino substituído em parte pela 0023) | 2026-12-17 |
| [0023](0023-percurso-da-ficha-fila-e-alertas.md) | Calcular o percurso de cada ficha num só lugar, com a fila do próximo dia útil e os alertas de fichas | aceita | 2026-12-17 |
| [0024](0024-bases-e-qualidade-dos-dados-na-tela.md) | Mostrar as bases e a qualidade dos dados na tela, com uma base de teste gerada por simulação | aceita | 2026-12-17 |
| [0025](0025-execucao-pela-comissao.md) | Garantir que a comissão rode o projeto seguindo só o README, com qualquer base de mesma estrutura | aceita | 2026-12-18 |
| [0026](0026-registros-pela-tela-e-planilha-online.md) | Adicionar colaboradores e registros de fichas pela tela e acompanhar uma planilha online (Google Planilhas) | aceita | 2026-12-18 |
| [0027](0027-relatorio-em-pdf-e-impressao.md) | Relatório baixado em PDF e impresso numa nova aba; a tela Relatório só monta o pedido | aceita | 2026-12-18 |

## Como a numeração chegou até aqui

As definições dos indicadores, que não estavam previstas na lista de próximas decisões, viraram a ADR-0015;
por isso as decisões seguintes foram renumeradas (nenhuma delas tinha sido registrada).

A ADR-0017, que ajustou a regra de disparidade, também não estava prevista; as decisões
seguintes foram renumeradas outra vez (nenhuma delas tinha sido registrada).

A interface dos relatórios (Meta 07) também não tinha uma ADR prevista e virou a 0019; as
telas de acompanhamento, na mesma Meta, viraram a 0020, e a reorganização em cinco telas, a
0021. Os ajustes pedidos na conferência dessas telas (o sino de alertas e o cartão de buscas)
viraram a 0022, e o percurso das fichas com os alertas de fichas, pedido em seguida, a 0023. As
telas Bases e Qualidade dos dados, com a base de teste, viraram a 0024, e a execução pela comissão
passou a ser a 0025.

Os registros adicionados pela tela e a planilha online, pedidos em 17/12, viraram a 0026. A 0025,
reservada para a execução pela comissão, foi escrita na entrega (Meta 08), depois da 0026; por isso
as duas têm a mesma data. O relatório em PDF e a impressão numa nova aba, pedidos na manhã de 18/12
(Meta 09), viraram a 0027.
