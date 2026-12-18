"""
planilha_online_repository.py: a planilha online conectada, no banco (ADR-0026).

O sistema tem no máximo uma planilha online (a linha de id 1 da tabela planilha_online).
em_uso(): a base em uso veio da planilha? Compara a impressão digital da última versão importada da
planilha com a da importação atual: se o Gestor escolheu outra base, deixa de estar em uso.
"""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.models import Importacao, PlanilhaOnline

ID_DA_PLANILHA = 1


class PlanilhaOnlineRepository:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def carregar(self) -> PlanilhaOnline | None:
        return self._sessao.get(PlanilhaOnline, ID_DA_PLANILHA)

    def arquivos_em_uso(self) -> dict[str, str] | None:
        """A impressão digital da base em uso (a importação atual), ou None sem base."""
        arquivos = self._sessao.scalars(select(Importacao.arquivos).order_by(Importacao.id.desc())).first()
        return dict(arquivos) if arquivos else None

    def em_uso(self) -> bool:
        planilha = self.carregar()
        if planilha is None or not planilha.arquivos:
            return False
        return dict(planilha.arquivos) == self.arquivos_em_uso()

    def conectar(self, id_planilha: str, login: str, agora) -> PlanilhaOnline:
        """Guarda a planilha (substitui a anterior, se houver)."""
        self.desconectar()
        planilha = PlanilhaOnline(id=ID_DA_PLANILHA, id_planilha=id_planilha, conectada_por=login, conectada_em=agora)
        self._sessao.add(planilha)
        self._sessao.flush()
        return planilha

    def desconectar(self) -> None:
        self._sessao.execute(delete(PlanilhaOnline))
        self._sessao.flush()

    def registrar(self, planilha: PlanilhaOnline, **campos) -> None:
        """Atualiza verificada_em, atualizada_em, arquivos e erro."""
        for campo, valor in campos.items():
            setattr(planilha, campo, valor)
        self._sessao.flush()
