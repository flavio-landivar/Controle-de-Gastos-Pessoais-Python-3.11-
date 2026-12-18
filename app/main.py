from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.database import init_db
from app.routes import transacoes


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Controle de Gastos Pessoais", lifespan=lifespan)
app.include_router(transacoes.router)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    err = exc.errors()[0]
    campo = ".".join(str(p) for p in err["loc"] if p != "body")
    msg = f"{campo}: {err['msg']}" if campo else err["msg"]
    return JSONResponse(status_code=422, content={"erro": msg})


@app.get("/health")
def health():
    return {"status": "ok"}
