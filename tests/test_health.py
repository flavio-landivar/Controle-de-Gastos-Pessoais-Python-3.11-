from fastapi.testclient import TestClient

from app.main import app


def test_health():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_formato_erro_422():
    from fastapi import Query

    @app.get("/_teste_422")
    def _rota(n: int = Query(...)):
        return n

    with TestClient(app) as client:
        r = client.get("/_teste_422?n=abc")
    assert r.status_code == 422
    assert set(r.json()) == {"erro"}
