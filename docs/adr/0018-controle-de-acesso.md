# ADR-0018: Controlar o acesso com dois perfis, senhas com hash, bloqueio por tentativas e sessão que expira

- **Status:** aceita. Substitui em parte a [ADR-0002](0002-monolito-em-camadas.md): o item 6 de
  "Como cumprir", que deixava a autenticação fora do escopo. A atualização em tempo real continua
  fora do escopo.
- **Data:** 2026-12-16
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

Até a Meta 05, qualquer pessoa que abrisse o endereço da aplicação veria tudo. Os relatórios
falam de **pessoas identificadas**: quanto cada uma produziu, em que dias faltou e por quê (folga ou
férias), e, na pergunta 3, quem está fora do padrão do grupo. Mesmo com dados fictícios, a solução
deve se comportar como se os dados fossem reais, e o desafio avalia segurança e privacidade.

A ADR-0002 (item 6) deixou a autenticação fora do escopo do protótipo. Esta ADR a traz para dentro.

**Quem pode entrar, o que cada um pode ver, e como proteger as senhas e as sessões?**

## Fatores de decisão

- **Privacidade por minimização:** cada pessoa vê só o que precisa para o seu trabalho.
- **Nenhuma senha no código** nem no repositório (regra do projeto desde a ADR-0004).
- **A comissão precisa conseguir rodar** seguindo só o README, sem passos manuais difíceis.
- **Independente da base:** a base de verificação pode ter outras equipes e outras pessoas.
- **Prazo:** 2 dias até a entrega; pouco código novo, nenhuma dependência nova se possível.
- **Explicável na apresentação:** cada proteção responde a um risco que dá para descrever em uma frase.

## Decisões

### D1. Dois perfis: Gestor e Consulta

| Perfil | Pode ver |
|---|---|
| **Gestor** | Tudo: perguntas 1 a 8, inclusive o alerta da pergunta 3, o tipo das ausências (folga ou férias) e a exportação em CSV |
| **Consulta** | Os indicadores operacionais (perguntas 1, 2 e 4 a 8). **Não** vê o alerta individual da pergunta 3, o tipo das ausências nem a exportação |

O alerta da pergunta 3 é o dado mais sensível: aponta uma pessoa. O tipo da ausência é vida
pessoal. A exportação tira os dados do sistema, onde o controle de acesso não alcança mais.

Opções consideradas:

1. **Gestor + Consulta** (escolhida). Simples, não depende de nenhum valor da base e mostra a
   minimização de dados.
2. **Chefe + Líder por equipe** (o líder só vê a própria equipe). Mais realista, mas exige ligar
   cada usuário a uma equipe do cadastro, que pode ser diferente na base de verificação. Mais código
   e mais testes, com pouco prazo.
3. **Administrador + Gestor** (o administrador cria usuários e importa a base). Separa as funções,
   mas o administrador quase não tem tela, e a pergunta 3 ficaria visível para todos que veem
   relatórios.

As permissões ficam em `backend/services/acesso.py` (`PERMISSOES`), separadas dos perfis: uma
rota pede uma **permissão** (`ver_disparidade`), não um perfil. Um perfil novo é uma linha nova.

### D2. Os usuários são criados por um comando que lê o `.env`

O `.env` traz o login e a senha de cada perfil (`GESTOR_LOGIN` e `GESTOR_SENHA`; `CONSULTA_LOGIN` e
`CONSULTA_SENHA`). O comando `python -m database.seeds.criar_usuarios` cria os usuários e grava no
banco **só o hash** da senha. Rodá-lo de novo redefine a senha e desfaz um bloqueio: é assim que se
recupera uma senha esquecida.

Opções consideradas:

1. **Comando no terminal que pede a senha sem mostrá-la** (`getpass`). A senha nunca fica num
   arquivo. Era a recomendação técnica.
2. **Senha inicial no `.env`** (escolhida). A comissão já preenche o `.env` com as senhas do banco;
   é um passo a mais no mesmo lugar, que funciona do mesmo jeito em qualquer terminal.
3. **Tela de cadastro para o gestor.** Mais completa, mas ainda precisaria do primeiro usuário por
   outro meio, e acrescentaria telas e testes.

Para reduzir o risco da senha em texto no `.env`:
- o `.env` nunca vai para o repositório (`.gitignore`), e o `.env.example` traz as senhas **vazias**;
- não existe usuário nem senha padrão: sem as variáveis, nada é criado;
- a aplicação **não lê** essas senhas; só o comando lê, e ele avisa que elas podem ser apagadas do
  `.env` depois de usadas;
- a senha não aparece em mensagens nem em logs (`repr=False` no `UsuarioInicial`).

Os usuários **não** são criados ao abrir a aplicação: a aplicação não grava no banco ao subir
(nem nos testes), e o comando segue o mesmo padrão do `importar`.

### D3. Bloqueio depois de 5 senhas erradas e sessão que expira em 30 minutos

- **Bloqueio:** depois de 5 senhas erradas **seguidas**, o usuário fica bloqueado por 15 minutos.
  Durante o bloqueio, nem a senha certa entra, e as tentativas não contam (o bloqueio não é
  estendido). Ao bloquear, o contador volta a zero: no fim do bloqueio há 5 tentativas de novo.
  Acertar a senha também zera o contador.
- **Expiração:** depois de 30 minutos sem nenhum acesso, a sessão é encerrada e a pessoa precisa
  entrar de novo. Cada acesso renova o prazo.
- **Cookie de sessão:** `HttpOnly` (um script da página não lê o cookie), `SameSite=Lax` (o
  navegador não envia o cookie quando outro site manda um formulário para cá) e `Secure` em
  produção (só por HTTPS).

Os valores (5, 15 e 30) ficam em `backend/config/parametros.py`.

Proteções consideradas e **não** adotadas agora (registradas como limitação):
- **Token CSRF nos formulários.** O `SameSite=Lax` já impede que outro site envie um formulário
  usando a sessão de quem está logado, nos navegadores atuais. O token cobriria navegadores antigos.
- **Registro de auditoria** (quem entrou, quem errou a senha, quem abriu a pergunta 3). Exigiria
  outra tabela, outra migration e mais testes.

### D4. Regra de senha: pelo menos 8 caracteres, com pelo menos uma letra e um número

Também há um máximo de 128 caracteres: uma senha gigante deixaria o cálculo do hash lento de
propósito. Espaços e acentos são aceitos, e a senha diferencia maiúsculas de minúsculas.

Opções consideradas:

1. **Mínimo de 12 caracteres, sem exigir composição** (recomendação atual do NIST SP 800-63B).
2. **8 caracteres, com letra e número** (escolhida). É a regra mais familiar para quem vai usar.
3. **Sem regra.** Simples, mas fraca.

### D5. Hash da senha: scrypt com sal, pelo `werkzeug.security`

A senha nunca é guardada: só o hash, que não pode ser desfeito. O **sal** (um valor aleatório
misturado à senha) faz duas senhas iguais terem hashes diferentes. O **scrypt** é feito para ser
lento e caro em memória, o que dificulta tentar milhões de senhas.

Opções consideradas: `werkzeug.security` com scrypt (escolhida: já vem com o Flask, nenhuma
dependência nova); `argon2-cffi` (o mais recomendado hoje, mas é uma dependência nova); `bcrypt`
(dependência nova, limite de 72 bytes); SHA-256 sem sal (rejeitada: rápido demais e sem sal).

### D6. Sessão do próprio Flask e "negar é o padrão"

A sessão do Flask é um cookie **assinado** com a `SECRET_KEY`: o navegador lê, mas não consegue
alterar. Ela guarda só o id do usuário e a hora do último acesso. O usuário é carregado do banco a
cada requisição, então um usuário apagado perde o acesso na hora.

**Toda rota exige login**, menos `/entrar`, `/saude` e os arquivos estáticos. Uma rota nova já
nasce protegida, mesmo que alguém esqueça de protegê-la. As rotas restritas a um perfil usam
`@exige_permissao(...)`, que responde 403 para os outros.

Opções consideradas: sessão do Flask com um decorador próprio (escolhida: pouco código, fácil de
explicar); `Flask-Login` (dependência nova para o que são poucas linhas aqui); sessão guardada no
servidor (exigiria outra tabela, sem ganho para um protótipo).

### Medidas complementares (sem alternativas relevantes)

- **Mensagem única:** login inexistente, senha errada e usuário bloqueado recebem a mesma mensagem,
  "Usuário ou senha inválidos.". A página avisa a regra do bloqueio para todos.
- **Mesmo tempo de resposta:** com um login inexistente, o sistema confere a senha contra um hash
  qualquer, para que a demora não revele quais logins existem.
- **Volta segura depois do login:** o endereço de volta (`proxima`) só é aceito se for uma página
  deste sistema; um link para outro site é ignorado.
- **Sair só por POST** (um botão): um link ou uma imagem de outro site não encerra a sessão de ninguém.
- **Cabeçalhos de segurança:** `Content-Security-Policy` (só scripts e estilos do próprio
  sistema; a página não abre dentro de outro site), `X-Content-Type-Options`, `X-Frame-Options`,
  `Referrer-Policy` e `Cache-Control: no-store` (depois de sair, o botão "voltar" não mostra os
  relatórios).
- **A `SECRET_KEY` de exemplo é recusada:** com a chave do `.env.example`, que é pública, qualquer
  um poderia forjar uma sessão. A aplicação não sobe e explica como gerar uma chave.
- **Banco como última linha de defesa:** login único e perfil restrito à lista de
  `parametros.PERFIS` (restrições `uq_usuario_login` e `ck_usuario_perfil_valido`).

## Consequências

- **Positivas:** os dados pessoais ficam atrás de login; o alerta individual e as ausências só
  aparecem para o gestor; nenhuma senha no código ou no repositório; nenhuma dependência nova;
  tudo testado, inclusive o tempo (bloqueio e expiração) sem esperar de verdade.
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - a senha fica em texto no `.env` até alguém apagá-la;
  - sem token CSRF: a proteção depende do `SameSite=Lax` do navegador;
  - sem registro de auditoria de acessos;
  - o bloqueio é por usuário: alguém que conheça o login do gestor pode bloqueá-lo de propósito
    por 15 minutos, errando a senha 5 vezes;
  - sem troca de senha pela tela (é pelo `.env` e pelo comando);
  - o servidor de desenvolvimento do Flask não tem HTTPS; em produção seria preciso um servidor
    com HTTPS na frente (o cookie já é `Secure` com `AMBIENTE=producao`).
- **Como cumprir (para a Meta 07):**
  1. Uma rota nova já exige login. As que mostram a pergunta 3, o tipo das ausências ou a
     exportação usam `@exige_permissao(VER_DISPARIDADE | VER_AUSENCIAS | EXPORTAR)`.
  2. Nas páginas, `pode('...')` decide o que aparece no menu. Esconder um link **não** protege:
     a rota precisa do decorador.
  3. Sem `<script>` nem `style="..."` dentro do HTML: a política de conteúdo os bloqueia. Use
     arquivos em `frontend/css` e `frontend/javascript`.

## Referências

- `backend/services/acesso.py`, `backend/server/acesso.py`, `database/seeds/criar_usuarios.py`.
- Testes: `tests/unitarios/test_acesso.py`, `tests/rotas/test_acesso_rotas.py`,
  `tests/integracao/test_usuarios_banco.py`.
- OWASP Cheat Sheets: Authentication, Password Storage e Session Management.
- NIST SP 800-63B (regras de senha).
