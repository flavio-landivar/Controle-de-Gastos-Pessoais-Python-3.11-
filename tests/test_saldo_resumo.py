import pytest
from fastapi.testclient import TestClient

import app.database as database
from app.main import app


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "teste.db")


def tx(c, data, valor, tipo, cat=None):
    body = {"data": data, "descricao": "t", "valor": valor, "tipo": tipo}
    if cat is not None:
        body["categoria_id"] = cat
    assert c.post("/transacoes", json=body).status_code == 201


def cat(c, nome):
    return c.post("/categorias", json={"nome": nome}).json()["id"]


def popular(c):
    ali, tra = cat(c, "alimentacao"), cat(c, "transporte")
    tx(c, "2026-07-31", 1000, "entrada")           # fora (julho)
    tx(c, "2026-08-01", 3000, "entrada")
    tx(c, "2026-08-10", 200.50, "saida", ali)
    tx(c, "2026-08-15", 99.50, "saida", ali)
    tx(c, "2026-08-20", 50, "saida", tra)
    tx(c, "2026-08-25", 30, "saida")                # sem categoria
    tx(c, "2026-08-31", 500, "entrada", ali)        # entrada com categoria: não entra na quebra
    tx(c, "2026-09-01", 70, "saida", tra)           # fora (setembro)


def test_saldo_vazio(db):
    with TestClient(app) as c:
        r = c.get("/saldo")
    assert r.status_code == 200
    assert r.json() == {"entradas": 0, "saidas": 0, "saldo": 0}


def test_saldo_total(db):
    with TestClient(app) as c:
        popular(c)
        r = c.get("/saldo").json()
    # entradas 1000+3000+500 = 4500 ; saídas 200.5+99.5+50+30+70 = 450
    assert r == {"entradas": 4500, "saidas": 450, "saldo": 4050}


def test_saldo_negativo_e_arredondamento(db):
    with TestClient(app) as c:
        tx(c, "2026-01-01", 0.1, "entrada")
        tx(c, "2026-01-02", 0.2, "entrada")
        tx(c, "2026-01-03", 5, "saida")
        r = c.get("/saldo").json()
    assert r == {"entradas": 0.3, "saidas": 5, "saldo": -4.7}


def test_resumo_mes(db):
    with TestClient(app) as c:
        popular(c)
        r = c.get("/resumo", params={"mes": "2026-08"})
    assert r.status_code == 200
    assert r.json() == {
        "mes": "2026-08",
        "entradas": 3500,
        "saidas": 380,
        "saldo": 3120,
        "por_categoria": [
            {"categoria": "alimentacao", "total": 300},
            {"categoria": "transporte", "total": 50},
            {"categoria": "Sem categoria", "total": 30},
        ],
    }


def test_resumo_mes_sem_transacoes(db):
    with TestClient(app) as c:
        popular(c)
        r = c.get("/resumo", params={"mes": "2030-01"})
    assert r.status_code == 200
    assert r.json() == {"mes": "2030-01", "entradas": 0, "saidas": 0, "saldo": 0, "por_categoria": []}


@pytest.mark.parametrize("mes", ["2026-8", "2026-13", "2026-00", "agosto", "2026-08-01", "", " "])
def test_mes_malformado_422(db, mes):
    with TestClient(app) as c:
        r = c.get("/resumo", params={"mes": mes})
    assert r.status_code == 422
    assert r.json() == {"erro": "O mês deve estar no formato YYYY-MM (ex.: 2026-08)"}


def test_mes_ausente_422(db):
    with TestClient(app) as c:
        r = c.get("/resumo")
    assert r.status_code == 422
    assert r.json() == {"erro": "O campo 'mes' é obrigatório"}
