from decimal import Decimal

from app.database import get_connection
from app.models import Transacao, TransacaoCreate


def _from_row(row) -> Transacao:
    return Transacao(
        id=row["id"],
        data=row["data"],
        descricao=row["descricao"],
        valor=Decimal(str(round(row["valor"], 2))),
        tipo=row["tipo"],
    )


def criar(dados: TransacaoCreate) -> Transacao:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO transacao (data, descricao, valor, tipo) VALUES (?, ?, ?, ?)",
                (dados.data.isoformat(), dados.descricao, float(dados.valor), dados.tipo),
            )
        return Transacao(id=cur.lastrowid, **dados.model_dump())
    finally:
        conn.close()


def listar() -> list[Transacao]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM transacao ORDER BY data DESC, id DESC"
        ).fetchall()
        return [_from_row(r) for r in rows]
    finally:
        conn.close()
