from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import init_db
from app.routes import categorias, dashboard, exportacao, relatorios, transacoes


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Controle de Gastos Pessoais", lifespan=lifespan)
app.include_router(transacoes.router)
app.include_router(categorias.router)
app.include_router(relatorios.router)
app.include_router(exportacao.router)
app.include_router(dashboard.router)

# Mensagens legíveis por campo (chave: (campo, tipo do erro Pydantic) ou campo).
MENSAGENS_CAMPO = {
    "valor": "O valor deve ser um número maior que zero, com no máximo 2 casas decimais",
    "tipo": "O tipo deve ser 'entrada' ou 'saida'",
    "data": "A data deve ser válida e estar no formato YYYY-MM-DD",
    "descricao": "A descrição não pode ser vazia",
    "id": "O id deve ser um número inteiro",
    "categoria_id": "O categoria_id deve ser um número inteiro",
    "nome": "O nome da categoria não pode ser vazio",
    "mes": "O mês deve estar no formato YYYY-MM (ex.: 2026-08)",
    "data_inicio": "A data_inicio deve ser válida e estar no formato YYYY-MM-DD",
    "data_fim": "A data_fim deve ser válida e estar no formato YYYY-MM-DD",
    "valor_min": "O valor_min deve ser um número maior ou igual a zero",
    "valor_max": "O valor_max deve ser um número maior ou igual a zero",
}
MENSAGENS_ESPECIFICAS = {
    ("valor", "greater_than"): "O valor deve ser maior que zero",
    ("valor", "decimal_max_places"): "O valor deve ter no máximo 2 casas decimais",
}


def _mensagem(err: dict) -> str:
    campo = next((str(p) for p in reversed(err["loc"]) if p not in ("body", "path")), "")
    tipo = err["type"]
    if tipo == "json_invalid":
        return "O corpo da requisição não é um JSON válido"
    if tipo == "missing":
        return f"O campo '{campo}' é obrigatório"
    if (campo, tipo) in MENSAGENS_ESPECIFICAS:
        return MENSAGENS_ESPECIFICAS[(campo, tipo)]
    return MENSAGENS_CAMPO.get(campo, err["msg"])


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"erro": _mensagem(exc.errors()[0])})


@app.exception_handler(StarletteHTTPException)
async def http_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(status_code=exc.status_code, content={"erro": str(exc.detail)})


@app.get("/health")
def health():
    return {"status": "ok"}
