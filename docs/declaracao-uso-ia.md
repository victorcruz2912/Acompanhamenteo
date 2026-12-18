# Declaração de uso de inteligência artificial

- **Autor da solução:** Victor Moreira Cruz
- **Data:** 18/12/2026

Declaro que usei ferramentas de inteligência artificial (IA) no desenvolvimento deste protótipo,
como o desafio permite. Este documento informa quais ferramentas usei, para quê e como conferi o
resultado.

## Ferramentas

| Ferramenta | Quando | Etapas |
|---|---|---|
| **Claude**, assistente de IA da Anthropic, pelo site claude.ai | 07 a 14/12/2026 | Metas 01 a 04: arquitetura e tecnologias, base técnica, modelo de dados e importação, indicadores |
| **Claude Code**, ferramenta de programação da Anthropic, na extensão do VS Code | 15 a 18/12/2026 | Metas 05 a 08: alertas de disparidade, controle de acesso, telas e relatórios, registros pela tela, planilha online e entrega |

O histórico de cada etapa está em [docs/metas](metas/README.md), e cada decisão está em
[docs/adr](adr/README.md).

## Para que a IA foi usada

- **Analisar o problema:** ler o dicionário de dados e a base fornecida, apontar as
  inconsistências e levantar as perguntas que o dicionário não responde.
- **Apresentar opções:** para cada decisão, a IA apresentou as alternativas, com prós, contras e
  uma recomendação. As decisões foram minhas, principalmente as regras de negócio que o dicionário
  não define (por exemplo, o grupo de comparação do alerta de disparidade, as tentativas e o
  encerramento das fichas, os perfis de acesso e os registros pela tela). Cada decisão virou uma
  ADR, com as opções consideradas.
- **Escrever código e testes:** a IA escreveu o código e os testes seguindo a arquitetura da
  [ADR-0002](adr/0002-monolito-em-camadas.md) e as regras do projeto (por exemplo: nenhum valor da
  base no código, senhas fora do repositório, usuário do banco com o mínimo de privilégios).
- **Escrever a documentação:** a IA redigiu as ADRs, as Metas, o README e os documentos de
  regras, de tratamento dos dados e de limitações, a partir das decisões tomadas.
- **Conferir:** a IA rodou os testes, gerou capturas das telas para eu conferir e rodou o sistema
  com bases alteradas para procurar erros.

## Como conferi o resultado

- Revisei as opções e as decisões antes de cada implementação, e pedi mudanças depois de usar as
  telas (as ADRs 0021, 0022 e 0026, por exemplo, vieram dessas conferências).
- Pedi a explicação de cada arquivo e de cada cálculo, em linguagem simples, até conseguir
  explicá-los sozinho. O documento [regras-de-negocio.md](regras-de-negocio.md) liga cada regra
  ao código e ao teste que a comprova.
- Os testes automáticos rodam a cada envio ao GitHub (integração contínua), com um banco
  PostgreSQL novo. As respostas da base fornecida são conferidas por testes de integração, e a
  base de teste tem um resultado esperado calculado sem o sistema
  ([ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md)).
- Nenhum commit ou envio ao GitHub foi feito sem o meu pedido.

## Dados usados com a IA

Só os dados do desafio, que são fictícios, e o código do projeto. Nenhum dado pessoal real foi
usado.

## Responsabilidade

Assumo a autoria e a responsabilidade por todo o conteúdo entregue. Revisei o código, as regras e
a documentação e sei explicar cada cálculo e cada arquivo.
