# Meta 03: modelo de dados e importação com tratamento dos dados

- **Período:** 10/12 a 11/12/2026
- **Branch:** `meta/03-importacao`
- **Status:** concluída

## Objetivo

Carregar a base da comissão no banco, tratando os problemas de qualidade com regras
explicáveis, sem apagar registros, e de forma que funcione com qualquer base que siga o dicionário.

## O que foi feito

- Análise da base fornecida, ficha a ficha, e registro das decisões:
  [ADR-0009](../adr/0009-politica-de-tratamento-dos-dados.md) (substituída),
  [ADR-0010](../adr/0010-fichas-em-aberto-no-tempo-de-busca.md),
  [ADR-0011](../adr/0011-tratamento-no-nivel-do-campo.md),
  [ADR-0012](../adr/0012-inserir-red-ausente.md) e
  [ADR-0014](../adr/0014-representante-etapas-unicas-e-cadastro-por-campo.md).
- Estratégia de branches: [ADR-0013](../adr/0013-estrategia-de-branches.md).
- Modelo de dados com 7 tabelas e migration revisada ([modelo-de-dados.md](../modelo-de-dados.md)).
- Leitura e validação dos 4 CSVs (`backend/services/leitura_csv.py`, `backend/validators/csv_schemas.py`).
- Motor de tratamento com as regras RN-001 a RN-024 (`backend/services/tratamento.py`).
- Situação, tentativas e tempo de busca das fichas, e verificação de coerência (`backend/services/fichas.py`).
- Importação ponta a ponta (`backend/services/importacao_service.py`,
  `backend/repositories/importacao_repository.py`, `database/seeds/importar.py`).
- Documentos: [regras-de-negocio.md](../regras-de-negocio.md) e [tratamento-dos-dados.md](../tratamento-dos-dados.md).
- 87 testes (unitários por regra, leitura dos CSVs, base fornecida, restrições do banco e bases com
  valores fora do formato), cobertura de 98%.

## Problemas encontrados e soluções

- **A primeira política de tratamento produzia resultados errados.** Descartar o registro inteiro
  por um campo errado tornava "não encontradas" fichas que foram comunicadas (F00008, F00097).
  Solução: tratamento no nível do campo (ADR-0011) e verificação de coerência na importação.
- **Erro no script de análise.** A hora vazia era tratada como meia-noite, o que fazia um REC
  real parecer anterior à RED. Corrigido: hora vazia é tratada como desconhecida (RN-020).
- **Ordem de gravação no banco.** A chave estrangeira recusou ausências gravadas antes dos
  colaboradores. Solução: gravar por etapas, na ordem das dependências. Como tudo roda numa
  transação, a tentativa com erro não deixou dados pela metade.
- **Revisão dos modelos.** Uma revisão testada contra o banco encontrou: (1) colunas com limite
  de tamanho que recebiam valores do arquivo, de modo que uma única linha estranha derrubava a
  importação inteira (texto longo, id gigante, código de 4 letras); (2) o registro gerado guardava
  o texto JSON "null" em vez do NULL do banco; (3) dados guardados em dois lugares (prioridade
  no lançamento e na ficha; pessoa informada em coluna e nos valores originais); (4) chaves
  estrangeiras sem índice; (5) nome de restrição incompleto; (6) duas importações simultâneas
  num banco vazio faziam a segunda falhar. Soluções: textos sem limite com validação na entrada,
  JSON com NULL real, cada dado num lugar só, restrições CHECK e UNIQUE testadas, índices
  pelas consultas previstas, trava no início da importação e impressão digital dos arquivos.
- **Regras que falhavam em bases diferentes da fornecida.** Testes com bases alteradas de propósito
  mostraram que o representante da RN-018 podia ser uma cópia (P1), que etapas únicas repetidas
  não eram tratadas (P2) e que um campo inválido no cadastro apagava uma pessoa inteira (P3).
  Solução: ADR-0014. Nenhum número da base fornecida mudou.
- **Uma restrição CHECK deixava passar um expediente pela metade.** Em SQL, uma comparação com
  NULL dá "desconhecido", e o CHECK aceita. Um teste revelou o caso; a regra passou a exigir
  `IS NOT NULL` explicitamente.
- **Branches adotadas no meio do projeto.** As Metas 01 e 02 ficaram no commit inicial,
  marcado pela tag `meta-02`, sem branches retroativas (ADR-0013).

## Como verificar

| Verificação | Resultado esperado |
|---|---|
| `alembic upgrade head` | Cria as 7 tabelas |
| `python -m database.seeds.importar` | 695 linhas, 1 inserida, 15 descartadas, 17 sinalizadas; 80 / 6 / 12 fichas; coerência OK |
| `python -m pytest` | 87 testes aprovados |

## Próximos passos

- **Meta 04:** indicadores das perguntas 1, 2, 5, 6, 7 e 8.