from fastapi import APIRouter

from app import repository
from app.models import Transacao, TransacaoCreate

router = APIRouter(prefix="/transacoes", tags=["transacoes"])


@router.post("", status_code=201, response_model=Transacao)
def criar_transacao(dados: TransacaoCreate):
    return repository.criar(dados)


@router.get("", response_model=list[Transacao])
def listar_transacoes():
    return repository.listar()
