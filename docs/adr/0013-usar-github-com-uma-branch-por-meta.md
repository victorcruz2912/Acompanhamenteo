ADR-0013: Usar GitHub Flow, com uma branch por Meta de desenvolvimento
Status: aceita
Data: 2026-12-11
Decisores: candidato(a) responsável pelo protótipo
Contexto e problema

O projeto é desenvolvido por uma pessoa, em Metas de desenvolvimento com objetivo claro (docs/metas/), até a entrega em 18/12/2026, às 14h. A comissão avalia o conteúdo do repositório no prazo final, e há penalidade para atualização depois dele. O repositório tem integração contínua (testes a cada envio).

As Metas 01 e 02 foram concluídas antes da adoção de branches: o repositório atual começou com um único commit que já continha o resultado delas.

Como organizar as branches para manter a versão avaliada sempre funcionando e registrar a entrega de cada Meta?

Fatores de decisão
A main sempre funcionando: é ela que a comissão avalia.
Simplicidade: uma pessoa, prazo curto.
Rastreabilidade: cada Meta identificável no histórico.
Integração com o CI: só entra na main o que passou nos testes.
Opções consideradas
Trabalhar direto na main
GitHub Flow: main + uma branch por Meta, integrada por Pull Request
Git Flow: main, develop, feature/*, release/*, hotfix/*
Decisão

Escolhemos a opção 2.

main: versão estável. Ninguém trabalha diretamente nela.
meta/NN-nome (ex.: meta/03-importacao): o trabalho de cada Meta.
Cada Meta volta para a main por Pull Request, somente com o CI verde.
As Metas 01 e 02 não recebem branches retroativas. O estado ao fim delas é marcado pela tag meta-02, no commit inicial.
Prós e contras das opções
1. Direto na main
✅ Nenhum passo extra.
❌ Trabalho incompleto fica na versão avaliada; sem registro por Meta.
2. GitHub Flow (escolhida)
✅ A main só recebe trabalho testado e concluído.
✅ Cada Pull Request documenta uma Meta no próprio GitHub.
✅ Simples para uma pessoa.
❌ Exige disciplina para não trabalhar na main e para integrar ao fim de cada Meta.
3. Git Flow
✅ Adequado a equipes com várias versões em produção.
❌ Branches develop, release e hotfix sem utilidade num protótipo de uma pessoa.
Consequências
Positivas: versão avaliada sempre estável; histórico organizado por Meta.
Negativas / riscos: esquecer de integrar uma Meta antes do prazo.
Como cumprir:
Nova Meta: git checkout main, git pull e git checkout -b meta/NN-nome.
Fim da Meta: git push, Pull Request, conferir o CI verde, merge, e registrar a Meta em docs/metas/.
Nenhum merge na main depois de 18/12/2026, às 14h.
Referências
docs/metas/README.md: índice das Metas.
ADR-0008: integração contínua.