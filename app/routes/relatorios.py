from fastapi import APIRouter, Query

from app import repository
from app.models import Resumo, Saldo

router = APIRouter(tags=["relatorios"])


@router.get("/saldo", response_model=Saldo)
def obter_saldo():
    return repository.saldo()


@router.get("/resumo", response_model=Resumo)
def obter_resumo(mes: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")):
    totais = repository.saldo(mes)
    return Resumo(
        mes=mes,
        **totais.model_dump(),
        por_categoria=repository.gastos_por_categoria(mes),
    )
