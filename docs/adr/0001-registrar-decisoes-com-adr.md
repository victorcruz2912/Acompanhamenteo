# ADR-0001: Registrar decisões de arquitetura com ADRs no formato MADR

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-07, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

O desafio técnico avalia, além do código, a **documentação** (15 pontos), a
**compreensão do problema** (10) e a **apresentação da solução** (10). A banca
vai perguntar por que cada ferramenta e cada regra foram escolhidas. Além disso,
a ferramenta deve poder ser mantida por outras pessoas depois do protótipo.

Se o motivo de uma escolha fica só na memória de quem desenvolveu, ele se perde.
**Como registrar as decisões técnicas de forma que qualquer pessoa entenda o
"porquê" sem precisar ler o código ou perguntar ao autor?**

## Fatores de decisão

- Explicar **por que** algo foi escolhido, e não apenas **o que** foi feito.
- Mostrar as **alternativas avaliadas** e por que foram descartadas.
- Ficar **junto do código**, versionado no Git.
- Ser **leve** o suficiente para um prazo de duas semanas.
- Manter o **histórico**: uma decisão mudada não pode apagar a anterior.

## Opções consideradas

1. Não documentar decisões (só README e comentários no código)
2. Um único arquivo `decisoes-tecnicas.md` com todas as decisões
3. ADRs no formato **Nygard** (Contexto, Decisão, Consequências)
4. ADRs no formato **MADR** (acrescenta fatores, opções e prós/contras)

## Decisão

Escolhemos a **opção 4: ADRs no formato MADR**, um arquivo por decisão, em
`docs/adr/`, numerados em sequência (`0001`, `0002`...).

O MADR obriga a registrar as **opções consideradas e os prós e contras de cada
uma**, que é exatamente o que precisamos para defender as escolhas diante da banca.
Ter um arquivo por decisão mantém cada uma curta e com histórico próprio no Git.

## Prós e contras das opções

### 1. Não documentar decisões

- ✅ Zero esforço extra.
- ❌ O "porquê" se perde; a manutenção futura vira adivinhação.
- ❌ Perde pontos diretamente em Documentação e Compreensão do problema.

### 2. Arquivo único `decisoes-tecnicas.md`

- ✅ Simples; tudo em um só lugar.
- ❌ Cresce sem estrutura e mistura decisões de natureza diferente.
- ❌ Quando uma decisão muda, a tendência é **reescrever** o texto e perder o histórico.

### 3. ADR formato Nygard

- ✅ Muito curto; é o formato original e mais conhecido.
- ❌ Não exige listar alternativas, então o "por que não a outra?" fica de fora.

### 4. ADR formato MADR

- ✅ Seções fixas para fatores, opções e prós/contras.
- ✅ Um arquivo por decisão: fácil de citar ("ver ADR-0004").
- ✅ É texto Markdown versionado no Git, ao lado do código.
- ❌ Um pouco mais longo de escrever que o Nygard.

## Consequências

- **Positivas:** cada escolha pode ser defendida com uma referência; quem
  mantiver o sistema depois entende o raciocínio; o histórico fica preservado.
- **Negativas / riscos:** exige disciplina para escrever a ADR **no momento**
  da decisão, e não no fim do projeto.
- **Como cumprir:**
  - Toda escolha de tecnologia, arquitetura ou **regra de negócio relevante**
    gera uma ADR.
  - Uma ADR **aceita não é editada** no conteúdo. Se a decisão mudar, cria-se uma
    nova ADR e a antiga passa ao status "substituída por ADR-NNNN".
  - Novas ADRs partem do modelo [`0000-modelo.md`](0000-modelo.md).
  - O índice [`README.md`](README.md) desta pasta é atualizado a cada nova ADR.

## Referências

- Michael Nygard, *Documenting Architecture Decisions* (2011), formato original.
- MADR: <https://adr.github.io/madr/>
