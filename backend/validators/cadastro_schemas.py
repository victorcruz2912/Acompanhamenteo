"""
cadastro_schemas.py: o formato dos formulários "Adicionar colaborador" e "Adicionar ficha" (ADR-0026).

Na tela, o formulário é mais exigente que a leitura da planilha: quem digita pode corrigir na hora,
então um campo obrigatório vazio ou fora do formato é recusado com uma mensagem (na planilha, o campo
ficaria vazio, com aviso). As regras de cada campo vêm do dicionário de dados:
- toda etapa tem área; só as etapas de busca (RED, REC e DEV) têm buscador;
- só o recebimento (REC) tem o resultado da conferência (conforme ou divergente).
O que depende da base (a pessoa existe? a data está no período?) é conferido no service
(registros_manuais.py), e o resto (pessoa ausente no dia, horário fora do expediente...) continua
sendo julgado pelas regras de tratamento, como qualquer linha da planilha.
"""
from datetime import date, time

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from backend.config import parametros as P

CODIGO = r"^[A-Za-z0-9_-]+$"   # códigos de pessoa e de ficha: letras, números, - e _


class ColaboradorNovo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    id_colaborador: str = Field(min_length=1, max_length=20, pattern=CODIGO)
    nome: str = Field(min_length=2, max_length=100)
    funcao: str = Field(min_length=1, max_length=60)
    equipe: str = Field(min_length=1, max_length=60)
    horario_inicio: time
    horario_fim: time
    inicio_almoco: time
    jornada_diaria_h: int = Field(ge=1, le=24)
    folga_semanal: str
    data_inicio: date

    @field_validator("id_colaborador")
    @classmethod
    def _maiusculo(cls, valor: str) -> str:
        return valor.upper()

    @field_validator("folga_semanal")
    @classmethod
    def _folga(cls, valor: str) -> str:
        if valor not in P.FOLGAS_SEMANAIS:
            raise ValueError("Escolha a folga semanal na lista.")
        return valor

    @model_validator(mode="after")
    def _expediente(self):
        """As mesmas condições da leitura do CSV e da restrição do banco (models/colaborador.py)."""
        if not self.horario_inicio < self.horario_fim:
            raise ValueError("O horário de entrada precisa ser antes do horário de saída.")
        if not self.horario_inicio <= self.inicio_almoco < self.horario_fim:
            raise ValueError("O início do almoço precisa estar dentro do expediente.")
        return self


class LancamentoNovo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    data: date
    hora: time
    id_ficha: str = Field(min_length=1, max_length=30, pattern=CODIGO)
    prioridade: str
    codigo_atividade: str = Field(pattern=r"^[A-Za-z]{3}$")
    id_responsavel: str = Field(min_length=1, max_length=20, pattern=CODIGO)
    id_buscador: str = Field(default="", max_length=20)
    area: str = Field(min_length=1, max_length=60)
    resultado_conferencia: str = ""
    observacao: str = Field(default="", max_length=P.TAMANHO_MAXIMO_DA_OBSERVACAO)

    @field_validator("id_ficha", "codigo_atividade", "id_responsavel", "id_buscador", "prioridade")
    @classmethod
    def _maiusculo(cls, valor: str) -> str:
        return valor.upper()

    @field_validator("prioridade")
    @classmethod
    def _prioridade(cls, valor: str) -> str:
        if valor not in (P.PRIORIDADE_NORMAL, P.PRIORIDADE_URGENTE):
            raise ValueError("Escolha a prioridade na lista.")
        return valor

    @field_validator("resultado_conferencia")
    @classmethod
    def _resultado(cls, valor: str) -> str:
        if valor not in ("", P.CONFORME, P.DIVERGENTE):
            raise ValueError("Escolha o resultado da conferência na lista.")
        return valor

    @model_validator(mode="after")
    def _campos_da_etapa(self):
        if self.codigo_atividade in P.ETAPAS_DE_BUSCA and not self.id_buscador:
            raise ValueError(f"A etapa {self.codigo_atividade} é uma etapa de busca: informe o buscador.")
        if self.codigo_atividade not in P.ETAPAS_DE_BUSCA and self.id_buscador:
            raise ValueError(f"A etapa {self.codigo_atividade} não tem buscador: deixe o campo em branco.")
        if self.codigo_atividade == P.REC and not self.resultado_conferencia:
            raise ValueError("No recebimento (REC), informe o resultado da conferência.")
        if self.codigo_atividade != P.REC and self.resultado_conferencia:
            raise ValueError("O resultado da conferência só vale para o recebimento (REC).")
        return self


def mensagens(erro: ValidationError, rotulos: dict[str, str]) -> list[str]:
    """As mensagens para a tela, em português: a do próprio validador ou "Confira o campo X"."""
    saida = []
    for e in erro.errors():
        campo = str(e["loc"][0]) if e["loc"] else ""
        if e["type"] == "value_error":
            texto = e["msg"].removeprefix("Value error, ")
        elif e["type"] == "missing" or e.get("input") in ("", None):
            texto = f"Preencha o campo \"{rotulos.get(campo, campo)}\"."
        else:
            texto = f"Confira o campo \"{rotulos.get(campo, campo)}\": o valor não está no formato esperado."
        if texto not in saida:
            saida.append(texto)
    return saida
