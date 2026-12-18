"""
Pacote de modelos (tabelas). Cada modelo é importado aqui para que o Alembic
o encontre ao gerar migrations (ver database/migrations/env.py).
"""
from backend.models.ausencia import Ausencia  # noqa: F401
from backend.models.base import Base  # noqa: F401
from backend.models.colaborador import Colaborador  # noqa: F401
from backend.models.ficha import Ficha  # noqa: F401
from backend.models.importacao import Importacao  # noqa: F401
from backend.models.lancamento import Lancamento  # noqa: F401
from backend.models.ocorrencia import Ocorrencia  # noqa: F401
from backend.models.planilha_online import PlanilhaOnline  # noqa: F401
from backend.models.registro_manual import RegistroManual  # noqa: F401
from backend.models.tipo_atividade import TipoAtividade  # noqa: F401
from backend.models.usuario import Usuario  # noqa: F401
