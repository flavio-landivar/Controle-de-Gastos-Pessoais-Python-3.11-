import pytest
from fastapi.testclient import TestClient

import app.database as database
from app.main import app


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "teste.db")


def nova(data="2026-01-10", valor=10.5, tipo="saida"):
    return {"data": data, "descricao": "Teste", "valor": valor, "tipo": tipo}


def test_post_retorna_201_com_id(db):
    with TestClient(app) as c:
        r = c.post("/transacoes", json=nova())
    assert r.status_code == 201
    corpo = r.json()
    assert corpo["id"] == 1
    assert corpo["valor"] == 10.5
    assert corpo["data"] == "2026-01-10"


def test_get_ordem_decrescente(db):
    with TestClient(app) as c:
        for d in ["2026-01-05", "2026-03-01", "2026-02-01"]:
            c.post("/transacoes", json=nova(data=d))
        datas = [t["data"] for t in c.get("/transacoes").json()]
    assert datas == ["2026-03-01", "2026-02-01", "2026-01-05"]


def test_persiste_apos_reinicio(db):
    with TestClient(app) as c:
        c.post("/transacoes", json=nova())
    with TestClient(app) as c:
        assert len(c.get("/transacoes").json()) == 1


@pytest.mark.parametrize(
    "payload",
    [nova(valor=0), nova(valor=-1), nova(tipo="outro"), nova(data="10/01/2026")],
)
def test_validacao_422(db, payload):
    with TestClient(app) as c:
        r = c.post("/transacoes", json=payload)
    assert r.status_code == 422
    assert set(r.json()) == {"erro"}
