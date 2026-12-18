from fastapi import APIRouter, HTTPException, Response

from app import repository
from app.models import Transacao, TransacaoCreate

router = APIRouter(prefix="/transacoes", tags=["transacoes"])

NAO_ENCONTRADA = "Transação não encontrada"


@router.post("", status_code=201, response_model=Transacao)
def criar_transacao(dados: TransacaoCreate):
    return repository.criar(dados)


@router.get("", response_model=list[Transacao])
def listar_transacoes():
    return repository.listar()


@router.put("/{id}", response_model=Transacao)
def atualizar_transacao(id: int, dados: TransacaoCreate):
    transacao = repository.atualizar(id, dados)
    if transacao is None:
        raise HTTPException(status_code=404, detail=NAO_ENCONTRADA)
    return transacao


@router.delete("/{id}", status_code=204)
def excluir_transacao(id: int):
    if not repository.excluir(id):
        raise HTTPException(status_code=404, detail=NAO_ENCONTRADA)
    return Response(status_code=204)
