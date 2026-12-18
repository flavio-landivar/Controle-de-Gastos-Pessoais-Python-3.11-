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


# ---- Aula 2: edição, exclusão e validação ----

def criar(c, **kw):
    return c.post("/transacoes", json=nova(**kw)).json()["id"]


def test_put_altera_e_reflete_no_get(db):
    with TestClient(app) as c:
        id_ = criar(c)
        novo = {"data": "2026-05-05", "descricao": "Editada", "valor": 20, "tipo": "entrada"}
        r = c.put(f"/transacoes/{id_}", json=novo)
        assert r.status_code == 200
        assert r.json() == {**novo, "id": id_, "valor": 20.0, "categoria_id": None}
        assert c.get("/transacoes").json() == [r.json()]


def test_delete_remove_e_depois_404(db):
    with TestClient(app) as c:
        id_ = criar(c)
        assert c.delete(f"/transacoes/{id_}").status_code == 204
        assert c.get("/transacoes").json() == []
        r = c.delete(f"/transacoes/{id_}")
        assert r.status_code == 404
        assert c.put(f"/transacoes/{id_}", json=nova()).status_code == 404


def test_id_inexistente_404_com_formato_erro(db):
    with TestClient(app) as c:
        for r in (c.put("/transacoes/999", json=nova()), c.delete("/transacoes/999")):
            assert r.status_code == 404
            assert r.json() == {"erro": "Transação não encontrada"}


INVALIDOS = [
    (nova(valor=0), "maior que zero"),
    (nova(valor=-3), "maior que zero"),
    (nova(valor=1.234), "2 casas decimais"),
    (nova(valor="abc"), "valor"),
    (nova(tipo="outro"), "'entrada' ou 'saida'"),
    (nova(data="2026-13-45"), "YYYY-MM-DD"),
    (nova(data="10/01/2026"), "YYYY-MM-DD"),
    ({**nova(), "descricao": ""}, "descrição não pode ser vazia"),
    ({**nova(), "descricao": "   "}, "descrição não pode ser vazia"),
    ({k: v for k, v in nova().items() if k != "tipo"}, "'tipo' é obrigatório"),
]


@pytest.mark.parametrize("payload,trecho", INVALIDOS)
def test_post_e_put_invalidos_422(db, payload, trecho):
    with TestClient(app) as c:
        id_ = criar(c)
        for r in (c.post("/transacoes", json=payload), c.put(f"/transacoes/{id_}", json=payload)):
            assert r.status_code == 422
            corpo = r.json()
            assert set(corpo) == {"erro"}
            assert trecho in corpo["erro"]
        # nada foi alterado pelo PUT inválido
        assert c.get("/transacoes").json()[0]["descricao"] == "Teste"
