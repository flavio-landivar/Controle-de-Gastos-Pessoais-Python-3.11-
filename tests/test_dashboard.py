import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize("caminho", ["/", "/dashboard"])
def test_dashboard_serve_html(caminho):
    with TestClient(app) as c:
        r = c.get(caminho)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "<canvas" in r.text


def test_dashboard_consome_endpoints_existentes():
    with TestClient(app) as c:
        html = c.get("/").text
    assert 'fetch(url)' in html and '"/saldo"' in html and '"/resumo?mes="' in html
    assert 'id="saldo"' in html          # saldo atual
    assert "new Chart(" in html          # gráfico
    assert 'href="/export.csv"' in html


def test_dashboard_nao_usa_innerhtml_com_dados():
    with TestClient(app) as c:
        html = c.get("/").text
    assert "innerHTML" not in html       # dados da API entram só via textContent


def test_dashboard_fora_da_documentacao_da_api():
    with TestClient(app) as c:
        paths = c.get("/openapi.json").json()["paths"]
    assert "/" not in paths and "/dashboard" not in paths
    assert "/export.csv" in paths
