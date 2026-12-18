import sqlite3

import pytest
from fastapi.testclient import TestClient

import app.database as database
from app.main import app


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "teste.db")


def tx(cat=None, data="2026-01-10", desc="T"):
    d = {"data": data, "descricao": desc, "valor": 10, "tipo": "saida"}
    if cat is not None:
        d["categoria_id"] = cat
    return d


def cat(c, nome):
    return c.post("/categorias", json={"nome": nome}).json()["id"]


def test_criar_e_listar_categorias(db):
    with TestClient(app) as c:
        r = c.post("/categorias", json={"nome": "alimentacao"})
        assert r.status_code == 201 and r.json() == {"id": 1, "nome": "alimentacao"}
        cat(c, "transporte")
        assert [x["nome"] for x in c.get("/categorias").json()] == ["alimentacao", "transporte"]


@pytest.mark.parametrize("repetido", ["alimentacao", "ALIMENTACAO", "  alimentacao  "])
def test_nome_duplicado_422(db, repetido):
    with TestClient(app) as c:
        cat(c, "alimentacao")
        r = c.post("/categorias", json={"nome": repetido})
    assert r.status_code == 422
    assert r.json() == {"erro": "Já existe uma categoria com esse nome"}


@pytest.mark.parametrize("nome", ["", "   "])
def test_nome_vazio_422(db, nome):
    with TestClient(app) as c:
        r = c.post("/categorias", json={"nome": nome})
    assert r.status_code == 422
    assert r.json() == {"erro": "O nome da categoria não pode ser vazio"}


def test_associar_categoria_post_e_put(db):
    with TestClient(app) as c:
        a, b = cat(c, "alimentacao"), cat(c, "transporte")
        t = c.post("/transacoes", json=tx(a)).json()
        assert t["categoria_id"] == a
        r = c.put(f"/transacoes/{t['id']}", json=tx(b))
        assert r.status_code == 200 and r.json()["categoria_id"] == b
        assert c.get("/transacoes").json()[0]["categoria_id"] == b


def test_categoria_opcional(db):
    with TestClient(app) as c:
        t = c.post("/transacoes", json=tx()).json()
        assert t["categoria_id"] is None
        assert c.post("/transacoes", json=tx(None) | {"categoria_id": None}).status_code == 201


def test_categoria_id_inexistente_422(db):
    with TestClient(app) as c:
        tid = c.post("/transacoes", json=tx()).json()["id"]
        for r in (c.post("/transacoes", json=tx(999)), c.put(f"/transacoes/{tid}", json=tx(999))):
            assert r.status_code == 422
            assert r.json() == {"erro": "A categoria informada não existe"}


def test_categoria_id_invalido_422(db):
    with TestClient(app) as c:
        r = c.post("/transacoes", json=tx("abc"))
    assert r.status_code == 422 and r.json() == {"erro": "O categoria_id deve ser um número inteiro"}


def test_filtro_por_nome_e_por_id(db):
    with TestClient(app) as c:
        a, b = cat(c, "alimentacao"), cat(c, "transporte")
        c.post("/transacoes", json=tx(a, desc="pao", data="2026-01-01"))
        c.post("/transacoes", json=tx(a, desc="leite", data="2026-02-01"))
        c.post("/transacoes", json=tx(b, desc="onibus"))
        c.post("/transacoes", json=tx(None, desc="sem"))
        por_nome = c.get("/transacoes", params={"categoria": "alimentacao"}).json()
        assert [t["descricao"] for t in por_nome] == ["leite", "pao"]
        assert c.get("/transacoes", params={"categoria": "ALIMENTACAO"}).json() == por_nome
        assert c.get("/transacoes", params={"categoria": str(a)}).json() == por_nome
        assert len(c.get("/transacoes").json()) == 4


@pytest.mark.parametrize("filtro", ["nao-existe", "999"])
def test_filtro_inexistente_lista_vazia(db, filtro):
    with TestClient(app) as c:
        c.post("/transacoes", json=tx())
        r = c.get("/transacoes", params={"categoria": filtro})
    assert r.status_code == 200 and r.json() == []


def test_migracao_banco_antigo(db):
    # banco no esquema da aula 2 (sem categoria_id e sem tabela categoria)
    conn = sqlite3.connect(database.DB_PATH)
    conn.execute(
        """CREATE TABLE transacao (id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL,
        descricao TEXT NOT NULL, valor REAL NOT NULL,
        tipo TEXT NOT NULL CHECK (tipo IN ('entrada','saida')))"""
    )
    conn.execute("INSERT INTO transacao (data, descricao, valor, tipo) VALUES ('2025-12-01','antiga',7.5,'entrada')")
    conn.commit()
    conn.close()
    with TestClient(app) as c:
        antigas = c.get("/transacoes").json()
        assert antigas == [{"id": 1, "data": "2025-12-01", "descricao": "antiga", "valor": 7.5,
                            "tipo": "entrada", "categoria_id": None}]
        a = cat(c, "alimentacao")
        assert c.put("/transacoes/1", json=tx(a)).status_code == 200
        assert len(c.get("/transacoes", params={"categoria": "alimentacao"}).json()) == 1
    with TestClient(app):  # segunda inicialização: migração idempotente
        pass
