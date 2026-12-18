import csv
import io

import pytest
from fastapi.testclient import TestClient

from app.main import app

CABECALHO = ["id", "data", "descricao", "valor", "tipo", "categoria_id"]


def ler_csv(resposta):
    texto = resposta.content.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(texto)))


def criar_tx(c, desc, data, valor, tipo="saida", cat=None):
    body = {"data": data, "descricao": desc, "valor": valor, "tipo": tipo}
    if cat is not None:
        body["categoria_id"] = cat
    assert c.post("/transacoes", json=body).status_code == 201


@pytest.fixture
def client():
    with TestClient(app) as c:
        ali = c.post("/categorias", json={"nome": "alimentacao"}).json()["id"]
        tra = c.post("/categorias", json={"nome": "transporte"}).json()["id"]
        criar_tx(c, "A", "2026-01-10", 10, cat=ali)
        criar_tx(c, "B", "2026-02-10", 50, cat=ali)
        criar_tx(c, "C", "2026-03-10", 100.5, cat=ali)
        criar_tx(c, "D", "2026-02-15", 50, cat=tra)
        criar_tx(c, "E", "2026-02-20", 500, "entrada")
        yield c


def descricoes(c, **params):
    r = c.get("/export.csv", params=params)
    assert r.status_code == 200
    linhas = ler_csv(r)
    assert linhas[0] == CABECALHO
    return [linha[2] for linha in linhas[1:]]


def test_cabecalhos_http(client):
    r = client.get("/export.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "charset=utf-8" in r.headers["content-type"]
    assert r.headers["content-disposition"] == 'attachment; filename="transacoes.csv"'


def test_csv_valido_com_colunas_e_valores(client):
    linhas = ler_csv(client.get("/export.csv"))
    assert linhas[0] == CABECALHO
    assert len(linhas) == 6
    assert all(len(l) == 6 for l in linhas)
    por_desc = {l[2]: l for l in linhas[1:]}
    assert por_desc["C"][1:] == ["2026-03-10", "C", "100.50", "saida", "1"]
    assert por_desc["E"][1:] == ["2026-02-20", "E", "500.00", "entrada", ""]  # sem categoria -> vazio
    assert [l[2] for l in linhas[1:]] == ["C", "E", "D", "B", "A"]  # mesma ordem do GET /transacoes


def test_csv_bate_com_json(client):
    json_ = client.get("/transacoes").json()
    linhas = ler_csv(client.get("/export.csv"))[1:]
    assert [int(l[0]) for l in linhas] == [t["id"] for t in json_]
    assert [float(l[3]) for l in linhas] == [t["valor"] for t in json_]


def test_sem_resultados_so_cabecalho(client):
    r = client.get("/export.csv", params={"categoria": "lazer"})
    assert r.status_code == 200
    assert ler_csv(r) == [CABECALHO]


def test_banco_vazio_so_cabecalho():
    with TestClient(app) as c:
        assert ler_csv(c.get("/export.csv")) == [CABECALHO]


# ---- os filtros da aula 5 afetam o conteúdo ----

def test_filtro_categoria(client):
    assert descricoes(client, categoria="alimentacao") == ["C", "B", "A"]


def test_filtro_periodo(client):
    assert descricoes(client, data_inicio="2026-02-01", data_fim="2026-02-28") == ["E", "D", "B"]


def test_filtro_faixa_de_valor(client):
    assert descricoes(client, valor_min=50, valor_max=100.5) == ["C", "D", "B"]


def test_filtros_combinados(client):
    assert descricoes(client, categoria="alimentacao", data_inicio="2026-02-01", valor_min=60) == ["C"]


def test_export_e_listagem_usam_o_mesmo_filtro(client):
    params = {"categoria": "alimentacao", "data_inicio": "2026-02-01", "valor_max": 100}
    json_ = [t["descricao"] for t in client.get("/transacoes", params=params).json()]
    assert descricoes(client, **params) == json_


@pytest.mark.parametrize(
    "params,mensagem",
    [
        ({"data_inicio": "2026-03-01", "data_fim": "2026-02-01"}, "A data_inicio não pode ser posterior à data_fim"),
        ({"valor_min": 100, "valor_max": 10}, "O valor_min não pode ser maior que o valor_max"),
        ({"data_inicio": "01/02/2026"}, "A data_inicio deve ser válida e estar no formato YYYY-MM-DD"),
        ({"valor_min": "abc"}, "O valor_min deve ser um número maior ou igual a zero"),
        ({"valor_max": "-5"}, "O valor_max deve ser um número maior ou igual a zero"),
        ({"categoria": "  "}, "A categoria não pode ser vazia"),
    ],
)
def test_filtros_invalidos_422_em_json(client, params, mensagem):
    r = client.get("/export.csv", params=params)
    assert r.status_code == 422
    assert r.json() == {"erro": mensagem}


# ---- conteúdo especial ----

def test_acentos_virgulas_aspas_e_quebras_de_linha(client):
    descricao = 'Almoço, "executivo"\nsegunda parte'
    criar_tx(client, descricao, "2026-06-01", 12.3)
    linhas = ler_csv(client.get("/export.csv", params={"data_inicio": "2026-06-01"}))
    assert len(linhas) == 2
    assert linhas[1][2] == descricao
    assert linhas[1][3] == "12.30"


@pytest.mark.parametrize("perigosa", ["=1+1", "+cmd", "-2+3", "@SUM(A1)"])
def test_protecao_contra_injecao_de_formula(client, perigosa):
    criar_tx(client, perigosa, "2026-07-01", 1)
    linhas = ler_csv(client.get("/export.csv", params={"data_inicio": "2026-07-01"}))
    assert linhas[1][2] == "'" + perigosa


def test_descricao_normal_nao_recebe_apostrofo(client):
    criar_tx(client, "Pão 2+2", "2026-07-02", 1)
    linhas = ler_csv(client.get("/export.csv", params={"data_inicio": "2026-07-02"}))
    assert linhas[1][2] == "Pão 2+2"


def test_csv_comeca_com_bom_utf8(client):
    assert client.get("/export.csv").content.startswith(b"\xef\xbb\xbf")
