# ADR-0008: Usar pytest para os testes automatizados

- **Status:** aceita
- **Data:** 2026-12-10
- **Decisão original:** 2026-12-09, em repositório anterior. Data atualizada a pedido da comissão.
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

O desafio avalia **testes** (10 pontos) e **lógica e correção das regras** (15 pontos),
e pede a entrega das **regras de integração, cálculo e testes**. Os dados de entrada
contêm **falhas propositais**, então cada regra de tratamento (ausentes, duplicados,
valores inválidos) precisa ser comprovada, e não apenas descrita.

A arquitetura ([ADR-0002](0002-monolito-em-camadas.md)) separa as regras de negócio
(`services/`, `validators/`) do acesso ao banco (`repositories/`) e da web (`routes/`,
`controllers/`), justamente para que cada parte possa ser testada.

**Qual ferramenta usar para os testes, e como organizá-los para provar que as regras
estão corretas?**

## Fatores de decisão

- **Legibilidade:** um teste deve ser lido como uma especificação da regra.
- **Preparação reutilizável:** criar aplicação, banco de teste e dados de exemplo sem repetir código.
- **Diagnóstico:** quando um teste falha, deve ficar claro o que era esperado e o que veio.
- **Integração** com Flask, SQLAlchemy e CI.
- **Rastreabilidade:** ligar cada teste à regra de negócio que ele comprova.

## Opções consideradas

1. unittest (biblioteca padrão do Python)
2. **pytest**
3. behave (testes em linguagem natural, estilo BDD)

## Decisão

Escolhemos o **pytest**, com o plugin **pytest-cov** para medir a cobertura dos testes.

No pytest, um teste é uma **função comum com `assert`**, o que deixa cada teste curto e
legível. As **fixtures** preparam o que os testes precisam (uma aplicação Flask criada
com `create_app()`, um banco de teste, registros de exemplo) e são reaproveitadas por
todos. Quando um `assert` falha, o pytest mostra os valores comparados, sem que seja
preciso escrever mensagens manualmente.

### Exemplo

```python
# tests/unitarios/test_rn003_quantidade_negativa.py
def test_rn003_quantidade_negativa_e_rejeitada():
    resultado = validar_registro({"quantidade": "-8", ...})
    assert resultado.valido is False
    assert resultado.motivo == "quantidade deve ser maior ou igual a 0"
```

O mesmo teste em `unittest` exigiria uma classe, herança de `unittest.TestCase` e
o uso de `self.assertFalse(...)` e `self.assertEqual(...)`.

## Prós e contras das opções

### 1. unittest

- ✅ Já vem com o Python; nenhuma dependência extra.
- ❌ Mais verboso: classes obrigatórias e métodos específicos (`assertEqual`, `assertTrue`...).
- ❌ Preparação com `setUp`/`tearDown` por classe, menos flexível que fixtures.

### 2. pytest (escolhida)

- ✅ Testes curtos, com `assert` simples.
- ✅ Fixtures reutilizáveis e combináveis (aplicação, banco, dados).
- ✅ Mensagens de falha detalhadas automaticamente.
- ✅ Padrão de mercado em Python; plugins para cobertura (pytest-cov) e integração com Flask.
- ✅ Também executa testes escritos para o unittest, sem risco de ficar preso.
- ❌ É uma dependência externa (instalada pelo `requirements.txt`).
- ❌ As fixtures, por serem injetadas pelo nome, exigem entender esse mecanismo para ler os testes.

### 3. behave

- ✅ Cenários escritos em linguagem natural (até em português), legíveis por não programadores.
- ❌ Exige manter os cenários em texto **e** o código que os executa: o dobro de arquivos.
- ❌ Desproporcional para um protótipo de duas semanas.

## Organização dos testes

```text
tests/
├── conftest.py      # fixtures compartilhadas: aplicação, banco de teste, dados de exemplo
├── unitarios/       # regras puras: validators e services, SEM banco e SEM servidor
├── integracao/      # repositories e ETL completo, contra o BANCO DE TESTE
└── rotas/           # páginas e rotas, com o cliente de testes do Flask
```

| Tipo | O que comprova | Precisa de banco? | Velocidade |
|---|---|---|---|
| Unitário | Cada regra de negócio isolada (validar, normalizar, detectar duplicados, calcular, alertar) | Não | Milissegundos |
| Integração | Gravar e consultar no PostgreSQL; o ETL do CSV até o banco | Sim (banco de teste) | Segundos |
| Rotas | Cada página responde e mostra o esperado | Sim (banco de teste) | Segundos |

A maior parte dos testes deve ser **unitária**: é onde estão as regras, e é o que a
separação em camadas da ADR-0002 permite.

## Consequências

- **Positivas:** cada regra de negócio tem uma prova executável; os testes servem como
  documentação viva das regras; erros de regressão aparecem antes da entrega.
- **Negativas / riscos:** os testes de integração dependem de um PostgreSQL disponível;
  manter os testes atualizados exige disciplina a cada mudança de regra.
- **Como cumprir:**
  1. **Toda regra de negócio tem ao menos um teste**, nomeado com o ID da regra
     (`test_rn003_...`), conforme a rastreabilidade da ADR-0002.
  2. **Os testes nunca usam o banco principal.** Usam um banco separado
     (`produtividade_teste`), indicado pela variável `DATABASE_URL_TESTE`.
     Cada teste começa com o banco limpo: as alterações são desfeitas ao final.
  3. **Testes unitários não acessam banco nem servidor.** Se um teste de regra precisa
     do banco, é sinal de que a regra está na camada errada.
  4. Um teste de integração executa o **ETL completo** sobre um CSV de exemplo com falhas
     conhecidas e confere quantos registros foram aceitos, rejeitados e por quê.
  5. A cobertura é medida com `pytest --cov=backend`. A meta é cobrir **todas** as regras
     de `services/` e `validators/`; o percentual total é acompanhado, não perseguido.
  6. **Integração contínua:** o GitHub Actions roda os testes a cada envio ao repositório,
     com um PostgreSQL 17 temporário criado no servidor do próprio GitHub (o que não exige
     Docker na máquina de desenvolvimento).

## Referências

- [ADR-0002](0002-monolito-em-camadas.md): camadas e rastreabilidade com IDs `RN-xxx`.
- [ADR-0003](0003-framework-web-flask.md): `create_app()` e cliente de testes do Flask.
- [ADR-0007](0007-postgresql-instalado-sem-docker.md): PostgreSQL 17 instalado localmente.
- pytest: <https://docs.pytest.org/>
- pytest-cov: <https://pytest-cov.readthedocs.io/>
- Documento do desafio, páginas 4 e 5 (entregas e critérios de avaliação).
