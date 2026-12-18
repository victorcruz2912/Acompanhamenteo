# ADR-0020: Telas de acompanhamento: painel do dia, operadores, comparação e importação pela tela

- **Status:** aceita. As telas (D1 a D4) foram **substituídas pela
  [ADR-0021](0021-cinco-telas-e-painel-de-produtividade.md)**: o menu passou a ter cinco telas
  (Acompanhar produtividade, Operadores, Fichas, Importar dados e Relatório), e o painel do dia e a
  tela Comparar saíram. A importação pela tela (D5) e as medidas complementares continuam valendo.
- **Data:** 2026-12-16
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

A ADR-0019 entregou um gerador de relatório. Ao comparar com o material do desafio, o Victor
viu que uma tela só não basta. O desafio pede uma **ferramenta** para "acompanhar, dia a dia,
quanto a equipe produz e onde há pendências", que também consiga "comparar períodos ou grupos",
"tratar dados ausentes e duplicados" e "gerar relatório de rotina". O gerador cobre o relatório de
rotina. Faltavam:
- a visão do dia, com as pendências;
- uma visão por operador;
- a comparação livre de períodos e de grupos (a evolução semana a semana da ADR-0019 compara
  só semanas seguidas);
- um jeito de trocar a base sem o terminal.

**Quais telas oferecer, o que cada uma mostra e quem pode usá-las?**

## Fatores de decisão

- **O pedido do desafio:** dia a dia, pendências, comparar períodos ou grupos, tratar dados,
  relatório de rotina.
- **Os alertas apoiam a liderança e não decidem sozinhos** (está no material do desafio): os
  painéis mostram o motivo e o contexto, e o perfil Consulta não vê a comparação com o grupo.
- **Nenhum cálculo novo sem necessidade:** as telas juntam os indicadores já testados
  (ADR-0015 a 0017).
- **Segurança:** a importação troca a base inteira; o envio de arquivos é uma porta de entrada.
- **Prazo:** 18/12 às 14h.

## Decisões

### D1. Cinco telas, num menu

| Tela | Endereço | Para quê | Quem |
|---|---|---|---|
| Painel do dia (página inicial) | `/painel` | Quanto a equipe produziu no dia e onde há pendências | Gestor e Consulta |
| Operadores | `/operadores` | Todos os operadores lado a lado; e o painel de cada um | Gestor e Consulta |
| Comparar | `/comparar` | Dois períodos quaisquer, ou equipes e funções | Gestor e Consulta |
| Relatórios | `/relatorios/` | O gerador de relatório de rotina (ADR-0019) | Gestor e Consulta |
| Importar dados | `/importar` | Enviar os 4 CSVs e trocar a base | Só o Gestor |

O menu mostra só as telas que o perfil pode abrir. Esconder o link não protege: cada rota confere a
permissão e responde 403 (ADR-0018).

### D2. Painel do dia: o último dia com registro, comparado com a média

O painel abre no **último dia com algum lançamento válido** na base (na base fornecida, a sexta
13/03, e não o domingo 15/03, que é o fim do período). A pessoa pode escolher outro dia.

Cartões do topo:
- **lançamentos de busca no dia** (crédito do buscador: RED, REC e DEV) e **fichas encontradas no
  dia**, cada um comparado com a **média por dia útil anterior** = total dos dias anteriores,
  dentro da base, ÷ número de dias úteis desse intervalo. No primeiro dia não há média;
- **pendências:** fichas em aberto no fim do dia, contando desde o início da base, com a mais
  antiga em destaque;
- jornada registrada em busca do núcleo no dia; pessoas sem registro no dia; fichas atendidas e
  não localizadas desde o início da base;
- só para o Gestor: **quem está fora do padrão do grupo**, do início da base até o dia (ADR-0016).

Abaixo: a produção por dia (gráfico), os lançamentos de cada pessoa no dia, a lista de pendências
(da mais antiga para a mais nova) e a situação de cada pessoa no dia (com registro, sem registro,
ausente, ainda não estava na equipe, dia não útil).

Opções consideradas: abrir no último dia (escolhida, porque o desafio fala em "dia a dia"); abrir
no período inteiro (já é o que o gerador e a tela de operadores mostram).

### D3. Operadores: todos lado a lado e o painel de cada um

Sem operador escolhido, a tela mostra **todos** numa tabela (lançamentos como buscador e como
responsável, fichas encontradas, dias e horas disponíveis, busca por hora disponível, % em
busca, dias sem registro e, para o Gestor, a situação na comparação com o grupo), dois gráficos
(busca por hora disponível e % em busca) e um link para o painel de cada um.

O **painel de um operador** mostra o cadastro (função, equipe, desde quando, jornada,
expediente), cartões com os números do período, a produção por dia e as seções do gerador de
relatório **filtradas por ele**: pontos de atenção (Gestor), produção, evolução, tempo em busca e
dias sem registro. Reaproveitar as seções garante os mesmos números do relatório, e o CSV de
cada tabela já sai filtrado pela pessoa.

### D4. Comparar: dois períodos, ou equipes e funções

- **Dois períodos (A e B):** a mesma conta da ADR-0015 (quantidades e taxa por hora disponível;
  variação da taxa com o A como base). Em branco, A = semana 1 e B = semana 2 da base. Filtros de
  atividade, equipe e pessoa; equipe e pessoa só escolhem as linhas, e os totais por função
  continuam do núcleo.
- **Equipes ou funções:** soma os números das pessoas de cada grupo. As **taxas dividem pela soma
  das horas disponíveis do grupo** (e não fazem a média das taxas das pessoas), para que um grupo
  maior ou com mais horas pese certo. Quem não tem horas calculáveis (sem jornada no cadastro) fica
  fora das taxas e é contado em "pessoas sem horas", como nos totais da jornada. Na base fornecida,
  o % em busca por função é igual ao da jornada da ADR-0015 (78,9%, 26,7% e 0,0%).

### D5. Importar dados pela tela, só o Gestor, sem confirmação

A tela recebe os 4 CSVs (e, opcionalmente, o período) e faz o mesmo que o comando
`python -m database.seeds.importar`: trata os dados e **substitui a base inteira**. Depois mostra o
resumo do tratamento: linhas descartadas, sinalizadas e inseridas, fichas por situação,
ocorrências por regra, avisos do cadastro e a verificação de coerência. Isso mostra, na tela, o
tratamento de dados ausentes e duplicados que o desafio pede.

Uma permissão nova, **`importar`**, só do Gestor, complementa as permissões da ADR-0018.

Segurança do envio:
- o nome que vem do navegador é **ignorado**: cada arquivo é gravado com o nome fixo do campo
  (`producao.csv`...), numa pasta temporária apagada logo depois. Assim ninguém escolhe onde o
  arquivo vai parar (por exemplo, com `../`);
- limite de **5 MB** no total (`TAMANHO_MAXIMO_DO_ENVIO_MB`), com a resposta 413 acima disso;
- arquivo inválido (colunas que faltam, outra codificação, outro separador) é recusado com a
  mensagem do motivo, e **a base não é trocada** (a leitura acontece antes de apagar a base antiga);
- a importação registra **quem enviou** ("enviada pela tela por chefe"), e não o caminho da pasta
  temporária.

Opções consideradas: com prévia e confirmação (mais seguro contra uma troca por engano, mas mais
trabalho); direto (escolhida pelo Victor); não ter a tela (a comissão já tem o comando no README).

### Medidas complementares

- Os mesmos cuidados das ADRs 0018 e 0019 em todas as telas: números no padrão brasileiro, valor
  ausente escrito por extenso, tabelas acessíveis, sem script nem estilo dentro do HTML,
  impressão sem menu e sem formulários.
- **Cartões** (os números grandes do topo) com o rótulo, o valor e o detalhe em texto; os que
  pedem atenção (pendências, pessoas sem registro, fora do padrão) ganham uma cor **e** aparecem
  em texto, nunca só pela cor.
- Sem base importada, o painel explica o comando e, para o Gestor, leva à tela de importação.

## Consequências

- **Positivas:** a ferramenta cobre o que o desafio pede, tela por tela; os números são os
  mesmos do gerador de relatório, porque vêm dos mesmos cálculos; a troca de base pode ser feita
  sem o terminal; tudo testado, inclusive as permissões, os envios inválidos e os erros plantados
  de propósito.
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - a importação não pede confirmação e não guarda as bases anteriores (não há como desfazer);
  - o formulário de importação não tem um token contra CSRF: a proteção é o cookie
    `SameSite=Lax` (ADR-0018), que os navegadores atuais respeitam;
  - nos grupos, as horas em busca são a soma dos valores por pessoa, já arredondados a 2 casas
    (uma diferença de, no máximo, alguns segundos por pessoa);
  - a média do painel considera só os dias úteis; a produção num fim de semana entra no total,
    mas não aumenta o número de dias.

## Referências

- `backend/services/acompanhamento.py` (os números), `telas.py` (a apresentação) e
  `acompanhamento_service.py`; `backend/controllers/acompanhamento_controller.py` e
  `importacao_controller.py`; `backend/routes/acompanhamento_routes.py`;
  `frontend/paginas/painel.html`, `operadores.html`, `comparar.html` e `importar.html`.
- Testes: `tests/unitarios/test_acompanhamento.py` e `tests/rotas/test_acompanhamento_rotas.py`.
- Material do desafio ("O desafio"); ADRs 0015 a 0019.
