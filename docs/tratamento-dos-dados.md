# Tratamento dos dados

Problemas encontrados na base fornecida (`database/dados/`) e o que foi feito com cada um.
As regras estão em [regras-de-negocio.md](regras-de-negocio.md); os motivos, nas ADRs
[0011](adr/0011-tratamento-no-nivel-do-campo.md), [0012](adr/0012-inserir-red-ausente.md),
[0014](adr/0014-representante-etapas-unicas-e-cadastro-por-campo.md) e
[0023](adr/0023-percurso-da-ficha-fila-e-alertas.md) (RN-025).

Para reproduzir os números: `python -m database.seeds.importar`. Eles também são conferidos
automaticamente pelo teste `tests/integracao/test_base_fornecida.py`. Na aplicação, a tela
**Qualidade dos dados** ([ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md)) mostra cada
registro tratado, com a linha da planilha, o valor que veio e o valor usado.

## Visão geral

| Item | Quantidade |
|---|---|
| Linhas em `producao.csv` | 695 |
| Descartadas dos cálculos (cópias ou impossíveis) | 15 (2,2%) |
| Válidas, mas sinalizadas para análise | 17: 16 linhas do arquivo e a RED inserida (a tela Qualidade dos dados mostra as duas contas separadas) |
| Registros inseridos pelo tratamento (RED ausente) | 1 |
| Fichas | 98: 80 encontradas, 6 não localizadas, 12 em aberto |
| Tabelas de apoio | sem problemas (nenhum aviso) |
| Etapas únicas repetidas (DIS, ENC, COM, PER) | nenhuma |
| Verificação de coerência (toda ficha comunicada está encontrada) | OK |

## Problemas encontrados

| Regra | Problema | Registros | Exemplo | O que foi feito |
|---|---|---|---|---|
| RN-001 | Código com espaços ou minúsculas | 5 | `rec`, `" DEV"` | Padronizado |
| RN-002 | Data em `dd/mm/aaaa` | 4 | `04/03/2026` (F00041) | Convertida |
| RN-003 | Cópia exata | 5 | id 52, 348, 397, 539, 646 | Descartada a cópia |
| RN-004 | Fora do período | 2 | DEV em 27/02 (F00030), antes de a ficha existir | Descartado |
| RN-005 | Fim de semana | 3 | REC em 07/03 (F00008), 08/03 (F00095), 14/03 (F00048) | Descartado; cada ficha tem o REC real em dia útil |
| RN-018 | Registro redundante | 5 | REC repetido minutos depois por buscador de folga, inexistente ou que ainda não tinha entrado | Descartado; vale o representante |
| RN-019 | Buscador inválido no evento real | 1 | F00008: REC às 16:07 com o buscador inexistente C12 | Crédito a C02, que tinha a ficha pela RED |
| RN-020 | Hora vazia ou inválida | 6 | DEV às 19:05 (F00077); REC sem hora (F00097) | 3 completadas no horário padrão; 3 desconsideradas (o REC da F00097 fica com tempo indeterminado) |
| RN-021 | Dia de busca sem RED | 1 | F00035: REC em 05/03 sem RED no dia | RED inserida às 08:30, marcada como gerada |
| RN-022 | Área divergente no dia | 2 | DEV na Área 1 com RED na Área 2 (F00002, F00007) | Vale a área da RED |
| RN-023 | Responsável de férias | 1 | ENC de C10 em 12/03 (F00080) | Evento válido, sem crédito |
| RN-010 | Id repetido em registros diferentes | 2 | id 374 (RED da F00059 e REC da F00048) | Ambos mantidos |
| RN-013 | COM sem ENC | 1 | F00068 | Sinalizado |
| RN-014 | Prioridade inconsistente | 2 | F00026, F00053 | Vale a predominante |
| RN-015 | PER antes do previsto | 1 | F00085: 2 de 5 tentativas, sem líder na última | Mantida como não localizada (vale o registro do chefe, ADR-0023), sinalizada; alerta de Atenção em 13/03 |

### Observações

- **Um erro, vários sintomas.** O REC da F00008 copiado para um sábado é, ao mesmo tempo,
  "fim de semana", "antes da RED" e "recebimento repetido". A ordem de aplicação das regras
  faz com que ele seja contado uma única vez (RN-005).
- **O id 364 não existe.** Os ids são sequenciais na ordem dos registros, e o 364 é exatamente
  a posição de uma RED das 08:30 de 09/03. A RED da F00059, com o id 374 repetido, provavelmente
  deveria ser 364. Como a chave é própria, isso não afeta os cálculos.
- **Dias úteis sem lançamento e sem ausência:** C02 em 10/03 e C07 em 11/03. Não é erro de
  registro a tratar, e sim um indicador (pergunta 7), apresentado na Meta 04.
- **O percurso das fichas segue o fluxo** (ADR-0023). Toda ficha não encontrada foi buscada de
  novo no dia útil seguinte, e toda ficha distribuída foi buscada no mesmo dia. Houve 11 quintas
  tentativas, todas de líderes: 6 acharam o processo e 5 não, e nessas 5 o PER veio no mesmo dia.
  Por isso a **RN-025** (busca depois do encerramento) não tem nenhuma ocorrência, e nenhuma ficha
  ficou sem o PER depois da 5ª tentativa. Essas regras valem para a base de verificação e são
  comprovadas por testes com casos montados à mão (`tests/unitarios/test_percurso.py`,
  `test_alertas.py` e `test_tratamento.py`).

## O que parece erro, mas não é

| Situação | Por que é válida |
|---|---|
| Chefe registrando RED, REC, DEV e ENC de 11 a 13/03 (79 registros) | C10 estava de férias; o chefe cobre o líder (regra 4). Registrado como "cobertura" (RN-017) |
| Líderes como buscadores (13 casos) | Todos na 5ª tentativa ou com buscador da equipe ausente (regra 4) |
| Mais de uma RED no mesmo dia | Repasses no meio do dia, com a observação correspondente (fluxo, item 2) |
| REC divergente sem DEV no mesmo dia (F00043, F00092) | No REC, o buscador já entregou a ficha ao líder (fluxo, item 3) |
| Buscador da Equipe 2 na Área 1 | Permitido pela regra 3 |
| Nenhum REC no horário de almoço do buscador | Verificado: 0 de 89 |

## Como a primeira análise foi revista

A primeira versão das regras ([ADR-0009](adr/0009-politica-de-tratamento-dos-dados.md)) descartava
o registro inteiro quando um campo estava errado. Com ela, as fichas F00008 e F00097 seriam dadas
como não encontradas, embora tenham sido comunicadas ao solicitante. A verificação de coerência
passou a fazer parte da importação justamente para impedir esse tipo de erro.

## A base de teste

A base fornecida não tem todos os problemas que as regras tratam: não há nenhuma ocorrência da
RN-016, da RN-024 nem da RN-025. A base de verificação da comissão tem "outras inconsistências".
Para conferir o tratamento com uma segunda base, o gerador `database/seeds/gerar_base_de_teste.py`
cria a pasta `database/dados/base-de-teste/`
([ADR-0024](adr/0024-bases-e-qualidade-dos-dados-na-tela.md), D2):

- **outros valores:** outra equipe (12 pessoas, com códigos e nomes fictícios), outro período (3
  semanas de maio de 2026), outras folgas e férias, e um buscador que entra no meio do período;
- **outras inconsistências:** 32 plantadas no arquivo de produção, em linhas conhecidas (pelo menos
  uma de cada regra ativa e a ficha sem o PER depois da 5ª tentativa), e mais 4 nas tabelas de
  apoio.

O `LEIAME.md` da pasta lista cada inconsistência plantada, a regra que deve tratá-la e o resultado
esperado, calculado pela simulação sem usar o sistema. O teste
`tests/integracao/test_base_de_teste.py` confere esperado × obtido:
- cada linha plantada recebe exatamente as ocorrências esperadas, e nenhuma outra linha tem
  problema;
- a situação de cada uma das 145 fichas é a mesma da simulação;
- o período, os avisos das tabelas de apoio e a pergunta 7 também batem.

Para usar a base de teste: `python -m database.seeds.importar --pasta database/dados/base-de-teste`,
ou "Usar esta base" na tela Bases.

### Bases alteradas e arquivos fora do formato

Na entrega, o sistema também foi testado com bases montadas a partir da fornecida
([ADR-0025](adr/0025-execucao-pela-comissao.md), `tests/integracao/test_bases_alteradas.py`):
- com **outros códigos** de pessoas e de fichas, outros nomes e as datas 9 semanas depois, o
  resultado é **exatamente** o da base fornecida (nenhum valor da base está no código); o mesmo
  vale para as linhas fora de ordem e as colunas em outra ordem;
- uma base com **linhas problemáticas a mais** (datas e horas impossíveis, códigos desconhecidos,
  linha vazia, valores a mais que o cabeçalho, HTML) é tratada pelas mesmas regras, com avisos em
  português, e as telas abrem para os dois perfis;
- uma linha com **valores a mais** que o cabeçalho continua valendo: os valores a mais são
  desconsiderados, com aviso;
- um **arquivo fora do formato** (que não está em UTF-8, separado por vírgula ou sem uma coluna) é
  recusado com uma mensagem que diz o arquivo e o formato esperado, e a base em uso não muda.
