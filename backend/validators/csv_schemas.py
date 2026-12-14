"""
csv_schemas.py: o formato válido de cada linha dos 4 CSVs (ADR-0006).

Há duas estratégias diferentes, de propósito:

- Tabelas de APOIO (colaboradores, tipos de atividade, ausências): validação de tipos
  CAMPO A CAMPO (ADR-0014, P3). Só os campos ESSENCIAIS (o identificador) são
  obrigatórios: sem eles, a linha é ignorada. Um campo não essencial inválido fica
  vazio (None), com aviso, e a linha continua valendo. Quem faz essa triagem é
  services/leitura_csv.py, usando ESSENCIAIS e CONJUNTOS abaixo.

- PRODUÇÃO: todos os campos chegam como TEXTO. Aqui o Pydantic só garante que a
  linha tem as colunas do dicionário. Converter e julgar cada campo é trabalho das
  regras de tratamento (ADR-0011).
"""
from datetime import date, time
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class _Base(BaseModel):
    # Remove espaços no início e no fim de todos os textos.
    model_config = ConfigDict(str_strip_whitespace=True)

    ESSENCIAIS: ClassVar[set[str]] = set()  # sem eles, a linha é ignorada
    CONJUNTOS: ClassVar[list[set[str]]] = []  # campos que só valem juntos


class ColaboradorEntrada(_Base):
    ESSENCIAIS: ClassVar[set[str]] = {"id_colaborador"}
    CONJUNTOS: ClassVar[list[set[str]]] = [{"horario_inicio", "horario_fim", "inicio_almoco"}]

    id_colaborador: str = Field(min_length=1)
    nome: str | None = None
    funcao: str | None = Field(default=None, min_length=1)
    equipe: str | None = Field(default=None, min_length=1)
    horario_inicio: time | None = None
    horario_fim: time | None = None
    inicio_almoco: time | None = None
    jornada_diaria_h: int | None = Field(default=None, ge=1, le=24)
    folga_semanal: str | None = None
    data_inicio: date | None = None

    @field_validator("id_colaborador")
    @classmethod
    def _maiusculo(cls, valor: str) -> str:
        return valor.upper()

    @model_validator(mode="after")
    def _expediente_coerente(self):
        """
        O expediente é um conjunto: ou os três horários existem e fazem sentido juntos,
        ou nenhum é usado. Mesmas condições da restrição do banco (models/colaborador.py).
        """
        horarios = (self.horario_inicio, self.horario_fim, self.inicio_almoco)
        if all(h is None for h in horarios):
            return self
        if any(h is None for h in horarios):
            raise ValueError("expediente incompleto")
        if not self.horario_inicio < self.horario_fim:
            raise ValueError("horario_inicio deve ser anterior a horario_fim")
        if not self.horario_inicio <= self.inicio_almoco < self.horario_fim:
            raise ValueError("inicio_almoco deve estar dentro do expediente")
        return self


class TipoAtividadeEntrada(_Base):
    ESSENCIAIS: ClassVar[set[str]] = {"codigo"}

    codigo: str = Field(pattern=r"^[A-Z]{3}$")  # dicionário: "texto (3 letras)"
    descricao: str | None = None
    responsavel: str | None = Field(default=None, min_length=1)
    momento_do_registro: str | None = None
    ordem_etapa: int | None = None

    @field_validator("codigo", mode="before")  # "before": padroniza ANTES de conferir o formato
    @classmethod
    def _maiusculo(cls, valor):
        return valor.strip().upper() if isinstance(valor, str) else valor


class AusenciaEntrada(_Base):
    ESSENCIAIS: ClassVar[set[str]] = {"id_colaborador", "data"}

    id_colaborador: str = Field(min_length=1)
    data: date
    tipo: str | None = Field(default=None, min_length=1)

    @field_validator("id_colaborador")
    @classmethod
    def _maiusculo(cls, valor: str) -> str:
        return valor.upper()


class LancamentoEntrada(BaseModel):
    """Uma linha de producao.csv, sem interpretação: os campos ficam como vieram."""

    linha: int  # número da linha no arquivo (cabeçalho = 1), para rastreabilidade
    id_lancamento: str
    data: str
    hora: str
    id_ficha: str
    prioridade: str
    codigo_atividade: str
    id_responsavel: str
    id_buscador: str
    area: str
    resultado_conferencia: str
    observacao: str

    def valores_originais(self) -> dict[str, str]:
        """A linha como veio no arquivo (sem o número da linha)."""
        return self.model_dump(exclude={"linha"})


COLUNAS = {
    "colaboradores.csv": list(ColaboradorEntrada.model_fields),
    "tipos_atividade.csv": list(TipoAtividadeEntrada.model_fields),
    "ausencias.csv": list(AusenciaEntrada.model_fields),
    "producao.csv": [c for c in LancamentoEntrada.model_fields if c != "linha"],
}