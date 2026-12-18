from fastapi import APIRouter, HTTPException, Response

from app import repository
from app.models import Transacao, TransacaoCreate

router = APIRouter(prefix="/transacoes", tags=["transacoes"])

NAO_ENCONTRADA = "Transação não encontrada"
CATEGORIA_INEXISTENTE = "A categoria informada não existe"


def _validar_categoria(dados: TransacaoCreate) -> None:
    if dados.categoria_id is not None and not repository.categoria_existe(dados.categoria_id):
        raise HTTPException(status_code=422, detail=CATEGORIA_INEXISTENTE)


@router.post("", status_code=201, response_model=Transacao)
def criar_transacao(dados: TransacaoCreate):
    _validar_categoria(dados)
    return repository.criar(dados)


@router.get("", response_model=list[Transacao])
def listar_transacoes(categoria: str | None = None):
    return repository.listar(categoria)


@router.put("/{id}", response_model=Transacao)
def atualizar_transacao(id: int, dados: TransacaoCreate):
    _validar_categoria(dados)
    transacao = repository.atualizar(id, dados)
    if transacao is None:
        raise HTTPException(status_code=404, detail=NAO_ENCONTRADA)
    return transacao


@router.delete("/{id}", status_code=204)
def excluir_transacao(id: int):
    if not repository.excluir(id):
        raise HTTPException(status_code=404, detail=NAO_ENCONTRADA)
    return Response(status_code=204)
