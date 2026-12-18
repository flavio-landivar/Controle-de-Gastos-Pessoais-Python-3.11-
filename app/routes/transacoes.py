from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response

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


def filtros_transacoes(
    categoria: str | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    valor_min: Decimal | None = Query(None, ge=0),
    valor_max: Decimal | None = Query(None, ge=0),
) -> dict:
    """Filtros opcionais de listagem (aula 5), compartilhados por GET /transacoes
    e GET /export.csv para que ambos validem exatamente igual."""
    if categoria is not None and not categoria.strip():
        raise HTTPException(status_code=422, detail="A categoria não pode ser vazia")
    if data_inicio and data_fim and data_inicio > data_fim:
        raise HTTPException(status_code=422, detail="A data_inicio não pode ser posterior à data_fim")
    if valor_min is not None and valor_max is not None and valor_min > valor_max:
        raise HTTPException(status_code=422, detail="O valor_min não pode ser maior que o valor_max")
    return {
        "categoria": categoria,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "valor_min": valor_min,
        "valor_max": valor_max,
    }


@router.get("", response_model=list[Transacao])
def listar_transacoes(filtros: dict = Depends(filtros_transacoes)):
    return repository.listar(**filtros)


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
