from fastapi import APIRouter, HTTPException

from app import repository
from app.models import Categoria, CategoriaCreate

router = APIRouter(prefix="/categorias", tags=["categorias"])


@router.post("", status_code=201, response_model=Categoria)
def criar_categoria(dados: CategoriaCreate):
    categoria = repository.criar_categoria(dados)
    if categoria is None:
        raise HTTPException(status_code=422, detail="Já existe uma categoria com esse nome")
    return categoria


@router.get("", response_model=list[Categoria])
def listar_categorias():
    return repository.listar_categorias()
