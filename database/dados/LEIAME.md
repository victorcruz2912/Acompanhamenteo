# Base fornecida

A base enviada com o desafio: os 4 arquivos CSV desta pasta, no formato do dicionário de dados
(dicionario_de_dados.docx).

É a base padrão do sistema: a que o comando `python -m database.seeds.importar` carrega quando
não recebe `--pasta`.

Esta pasta é o parâmetro `PASTA_DAS_BASES` (`backend/config/parametros.py`). Cada subpasta dela
com os 4 arquivos é outra base, que o Gestor pode escolher na tela **Bases**. A base de teste fica
em [base-de-teste](base-de-teste/LEIAME.md).

Para usar outra base sem mexer nestes arquivos: crie uma subpasta com os 4 CSVs (e, se quiser, um
LEIAME.md com o título e uma frase de descrição, como este) ou envie os arquivos pela tela Bases.
