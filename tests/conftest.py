"""Configuração compartilhada dos testes.

Todos os testes (inclusive os que não pedem `db`) rodam contra um banco SQLite
temporário; o `gastos.db` real nunca é tocado pela suíte.
"""
import pytest

import app.database as database


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "teste.db")
