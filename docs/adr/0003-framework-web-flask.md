# ADR-0003: Usar Flask como framework web

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-07, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A [ADR-0002](0002-monolito-em-camadas.md) definiu um monólito em camadas
(`routes → controllers → services → repositories`), com as camadas organizadas
pela própria equipe.

O protótipo precisa mostrar **páginas HTML** com filtros, comparações, alertas e um
relatório de rotina, e deve ser escrito em Python. **Qual framework web usar para
receber as requisições e devolver as páginas, respeitando a arquitetura definida e
o prazo de duas semanas?**

## Fatores de decisão

- **Aderência à arquitetura** da ADR-0002: o framework não pode impor outra organização.
- **Renderização de páginas HTML no servidor**, sem precisar de um frontend separado.
- **Domínio da ferramenta** por quem desenvolve, para reduzir o risco no prazo.
- **Facilidade de testar** rotas sem subir servidor.
- **Peso:** o mínimo de dependências e de "mágica" para um protótipo.

## Opções consideradas

1. **Flask**
2. FastAPI
3. Django
4. Streamlit

## Decisão

Escolhemos o **Flask**.

O Flask é um **microframework**: entrega o roteamento e deixa a organização do
código a cargo da equipe. É exatamente o que a ADR-0002 precisa, porque as camadas
são definidas por nós e não pelo framework. Ele já vem com o **Jinja2** para
renderizar páginas no servidor, tem um cliente de testes embutido e é o framework
que o desenvolvedor mais domina, o que reduz o risco no prazo e facilita explicar o código.

## Prós e contras das opções

### 1. Flask (escolhida)

- ✅ Mínimo e sem estrutura imposta: as camadas da ADR-0002 se encaixam sem conflito.
- ✅ Jinja2 embutido, para páginas renderizadas no servidor.
- ✅ Maduro, muito documentado e dominado pelo desenvolvedor.
- ✅ `app.test_client()` permite testar rotas sem subir servidor.
- ❌ Não valida dados de entrada sozinho. É preciso escolher uma biblioteca para isso (ver ADR-0006).
- ❌ Não gera documentação automática da API (aceitável, pois o foco são páginas, não uma API pública).
- ❌ Como não impõe estrutura, a organização depende da disciplina da equipe (mitigado pelas regras da ADR-0002).

### 2. FastAPI

- ✅ Validação nativa com Pydantic e documentação automática (Swagger).
- ✅ Suporte nativo a programação assíncrona e alto desempenho.
- ❌ Pensado principalmente para **APIs JSON**. Páginas HTML exigem configurar o Jinja2 à parte.
- ❌ Desempenho assíncrono não traz ganho real para 100 registros.
- ❌ Menor domínio do desenvolvedor, o que aumenta o risco no prazo.

### 3. Django

- ✅ Completo: ORM, painel administrativo, autenticação e formulários prontos.
- ❌ Impõe a própria estrutura (apps, `models.py`, `views.py`), que **conflita** com as camadas da ADR-0002.
- ❌ Pesado demais para um protótipo; muito código e configuração que não seriam usados.

### 4. Streamlit

- ✅ Cria telas com gráficos muito rápido, sem HTML.
- ❌ Mistura tela e lógica no mesmo script, o que **quebra a separação em camadas**.
- ❌ Pouco controle sobre layout e rotas; difícil de testar a interface.

## Consequências

- **Positivas:** as camadas da ADR-0002 são implementadas sem adaptação; as páginas
  são renderizadas no servidor sem build de frontend; as rotas podem ser testadas
  com o cliente de testes do Flask.
- **Negativas / riscos:** a validação de entrada precisa de uma biblioteca extra
  (decidida na ADR-0006); a organização depende de seguir as regras da ADR-0002.
- **Como cumprir:**
  1. **Application factory:** a aplicação é criada por uma função `create_app()` em
     `backend/server/app.py`. Isso permite criar uma aplicação separada, com
     configuração própria (ex.: banco de teste), em cada teste.
  2. **Blueprints em `routes/`:** cada assunto tem um *Blueprint*, um conjunto de
     rotas registrado na aplicação, que **apenas liga a URL à função do controller**.
  3. **Rotas e controllers separados:** nos tutoriais de Flask é comum escrever a
     regra dentro da própria função de rota (`@app.route`). **Aqui isso não é
     permitido.** A rota aponta para o controller, e o controller delega ao
     service (regra de ouro da ADR-0002).
  4. **Templates e estáticos:** o Flask é configurado para buscar os templates em
     `frontend/paginas/` e os arquivos estáticos em `frontend/css/` e `frontend/javascript/`.

## Referências

- [ADR-0002](0002-monolito-em-camadas.md): monólito em camadas.
- Documentação do Flask: <https://flask.palletsprojects.com/> (seções *Application Factories* e *Blueprints*).
