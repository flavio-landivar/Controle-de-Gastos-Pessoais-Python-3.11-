import csv
import io

from fastapi import APIRouter, Depends, Response

from app import repository
from app.routes.transacoes import filtros_transacoes

router = APIRouter(tags=["exportacao"])

COLUNAS = ["id", "data", "descricao", "valor", "tipo", "categoria_id"]
PREFIXOS_PERIGOSOS = ("=", "+", "-", "@", "\t", "\r")


def _texto_seguro(texto: str) -> str:
    """Evita injeção de fórmula em planilhas: células que começam com = + - @
    ganham um apóstrofo na frente."""
    return "'" + texto if texto.startswith(PREFIXOS_PERIGOSOS) else texto


@router.get("/export.csv")
def exportar_csv(filtros: dict = Depends(filtros_transacoes)):
    saida = io.StringIO()
    escritor = csv.writer(saida, lineterminator="\r\n")
    escritor.writerow(COLUNAS)
    for t in repository.listar(**filtros):
        escritor.writerow([
            t.id,
            t.data.isoformat(),
            _texto_seguro(t.descricao),
            f"{t.valor:.2f}",
            t.tipo,
            "" if t.categoria_id is None else t.categoria_id,
        ])
    # BOM para o Excel reconhecer UTF-8 (acentos)
    corpo = ("﻿" + saida.getvalue()).encode("utf-8")
    return Response(
        content=corpo,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="transacoes.csv"'},
    )
