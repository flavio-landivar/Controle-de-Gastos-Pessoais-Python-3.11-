import sqlite3
from app.config import DB_PATH  # noqa: F401  (atributo do módulo: os testes o substituem)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS categoria (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL UNIQUE COLLATE NOCASE
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS transacao (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    data TEXT NOT NULL,
                    descricao TEXT NOT NULL,
                    valor REAL NOT NULL,
                    tipo TEXT NOT NULL CHECK (tipo IN ('entrada', 'saida')),
                    categoria_id INTEGER REFERENCES categoria(id)
                )
                """
            )
            # Migração: bancos criados antes da aula 3 não têm categoria_id.
            colunas = [r["name"] for r in conn.execute("PRAGMA table_info(transacao)")]
            if "categoria_id" not in colunas:
                conn.execute(
                    "ALTER TABLE transacao ADD COLUMN categoria_id INTEGER REFERENCES categoria(id)"
                )
    finally:
        conn.close()
