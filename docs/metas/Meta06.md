# Meta 06: controle de acesso e privacidade

- **Período:** 16/12/2026
- **Branch:** `meta/06-acesso`
- **Status:** concluída

## Objetivo

Proteger os relatórios, que falam de pessoas identificadas: só entra quem tem usuário, e cada
perfil vê só o que precisa. As senhas não podem aparecer no código nem no repositório.

## O que foi feito

- **Decisões** (todas tomadas pelo Victor, com as alternativas, os prós e os contras):
  [ADR-0018](../adr/0018-controle-de-acesso.md), que substitui em parte a ADR-0002 (item 6):
  - perfis: **Gestor** (vê tudo) e **Consulta** (perguntas 1, 2 e 4 a 8, sem o alerta da pergunta
    3, sem o tipo das ausências e sem a exportação);
  - usuários criados por um comando que lê o login e a senha do `.env`; no banco, só o hash;
  - bloqueio depois de 5 senhas erradas seguidas, por 15 minutos;
  - sessão que expira depois de 30 minutos sem uso; cookie `HttpOnly` e `SameSite=Lax`;
  - senha com pelo menos 8 caracteres, uma letra e um número.
- **Tabela `usuario`**: `backend/models/usuario.py` e a migration
  `0002_tabela_de_usuarios.py`, escrita à mão e conferida com `alembic check`.
- **Regras** em `backend/services/acesso.py`, sem Flask e sem banco: permissões, regra de
  senha, hash (scrypt com sal, pelo `werkzeug.security`), bloqueio e expiração.
- **Ligação com o Flask** em `backend/server/acesso.py`:
  - toda rota exige login, menos `/entrar` e `/saude` (negar é o padrão);
  - `@exige_permissao(...)` para as rotas de um perfil só;
  - cabeçalhos de segurança e a função `pode(...)` para as páginas.
- **Rotas e páginas:** `/entrar`, `/sair` (só POST) e `/` (início), com páginas simples e acessíveis
  (rótulos nos campos, erro anunciado ao leitor de tela). O visual fica para a Meta 07.
- **Comando** `python -m database.seeds.criar_usuarios` e as variáveis novas no `.env.example`.
- **Configuração:** a `SECRET_KEY` de exemplo passou a ser recusada.
- **Parâmetros novos** em `parametros.py`: perfis, tamanhos da senha, tentativas, minutos de
  bloqueio e de inatividade.
- **Documentação:** README (passos 4, 7 e 9), modelo de dados, seção 6 de regras de negócio e
  índice das ADRs.
- **Testes:** 90 novos, 268 no total. Cobertura de 100% em todos os arquivos novos. Os testes
  cobrem:
  - a regra de senha, o hash e as permissões de cada perfil;
  - o bloqueio e a expiração, com o tempo simulado (sem esperar de verdade), incluindo os limites
    exatos (15 minutos e 30 minutos);
  - as rotas: sem login, login aceito e recusado (sempre a mesma mensagem), 403 para o perfil
    Consulta, sair, sessão expirada e renovada, usuário apagado;
  - a volta segura depois do login (endereços de outros sites são ignorados);
  - o cookie, os cabeçalhos, a acessibilidade do formulário e o escape do que foi digitado;
  - o comando de criar usuários e as restrições do banco.

## Problemas encontrados e soluções

- **A documentação se contradizia sobre o escopo.** A ADR-0002 dizia que a autenticação estava fora
  do escopo; o planejamento previa o controle de acesso. Solução: a ADR-0018 substitui em parte a
  ADR-0002, que não foi editada (regra das ADRs).
- **As rotas dos relatórios ainda não existem** (são da Meta 07). Para testar o 403, os testes
  registram uma rota que só o gestor pode abrir. E, como toda rota exige login por padrão, as rotas
  da Meta 07 já nascem protegidas.
- **Senha no `.env`.** Era a opção mais simples para a comissão, com o risco da senha em texto no
  disco. Solução: as senhas do `.env.example` vêm vazias; não há usuário padrão; a aplicação não
  lê essas senhas (só o comando lê) e o comando avisa que elas podem ser apagadas.
- **Um teste de mutação sobreviveu.** Tirar a checagem `startswith("//")` da volta segura não
  derrubou nenhum teste. Motivo: a linha era redundante, porque o `urlsplit` já reconhece
  `//site-falso.com` como outro servidor. A linha foi retirada, com o motivo comentado. As outras
  três mutações foram pegas:
  - bloquear na 6ª senha errada: 6 testes falharam;
  - liberar as rotas sem login: 25 testes falharam;
  - dar a pergunta 3 ao perfil Consulta: 3 testes falharam.
- **A mensagem de senha fraca juntava os motivos com vírgula** ("8 caracteres, ter pelo menos um
  número"). Passou a usar "e" antes do último.
- **Testes de rota gravam de verdade no banco de teste** (as requisições confirmam a transação).
  Solução: a fixture apaga a tabela de usuários no começo e no fim de cada teste.

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `python -m pytest` | 268 testes aprovados |
| `python -m database.seeds.criar_usuarios` com uma senha sem número | "ERRO: A senha de '...' precisa ter pelo menos um número." e nada gravado |
| `python -m database.seeds.criar_usuarios` com o `.env` preenchido | Os dois usuários criados; rodando de novo, "atualizado" |
| Abrir <http://127.0.0.1:5000/> sem login | Vai para a página de entrada |
| Entrar com o usuário Consulta | O início não mostra a pergunta 3, as ausências nem o CSV |
| Errar a senha 5 vezes | Nem a senha certa entra por 15 minutos |

O fluxo completo também foi conferido com o servidor de verdade (não só com o cliente de testes),
apontando para o banco de teste: redirecionamento sem login, mensagem de recusa, login, página do
perfil Consulta, cookie `HttpOnly` e `SameSite=Lax`, cabeçalhos e saída.

## Próximos passos

- **Meta 07:** as telas dos relatórios. Usar `@exige_permissao` na pergunta 3, nas ausências e na
  exportação, e não usar script nem estilo dentro do HTML (a política de conteúdo os bloqueia).
- **Meta 08:** levar as limitações da ADR-0018 para `docs/limitacoes-e-melhorias.md`:
  - a senha no `.env` até ser apagada;
  - sem token CSRF e sem auditoria;
  - o bloqueio pode ser provocado de propósito;
  - sem HTTPS no servidor de desenvolvimento.
