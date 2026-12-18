import sqlite3
from datetime import date
from decimal import Decimal

from app.database import get_connection
from app.models import Categoria, CategoriaCreate, CategoriaTotal, Saldo, Transacao, TransacaoCreate


MAX_ID_SQLITE = 2**63 - 1  # maior inteiro que o SQLite aceita vincular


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


def listar(
    categoria: str | None = None,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    valor_min: Decimal | None = None,
    valor_max: Decimal | None = None,
) -> list[Transacao]:
    """Lista transações (data desc, id desc). Todos os filtros são opcionais e combinados
    por E; limites inclusivos. `categoria`: só dígitos = id; senão nome (sem diferenciar
    maiúsculas); categoria inexistente resulta em lista vazia.

    A query é montada com fragmentos SQL fixos e valores sempre vinculados (`?`)."""
    condicoes: list[str] = []
    params: list = []
    if categoria is not None:
        categoria = categoria.strip()
        if categoria.isascii() and categoria.isdigit():
            id_categoria = int(categoria)
            if id_categoria > MAX_ID_SQLITE:
                condicoes.append("1 = 0")  # id maior que o suportado: não existe
            else:
                condicoes.append("categoria_id = ?")
                params.append(id_categoria)
        else:
            condicoes.append("categoria_id = (SELECT id FROM categoria WHERE nome = ?)")
            params.append(categoria)
    if data_inicio is not None:
        condicoes.append("data >= ?")
        params.append(data_inicio.isoformat())
    if data_fim is not None:
        condicoes.append("data <= ?")
        params.append(data_fim.isoformat())
    if valor_min is not None:
        condicoes.append("valor >= ?")
        params.append(float(valor_min))
    if valor_max is not None:
        condicoes.append("valor <= ?")
        params.append(float(valor_max))

    sql = "SELECT * FROM transacao"
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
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


# ---- Saldo e resumo (agregações em SQL) ----

SEM_CATEGORIA = "Sem categoria"


def saldo(mes: str | None = None) -> Saldo:
    """Totais de entradas e saídas (todas as transações, ou só as do mês 'YYYY-MM').
    Soma, arredondamento (2 casas) e saldo são calculados no SQL."""
    sql = """
        SELECT entradas, saidas, ROUND(entradas - saidas, 2) AS saldo FROM (
            SELECT
                ROUND(COALESCE(SUM(CASE WHEN tipo = 'entrada' THEN valor END), 0), 2) AS entradas,
                ROUND(COALESCE(SUM(CASE WHEN tipo = 'saida' THEN valor END), 0), 2) AS saidas
            FROM transacao
            {where}
        )
    """
    params: list = []
    where = ""
    if mes is not None:
        where = "WHERE substr(data, 1, 7) = ?"
        params.append(mes)
    conn = get_connection()
    try:
        row = conn.execute(sql.format(where=where), params).fetchone()
    finally:
        conn.close()
    return Saldo(entradas=row["entradas"], saidas=row["saidas"], saldo=row["saldo"])


def gastos_por_categoria(mes: str) -> list[CategoriaTotal]:
    """Saídas do mês agrupadas por categoria (maior total primeiro; empate por nome)."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT COALESCE(c.nome, ?) AS categoria, ROUND(SUM(t.valor), 2) AS total
            FROM transacao t LEFT JOIN categoria c ON c.id = t.categoria_id
            WHERE t.tipo = 'saida' AND substr(t.data, 1, 7) = ?
            GROUP BY categoria
            ORDER BY total DESC, categoria COLLATE NOCASE
            """,
            (SEM_CATEGORIA, mes),
        ).fetchall()
    finally:
        conn.close()
    return [CategoriaTotal(categoria=r["categoria"], total=r["total"]) for r in rows]
