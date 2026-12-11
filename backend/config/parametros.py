

# --- Códigos das etapas do fluxo (dicionário, seção 3) ---
DIS = "DIS"  # Distribuição: chefe -> equipe
RED = "RED"  # Redistribuição: líder -> buscador
REC = "REC"  # Recebimento e conferência
DEV = "DEV"  # Devolução da ficha não encontrada
ENC = "ENC"  # Encaminhamento ao chefe
COM = "COM"  # Comunicado ao solicitante
PER = "PER"  # Não localizado

ETAPAS_DE_BUSCA = {RED, REC, DEV}  # etapas que têm buscador (dicionário: id_buscador)

# --- Valores definidos no dicionário ---
CONFORME = "conforme"
DIVERGENTE = "divergente"
FUNCAO_LIDER = "Líder de equipe"

# --- Regras do dicionário transformadas em parâmetro ---
TENTATIVAS_PARA_PER = 5          # fluxo, item 7: PER após 5 dias de tentativa
MINUTOS_RED_APOS_ENTRADA = 30    # tipos_atividade: RED "30 min após a entrada do buscador"
MINUTOS_DEV_ANTES_DO_FIM = 30    # tipos_atividade: DEV "30 min antes do fim do horário"

# --- Premissa nossa (documentada em docs/regras-de-negocio.md) ---
# Quando o período não é informado na importação, ele é inferido: entram as semanas
# (segunda a domingo) que concentram pelo menos esta fração dos lançamentos.
FRACAO_MINIMA_DA_SEMANA = 0.05