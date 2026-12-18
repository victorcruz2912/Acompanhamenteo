"""
filtros_schemas.py: o formato válido dos filtros dos relatórios (ADR-0006 e ADR-0019).

Os filtros chegam pela URL (ex.: /relatorios/?inicio=2026-03-02&equipe=Equipe+1&secao=producao),
sempre como texto; "secao" se repete, uma vez por assunto marcado. Aqui se confere só o
FORMATO: datas no padrão aaaa-mm-dd (o que o campo de data do navegador envia) e textos de
tamanho razoável. Campo vazio = sem filtro.
Se o valor faz sentido para a base (período dentro da base, equipe que existe...), quem
decide é o service.
"""
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ROTULOS = {
    "inicio": "Data inicial", "fim": "Data final", "atividade": "Tipo de atividade", "equipe": "Equipe",
    "pessoa": "Pessoa", "secao": "Assuntos",
}
MAXIMO_DE_SECOES = 20


class FiltrosEntrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    inicio: date | None = None
    fim: date | None = None
    atividade: str | None = Field(default=None, max_length=30)
    equipe: str | None = Field(default=None, max_length=100)
    pessoa: str | None = Field(default=None, max_length=50)
    secao: list[Annotated[str, StringConstraints(max_length=30)]] = Field(default_factory=list,
                                                                          max_length=MAXIMO_DE_SECOES)

    @field_validator("*", mode="before")
    @classmethod
    def vazio_e_sem_filtro(cls, valor):
        if isinstance(valor, str) and not valor.strip():
            return None
        return valor
