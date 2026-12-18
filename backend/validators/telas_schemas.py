"""
telas_schemas.py: o formato válido dos campos das telas de acompanhamento e da importação
(ADR-0006, ADR-0020 e ADR-0021).

Como nos filtros dos relatórios, aqui se confere só o FORMATO (datas aaaa-mm-dd, textos de
tamanho razoável). Se o valor faz sentido para a base, quem decide é o service.
"""
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ROTULOS = {
    "inicio": "Data inicial", "fim": "Data final", "pessoa": "Operador",
    "situacao": "Situação", "busca": "Número da ficha", "dia": "Dia",
    "grupo": "O que foi feito", "regra": "Regra", "procura": "Ficha ou linha",
}


class _Entrada(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    @field_validator("*", mode="before")
    @classmethod
    def vazio_e_sem_filtro(cls, valor):
        if isinstance(valor, str) and not valor.strip():
            return None
        return valor


class PeriodoEntrada(_Entrada):
    """Acompanhar produtividade: o período (em branco, a base inteira)."""
    inicio: date | None = None
    fim: date | None = None


class OperadoresEntrada(PeriodoEntrada):
    pessoa: str | None = Field(default=None, max_length=50)


class FichasEntrada(_Entrada):
    """Fichas: a aba, o número e o dia (em branco, o fim da base; ADR-0023)."""
    situacao: str | None = Field(default=None, max_length=20)
    busca: str | None = Field(default=None, max_length=30)
    dia: date | None = None


class QualidadeEntrada(_Entrada):
    """Qualidade dos dados (ADR-0024): a aba (o que foi feito), a regra e a ficha ou linha procurada."""
    grupo: str | None = Field(default=None, max_length=20)
    regra: str | None = Field(default=None, pattern=r"^RN-\d{3}$")
    procura: str | None = Field(default=None, max_length=30)


class ImportacaoEntrada(_Entrada):
    """O período da importação é opcional: sem ele, é inferido dos dados (como no comando)."""
    inicio: date | None = None
    fim: date | None = None

    @model_validator(mode="after")
    def periodo_completo(self):
        if (self.inicio is None) != (self.fim is None):
            raise ValueError("Informe o início e o fim do período, ou deixe os dois em branco.")
        if self.inicio and self.fim and self.inicio > self.fim:
            raise ValueError("A data inicial é posterior à final.")
        return self
