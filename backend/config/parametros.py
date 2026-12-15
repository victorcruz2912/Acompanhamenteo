"""
parametros.py: parâmetros das regras de negócio, em um único lugar.

Por que existe: o desafio exige que a solução funcione com qualquer base que siga
o dicionário, "sem valores fixos no código ou nas fórmulas". Os valores abaixo NÃO
são dados da base (nomes, fichas, datas): são definições do próprio dicionário de
dados ou premissas documentadas. Se a regra mudar, muda-se aqui, e não no código.
"""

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
FUNCAO_LIDER = "Líder de equipe"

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