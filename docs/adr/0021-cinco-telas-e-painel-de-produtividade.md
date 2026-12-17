# ADR-0021: Reorganizar a interface em cinco telas, com o painel de produtividade como página inicial

- **Status:** aceita. O cartão "Tempo até encontrar" (D2) foi **substituído pela
  [ADR-0022](0022-sino-de-alertas-e-cartao-de-buscas.md)**: virou "Buscas até encontrar", sem o
  tempo médio, que continua no relatório. A mesma ADR acrescentou o sino de alertas no topo.
- **Data:** 2026-12-16
- **Decisores:** candidato(a) responsável pelo protótipo

## Contexto e problema

As telas da [ADR-0020](0020-telas-de-acompanhamento.md) funcionavam, mas, ao usá-las, o Victor
achou difícil ler os números: muitos cartões, números repetidos em vários lugares e casas
decimais demais ("0,7813 por hora disponível"). Ele pediu uma reorganização:
- **exatamente cinco itens no menu**, nesta ordem: Acompanhar produtividade, Operadores, Fichas,
  Importar dados e Relatório;
- a tela principal com painéis que **uma pessoa leiga entenda**, no padrão visual de uma imagem de
  referência (cartões claros, um cartão azul de destaque, gráficos simples);
- em Operadores, **só os nomes**; ao escolher um, os dados daquela pessoa;
- uma tela nova, **Fichas**, para ver rapidamente quais fichas foram encontradas, quais não, quando
  e por quem;
- Importar dados e Relatório mantidos como estão, só com o visual novo;
- números simplificados, sem dados fictícios, e sem perder cálculos ou funcionalidades.

**Como organizar as telas e mostrar os números para que a chefia entenda de relance, sem perder
os cálculos já testados?**

## Fatores de decisão

- **Leitura rápida:** poucas peças por tela, títulos curtos, números sem casas desnecessárias.
- **Nenhum cálculo novo sem necessidade:** as telas reaproveitam os indicadores testados
  (ADRs 0010 e 0015 a 0017) e as regras das fichas.
- **Só dados reais** da base importada; **nenhum valor da base no código**.
- **Acessibilidade** (WCAG 2.1 AA) e a política de conteúdo da ADR-0018 (sem script nem estilo
  dentro do HTML).
- **Os alertas apoiam a liderança e não julgam ninguém** (ADR-0016).
- **Prazo:** 18/12 às 14h.

## Opções consideradas (página inicial)

1. Manter o painel do dia da ADR-0020 (abre no último dia, com muitos cartões).
2. **Um painel do período com cinco cartões**, cada um respondendo a uma pergunta da chefia.
3. Só o gerador de relatório (ADR-0019) como página inicial.

## Decisões

### D1. Cinco telas, nesta ordem no menu

| Tela | Endereço | Para quê | Quem |
|---|---|---|---|
| Acompanhar produtividade (página inicial) | `/produtividade` | O painel do período: produção, pendências, tempo, áreas e pessoas | Gestor e Consulta |
| Operadores | `/operadores` | A lista de nomes; ao escolher um, a produção da pessoa | Gestor e Consulta |
| Fichas | `/fichas` | Cada ficha: situação, quando foi encontrada e por quem | Gestor e Consulta |
| Importar dados | `/importar` | Igual à ADR-0020, D5 (validações, erros e mensagens mantidos) | Só o Gestor |
| Relatório | `/relatorios/` | O gerador de relatório da ADR-0019, com todas as funções | Gestor e Consulta |

`/` leva a `/produtividade`. Os endereços `/painel` e `/comparar` deixam de existir. O que cada um
oferecia continua disponível em outro lugar (ver as consequências).

### D2. Acompanhar produtividade: cinco cartões, cada um responde a uma pergunta

O período vem de atalhos: **Período todo** (o padrão), **Última semana** e **Último dia** (o
último dia com lançamento válido). Há também **Outras datas**, um calendário limitado ao período
da base. Escolhemos a opção 2: com o período todo, a página inicial já mostra o quadro geral. O
"último dia" da ADR-0020 virou um atalho.

| Cartão | Pergunta da chefia | O que mostra | Origem |
|---|---|---|---|
| Fichas encontradas | Quanto a equipe produziu? | Total do período; colunas por dia; melhor dia, média por dia útil e última semana × anterior | Pergunta 8 (atendidas) |
| Ainda em busca (cartão azul) | Onde há pendências? | Fichas em aberto no fim do período, a mais antiga, as não localizadas e as urgentes ainda em busca; uma linha com as fichas em busca em cada dia | Pergunta 8 e ADR-0010 |
| Tempo até encontrar | Quanto demora? | Tempo médio entre o início da busca e o REC conforme; em qual busca as fichas foram encontradas (1ª a 5ª ou depois) | ADR-0010; regra 5 |
| Por área | Onde é mais difícil? | % das buscas que encontraram a ficha em cada área, e as fichas em busca em cada área | As buscas da regra 5, de todas as pessoas (ver D3) |
| Buscas por pessoa | Quem está buscando e quanto encontra? | Uma barra por pessoa (encontrou / não encontrou), por equipe, com as buscas por dia disponível. Também: quem não buscou, os dias sem registro, o % da jornada em busca e, só para o Gestor, quem está fora do padrão dos colegas, com o link para o cálculo | Perguntas 1, 3, 5 e 7 |

### D3. Termos e contas das telas (sem cálculo novo)

- **Busca** = a tentativa da pergunta 3 (regra 5): uma ficha buscada por uma pessoa num dia,
  encerrada por REC ou DEV (`disparidade.tentativas`). **Encontrou a ficha**: a busca terminou
  em REC conforme. A busca sem buscador identificado (RN-019) existe, mas fica fora das barras
  das pessoas, e uma nota avisa quantas foram.
- **Buscas por dia disponível** = buscas ÷ dias disponíveis da pessoa (dia útil, já na equipe,
  sem ausência).
- **Em qual busca foi encontrada** = os dias de busca da ficha (regra 5: dias com RED, REC ou
  DEV). A última faixa junta 5 ou mais (`TENTATIVAS_PARA_PER`).
- **Por área** conta as buscas de **todas** as pessoas. A taxa da área da pergunta 3, no
  relatório, conta só os buscadores, que são o grupo comparado (ADR-0017). Por isso, na base
  fornecida, o painel mostra 73% e 25%, e o relatório, 71,9% e 23,0%. A diferença são as 13
  buscas feitas por líderes.
- **Área de uma ficha em busca** = a área do lançamento válido mais recente dela (onde foi
  buscada por último).
- **Etapas registradas** = lançamentos em que a pessoa é a responsável (o crédito de responsável
  da ADR-0015). É o número principal de quem não busca (chefe, líderes sem buscas no período).
- **Dias de contexto:** quando o período tem menos de 5 dias úteis (`MINIMO_DE_DIAS_NO_GRAFICO`),
  os gráficos por dia mostram antes os dias úteis anteriores, mais claros, só para comparar.
  Esses dias não entram nos números do período, e uma nota avisa.

### D4. Números simplificados nas telas

O relatório e o CSV continuam com as casas completas (ADR-0019). Nas telas:
- contagens inteiras ("1.234");
- percentuais sem casas, calculados das contagens ("43 de 59" → "73%");
- médias com no máximo 1 casa e sem ",0" ("2,4"; "3");
- durações por extenso, com a precisão que importa em cada faixa: "45 min", "7 h 35 min"
  (menos de 10 h), "31 h" (menos de 48 h) e "2 dias e 7 h";
- arredondamento escolar (o 5 sobe), feito uma vez só, no fim (`formatacao.py`).

### D5. Operadores: só os nomes, e depois uma pessoa

A lista mostra **só os nomes**, em ordem alfabética, com as iniciais. Ao escolher uma pessoa:
- número principal: fichas encontradas em N buscas, com as buscas por dia disponível;
- gráfico das buscas por dia (encontrou / não encontrou);
- dias disponíveis (com as ausências), % da jornada em busca e dias sem registro;
- para quem só registra etapas (o chefe, por exemplo), as etapas registradas por dia;
- só para o Gestor: o cartão "Comparado com os colegas", com a situação, o motivo, o aviso da
  ADR-0016 e o link para o cálculo no relatório;
- o link "Relatório completo desta pessoa" (o gerador, filtrado pela pessoa).

### D6. Fichas: situação, quando e quem

Uma linha por ficha, com a situação **no fim do período importado** (as regras de `fichas.py`):
- o número da ficha, com a marca "Urgente" quando é o caso;
- **Encontrada** (tem REC conforme) ou **Não encontrada**, com o detalhe "ainda em busca" ou
  "dada como não localizada" (PER);
- **quando foi encontrada:** a data e a hora do REC conforme. Se o REC não tem hora (RN-020), a
  tela escreve "hora não registrada" em vez de inventar uma hora;
- **quem encontrou:** o buscador creditado nesse REC (RN-019), com o link para a pessoa. Se ele
  não foi identificado, a tela escreve "não identificado".

Há abas (Todas, Encontradas e Não encontradas), com a contagem de cada uma, e uma busca por parte
do número, sem diferença entre maiúsculas e minúsculas. As contagens das abas consideram o número
buscado.

### D7. Identidade visual e acessibilidade

- Tema claro, no padrão da imagem de referência: cartões brancos com cantos arredondados, um
  cartão azul de destaque, e azul e laranja nas duas séries dos gráficos (sempre nesta ordem).
- Fonte **Poppins** nos títulos e números (licença OFL, servida pela própria aplicação, sem
  depender da internet); o texto corrido usa a fonte do sistema.
- **Tema escuro** e **tamanho da letra** escolhidos pela pessoa e guardados no navegador
  (`localStorage`). A tela de entrada abre no tema escuro.
- Gráficos em **SVG desenhados pelo servidor** (`graficos.py`, sem biblioteca), cada um com a
  tabela "Ver os números" e uma dica com os valores ao passar o mouse.
- Contraste conferido (WCAG AA) nos dois temas; nada só pela cor: os selos têm ícone e texto.
- Responsivo: uma coluna no celular, e a tabela de fichas vira cartões.

### D8. Permissões

Sem a permissão de ver a disparidade (o perfil Consulta), a comparação com os colegas **não é
calculada nem mostrada** em nenhuma das telas (ADR-0018).

## Prós e contras das opções

### Opção 1: painel do dia (ADR-0020)

- ✅ Segue o "dia a dia" do desafio ao pé da letra.
- ❌ Muitos cartões e números repetidos; no primeiro dia não há com o que comparar.

### Opção 2: painel do período com cinco cartões (escolhida)

- ✅ Cada cartão responde a uma pergunta; o dia a dia continua a um clique (atalho "Último dia",
  com os dias anteriores como contexto).
- ✅ Os mesmos cálculos do relatório: nenhum número novo para conferir.
- ❌ Quem quiser o detalhe completo precisa ir ao Relatório (há links em cada cartão).

### Opção 3: só o gerador de relatório

- ✅ Nada novo a construir.
- ❌ Exige escolher filtros antes de ver qualquer número; não é um painel.

## Consequências

- **Positivas:** a página inicial responde de relance às perguntas da chefia; a tela de fichas
  mostra o que foi pedido (situação, quando e quem); os números são os do relatório, só
  arredondados para leitura; nenhuma tabela, regra ou migração do banco mudou.
- **Negativas e limitações** (a registrar em `docs/limitacoes-e-melhorias.md` na Meta 08):
  - a comparação livre de dois períodos quaisquer, e de equipes e funções, da tela Comparar
    (ADR-0020, D4) saiu da interface. A comparação continua no cálculo
    (`IndicadoresService.comparacao`, Meta 04) e, nas telas, como "Última semana × anterior" (no
    painel) e "Evolução semana a semana" (no relatório). As equipes aparecem lado a lado em
    "Buscas por pessoa";
  - a situação das fichas é sempre a do fim do período importado (a tela Fichas não tem filtro
    de período);
  - a fonte Poppins usada tem só os caracteres latinos (os símbolos raros caem na fonte do
    sistema).
- **Como cumprir:** um número novo numa tela precisa vir de um cálculo já testado. Se não vier,
  ele exige uma ADR. Os textos das telas ficam em `telas.py`, e os números simplificados, em
  `formatacao.py`.

## Referências

- `backend/services/acompanhamento.py` (os números), `consulta_de_fichas.py` (as fichas),
  `telas.py` (a apresentação), `graficos.py` (o desenho), `formatacao.py` (os números
  simplificados) e `acompanhamento_service.py`; `backend/controllers/acompanhamento_controller.py`;
  `backend/routes/acompanhamento_routes.py`; `frontend/paginas/produtividade.html`,
  `operadores.html`, `fichas.html`, `importar.html`, `base.html`, `_macros.html` e `_icones.html`;
  `frontend/css/estilo.css`; `frontend/javascript/interface.js` e `preferencias.js`.
- Testes: `tests/unitarios/test_acompanhamento.py`, `test_acompanhamento_service.py`,
  `test_consulta_de_fichas.py`, `test_telas.py`, `test_graficos.py` e `test_formatacao.py`;
  `tests/rotas/test_acompanhamento_rotas.py`.
- ADRs 0010, 0015 a 0020.
