"""
usuario.py: tabela das pessoas que podem entrar no sistema (ADR-0018).

Não tem relação com a tabela colaborador: quem usa os relatórios são os chefes, e um
usuário não precisa ser alguém da base importada (a base é substituída a cada importação).

A senha NUNCA é gravada: só o hash dela (scrypt com sal, gerado em services/acesso.py).
Mesmo quem lê o banco não consegue descobrir a senha a partir do hash.

Campos do bloqueio por tentativas:
- falhas_seguidas: senhas erradas desde o último acerto (volta a 0 ao acertar ou ao bloquear);
- bloqueado_ate: até quando o usuário está bloqueado (vazio = não está). Com fuso horário.

Restrições CHECK:
- perfil_valido: o perfil precisa ser um dos previstos (parametros.PERFIS);
- falhas_nao_negativas: o contador nunca fica abaixo de zero.
"""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.config.parametros import PERFIS
from backend.models.base import Base

_PERFIS_SQL = ", ".join(f"'{perfil}'" for perfil in PERFIS)


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (
        CheckConstraint(f"perfil IN ({_PERFIS_SQL})", name="perfil_valido"),
        CheckConstraint("falhas_seguidas >= 0", name="falhas_nao_negativas"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    login: Mapped[str] = mapped_column(String, unique=True)
    perfil: Mapped[str] = mapped_column(String)
    senha_hash: Mapped[str] = mapped_column(String)
    falhas_seguidas: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    bloqueado_ate: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
