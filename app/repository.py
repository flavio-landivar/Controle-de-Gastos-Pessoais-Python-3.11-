import sqlite3
from decimal import Decimal

from app.database import get_connection
from app.models import Categoria, CategoriaCreate, Transacao, TransacaoCreate


def _from_row(row) -> Transacao:
    return Transacao(
        id=row["id"],
        data=row["data"],
        descricao=row["descricao"],
        valor=Decimal(str(round(row["valor"], 2))),
        tipo=row["tipo"],
        categoria_id=row["categoria_id"],
    )


def criar(dados: TransacaoCreate) -> Transacao:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO transacao (data, descricao, valor, tipo, categoria_id) VALUES (?, ?, ?, ?, ?)",
                (dados.data.isoformat(), dados.descricao, float(dados.valor), dados.tipo, dados.categoria_id),
            )
        return Transacao(id=cur.lastrowid, **dados.model_dump())
    finally:
        conn.close()


def listar(categoria: str | None = None) -> list[Transacao]:
    """Lista transações (data desc). `categoria`: só dígitos = id; senão nome (sem
    diferenciar maiúsculas). Categoria inexistente resulta em lista vazia."""
    sql = "SELECT * FROM transacao"
    params: list = []
    if categoria is not None:
        categoria = categoria.strip()
        if categoria.isdigit():
            sql += " WHERE categoria_id = ?"
            params.append(int(categoria))
        else:
            sql += " WHERE categoria_id = (SELECT id FROM categoria WHERE nome = ?)"
            params.append(categoria)
    sql += " ORDER BY data DESC, id DESC"
    conn = get_connection()
    try:
        return [_from_row(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def atualizar(id: int, dados: TransacaoCreate) -> Transacao | None:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute(
                "UPDATE transacao SET data = ?, descricao = ?, valor = ?, tipo = ?, categoria_id = ? WHERE id = ?",
                (dados.data.isoformat(), dados.descricao, float(dados.valor), dados.tipo, dados.categoria_id, id),
            )
        if cur.rowcount == 0:
            return None
        return Transacao(id=id, **dados.model_dump())
    finally:
        conn.close()


def excluir(id: int) -> bool:
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute("DELETE FROM transacao WHERE id = ?", (id,))
        return cur.rowcount > 0
    finally:
        conn.close()


# ---- Categorias ----

def categoria_existe(id: int) -> bool:
    conn = get_connection()
    try:
        return conn.execute("SELECT 1 FROM categoria WHERE id = ?", (id,)).fetchone() is not None
    finally:
        conn.close()


def criar_categoria(dados: CategoriaCreate) -> Categoria | None:
    """Cria a categoria; devolve None se o nome já existir."""
    conn = get_connection()
    try:
        with conn:
            cur = conn.execute("INSERT INTO categoria (nome) VALUES (?)", (dados.nome,))
        return Categoria(id=cur.lastrowid, nome=dados.nome)
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def listar_categorias() -> list[Categoria]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT id, nome FROM categoria ORDER BY nome COLLATE NOCASE").fetchall()
        return [Categoria(id=r["id"], nome=r["nome"]) for r in rows]
    finally:
        conn.close()
