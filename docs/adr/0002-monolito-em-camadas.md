# ADR-0002: Adotar monólito em camadas organizado por tipo técnico

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-07, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A ferramenta precisa importar registros de produtividade (50 a 100, fictícios e
com falhas propositais), tratar ausentes e duplicados, consultar e comparar
períodos, emitir alertas explicados e gerar um relatório de rotina.

O desafio avalia **lógica e correção das regras** (15), **testes** (10) e
**qualidade do código** (10). Também exige **instruções de manutenção** e uma
**demonstração de 15 minutos**. Ou seja, o código precisa ser correto,
testável, fácil de manter por outra pessoa e fácil de explicar.

**Como organizar o código para que as regras de negócio fiquem isoladas,
testáveis e fáceis de explicar, sem complexidade desnecessária para um protótipo?**

## Fatores de decisão

- **Testabilidade:** regras de negócio testáveis sem tela, sem servidor e sem banco.
- **Simplicidade:** estrutura proporcional a um protótipo de duas semanas com poucos assuntos.
- **Explicabilidade:** a estrutura pode ser mostrada e entendida em poucos minutos.
- **Manutenção:** quem chegar depois sabe onde procurar cada coisa.
- **Evolução:** permitir crescer sem reescrever tudo.

## Opções consideradas

1. Script único (tudo em um arquivo, ou um app sem separação de responsabilidades)
2. **Monólito em camadas organizado por tipo técnico**
3. Monólito modular (uma pasta por assunto, com camadas dentro)
4. Microsserviços

## Decisão

Escolhemos a **opção 2: monólito em camadas organizado por tipo técnico**.

O sistema tem apenas quatro assuntos: registros, qualidade dos dados, indicadores
e relatórios. A separação por camadas já isola as regras de negócio em um lugar
próprio (`services/`), que é o que garante testabilidade e correção. Uma pasta
por módulo (opção 3) ficaria quase vazia com tão poucos assuntos, e acrescentaria
estrutura sem benefício. Um script único (opção 1) não permite testar as regras
isoladamente, e microsserviços (opção 4) são desproporcionais ao problema.

### Estrutura resultante

```text
backend/
  server/        # cria a aplicação e registra as rotas (ponto de entrada)
  config/        # variáveis de ambiente, caminhos, conexão com o banco
  routes/        # define os endereços (URLs) e qual controller atende cada um
  controllers/   # recebe a requisição, chama o service, devolve a resposta
  services/      # REGRAS DE NEGÓCIO: limpeza, cálculos, alertas, relatório
  repositories/  # ÚNICO ponto de acesso ao banco de dados
  models/        # estrutura das tabelas
  validators/    # formato válido dos dados que entram
frontend/
  paginas/       # templates HTML
  css/
  javascript/
database/
  migrations/    # evolução do esquema do banco
  seeds/         # carga dos dados fictícios
  dados/         # CSV fictício fornecido pela comissão
docs/            # ADRs, metas, regras de negócio, pendências...
tests/           # testes automatizados
```

### Fluxo de uma requisição

```text
Usuário → routes → controllers → services → repositories → banco
                       ↑              ↑
                  validators     (regras puras)
```

## Prós e contras das opções

### 1. Script único

- ✅ O mais rápido para começar.
- ❌ Regra de negócio misturada com tela e leitura de arquivo: difícil de testar isoladamente.
- ❌ Fica confuso conforme cresce; ruim para manutenção e para a qualidade do código.

### 2. Monólito em camadas por tipo técnico (escolhida)

- ✅ Cada camada tem uma responsabilidade clara; as regras ficam em `services/` e são testáveis sozinhas.
- ✅ Estrutura amplamente conhecida no mercado (ex.: MVC, padrão *controller/service/repository*), o que facilita a manutenção por terceiros.
- ✅ Proporcional ao tamanho do problema.
- ❌ Os arquivos de um mesmo assunto ficam espalhados em várias pastas (mitigado pela convenção de nomes, ex.: `registro_controller.py` e `registro_repository.py`).
- ❌ Se o sistema crescer muito, as pastas de camada ficam lotadas.

### 3. Monólito modular

- ✅ Tudo de um assunto fica em uma pasta; os módulos podem ser separados no futuro.
- ❌ Com 4 assuntos, gera muitas pastas com um único arquivo: complexidade sem benefício agora.
- ❌ Exige definir e manter as fronteiras ("portas públicas") entre módulos, um esforço que não se paga num protótipo.

### 4. Microsserviços

- ✅ Escala e implanta partes de forma independente.
- ❌ Exige rede, vários processos e orquestração: desproporcional para 100 registros e um protótipo.
- ❌ Aumenta muito os pontos de falha e o tempo de desenvolvimento.

## Consequências

- **Positivas:** as regras de negócio podem ser testadas sem servidor nem banco;
  cada pergunta da banca ("onde está a regra X?") tem um lugar óbvio para a resposta;
  quem for manter sabe onde procurar.
- **Negativas / riscos:** com o crescimento, pode ser preciso migrar para a opção 3.
  Isso seria registrado em uma nova ADR que substitua esta.
- **Como cumprir (regras da equipe):**
  1. **Regra de ouro:** o `controller` não contém regra de negócio. Ele recebe a
     requisição, delega ao `service` e devolve a resposta.
  2. **Acesso ao banco só pelos repositories:** nenhum controller ou service acessa
     o banco diretamente. Assim, trocar o banco ou usar um banco de teste afeta
     uma única camada, e os services podem ser testados com dados em memória.
  3. **Direção das dependências:** `routes → controllers → services → repositories`.
     Uma camada nunca importa uma camada **acima** dela (um service nunca importa
     um controller).
  4. **Nomes:** arquivos em `snake_case`, o padrão do Python (PEP 8), com o assunto
     no nome (`indicador_service.py`).
  5. **Rastreabilidade:** cada regra de negócio recebe um ID (`RN-001`...) usado em
     `docs/regras-de-negocio.md`, no comentário do service que a aplica e no nome
     do teste. Assim, cada regra pode ser seguida da especificação até o teste.
  6. **Fora do escopo do protótipo:** autenticação e atualização em tempo real não
     foram previstas porque o desafio não as pede. Isso fica registrado em
     `docs/limitacoes-e-melhorias.md`.

## Referências

- [ADR-0001](0001-registrar-decisoes-com-adr.md): uso de ADRs.
- Documento do desafio, páginas 4 (escopo e entregas) e 5 (critérios de avaliação).
