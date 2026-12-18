from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class TransacaoCreate(BaseModel):
    """Schema de escrita (POST e PUT). Validações centralizadas aqui;
    as mensagens em português são montadas em app/main.py (MENSAGENS)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    data: date
    descricao: str = Field(min_length=1)
    valor: Decimal = Field(gt=0, decimal_places=2)
    tipo: Literal["entrada", "saida"]
    categoria_id: int | None = None


class Transacao(TransacaoCreate):
    id: int

    @field_serializer("valor")
    def _serializa_valor(self, v: Decimal) -> float:
        return round(float(v), 2)


class CategoriaCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    nome: str = Field(min_length=1)


class Categoria(CategoriaCreate):
    id: int


class Saldo(BaseModel):
    entradas: float
    saidas: float
    saldo: float


class CategoriaTotal(BaseModel):
    categoria: str
    total: float


class Resumo(Saldo):
    mes: str
    por_categoria: list[CategoriaTotal]
