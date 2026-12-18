"""
parametros.py: parâmetros das regras de negócio, em um único lugar.

Por que existe: o desafio exige que a solução funcione com qualquer base que siga
o dicionário, "sem valores fixos no código ou nas fórmulas". Os valores abaixo NÃO
são dados da base (nomes, fichas, datas): são definições do próprio dicionário de
dados ou premissas documentadas. Se a regra mudar, muda-se aqui, e não no código.
"""
from pathlib import Path

# --- Códigos das etapas do fluxo (dicionário, seção 3) ---
DIS = "DIS"  # Distribuição: chefe -> equipe
RED = "RED"  # Redistribuição: líder -> buscador
REC = "REC"  # Recebimento e conferência
DEV = "DEV"  # Devolução da ficha não encontrada
ENC = "ENC"  # Encaminhamento ao chefe
COM = "COM"  # Comunicado ao solicitante
PER = "PER"  # Não localizado

ETAPAS_DE_BUSCA = {RED, REC, DEV}  # etapas que têm buscador (dicionário: id_buscador)
ETAPAS_UNICAS_DA_FICHA = {DIS, ENC, COM, PER}  # ocorrem uma vez por ficha (fluxo; ADR-0014, P2)

# --- Valores definidos no dicionário ---
CONFORME = "conforme"
DIVERGENTE = "divergente"
PRIORIDADE_URGENTE = "URGENTE"   # prioridade: "URGENTE ou NORMAL" (dicionário, campo prioridade)
PRIORIDADE_NORMAL = "NORMAL"
FUNCAO_LIDER = "Líder de equipe"
FUNCAO_BUSCADOR = "Buscador"

# --- Regras do dicionário transformadas em parâmetro ---
TENTATIVAS_PARA_PER = 5          # fluxo, item 7: PER após 5 dias de tentativa
MINUTOS_RED_APOS_ENTRADA = 30    # tipos_atividade: RED "30 min após a entrada do buscador"
MINUTOS_DEV_ANTES_DO_FIM = 30    # tipos_atividade: DEV "30 min antes do fim do horário"
DIAS_UTEIS = frozenset({0, 1, 2, 3, 4})  # regra 1: trabalho de segunda (0) a sexta (4)
MINUTOS_DE_ALMOCO = 60           # regra 1 e campo inicio_almoco: "1 hora de almoço"

# --- Ações possíveis numa ocorrência de tratamento (ADR-0011 e ADR-0012) ---
# Usadas pelo tratamento e por uma restrição CHECK no banco: uma ação fora desta
# lista é recusada pelo próprio banco.
ACOES_DE_OCORRENCIA = ("corrigido", "descartado", "imputado", "inferido", "sinalizado", "cobertura", "inserido")

# --- Premissas nossas (documentadas em docs/regras-de-negocio.md) ---
# Quando o período não é informado na importação, ele é inferido: entram as semanas
# (segunda a domingo) que concentram pelo menos esta fração dos lançamentos.
FRACAO_MINIMA_DA_SEMANA = 0.05

# Pergunta 4 (ADR-0015): ações que registram uma situação VÁLIDA, e não um problema
# de qualidade. A cobertura (RN-017) é o chefe registrando no lugar de um líder
# ausente, como prevê a regra 4 do dicionário.
ACOES_SEM_PROBLEMA = frozenset({"cobertura"})

# Pergunta 3 (ADR-0016 e ADR-0017): regra de disparidade.
# Razão = encontradas ÷ esperadas pela taxa dos COLEGAS em cada área; 1,00 é exatamente o padrão.
# A pessoa é sinalizada quando a razão fica a esta distância de 1,00 ou mais, nos dois
# sentidos: abaixo do padrão com razão <= 0,60; acima do padrão com razão >= 1,40.
LIMITE_DE_DISPARIDADE = 0.40
# Abaixo destes mínimos aparece "não há dados suficientes", e não um alerta (ADR-0017):
MINIMO_DE_TENTATIVAS_DA_PESSOA = 10  # tentativas da pessoa no período, nas áreas consideradas
MINIMO_DE_TENTATIVAS_DA_AREA = 10    # tentativas dos colegas numa área, para a taxa deles valer
MINIMO_DE_PESSOAS = 3                # pessoas do grupo com tentativas suficientes
# --- Controle de acesso (ADR-0018) ---
# Não vêm da base: são as regras de segurança decididas na ADR-0018.
PERFIL_GESTOR = "gestor"      # vê tudo, inclusive a pergunta 3 e o tipo das ausências
PERFIL_CONSULTA = "consulta"  # vê os indicadores operacionais (perguntas 1, 2 e 4 a 8)
PERFIS = (PERFIL_GESTOR, PERFIL_CONSULTA)  # também usados por uma restrição CHECK no banco
TAMANHO_MINIMO_DA_SENHA = 8    # e pelo menos uma letra e um número
TAMANHO_MAXIMO_DA_SENHA = 128  # uma senha gigante tornaria o cálculo do hash lento de propósito
TENTATIVAS_ANTES_DO_BLOQUEIO = 5  # senhas erradas seguidas
MINUTOS_DE_BLOQUEIO = 15
MINUTOS_DE_INATIVIDADE = 30    # depois disso, a sessão expira e é preciso entrar de novo

# Importação pela tela (ADR-0020). A base fornecida tem menos de 100 KB.
TAMANHO_MAXIMO_DO_ENVIO_MB = 5  # os 4 arquivos juntos; acima disso, o envio é recusado

# Bases (ADR-0024). Esta pasta é a base padrão do sistema: é a que o comando
# `python -m database.seeds.importar` carrega quando não recebe --pasta. Cada subpasta dela
# com os 4 CSVs é outra base, que o Gestor pode escolher na tela Bases.
PASTA_DAS_BASES = Path(__file__).resolve().parents[2] / "database" / "dados"

# Registros adicionados na tela (ADR-0026). A folga semanal não entra em nenhum cálculo: o
# formulário oferece os dias da semana escritos como na base ("terça", "nenhuma").
FOLGAS_SEMANAIS = ("nenhuma", "segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
TAMANHO_MAXIMO_DA_OBSERVACAO = 200

# Planilha online (ADR-0026): o Google Planilhas, lido pelo link de compartilhamento.
SEGUNDOS_ENTRE_VERIFICACOES = 30   # com uma tela aberta, o sistema confere a planilha neste intervalo
SEGUNDOS_PARA_BAIXAR_A_PLANILHA = 20
TAMANHO_MAXIMO_DA_PLANILHA_MB = 10
