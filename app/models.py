from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_serializer


class TransacaoCreate(BaseModel):
    data: date
    descricao: str = Field(min_length=1)
    valor: Decimal = Field(gt=0, decimal_places=2)
    tipo: Literal["entrada", "saida"]


class Transacao(TransacaoCreate):
    id: int

    @field_serializer("valor")
    def _serializa_valor(self, v: Decimal) -> float:
        return round(float(v), 2)
