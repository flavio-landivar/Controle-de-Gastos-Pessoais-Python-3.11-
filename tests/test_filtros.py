import pytest
from fastapi.testclient import TestClient

from app.main import app


def criar_cat(c, nome):
    return c.post("/categorias", json={"nome": nome}).json()["id"]


def criar_tx(c, desc, data, valor, tipo="saida", cat=None):
    body = {"data": data, "descricao": desc, "valor": valor, "tipo": tipo}
    if cat is not None:
        body["categoria_id"] = cat
    assert c.post("/transacoes", json=body).status_code == 201


@pytest.fixture
def client():
    """Dataset em que cada filtro exclui pelo menos uma transação."""
    with TestClient(app) as c:
        ali, tra = criar_cat(c, "alimentacao"), criar_cat(c, "transporte")
        criar_tx(c, "A", "2026-01-10", 10, cat=ali)
        criar_tx(c, "B", "2026-02-10", 50, cat=ali)
        criar_tx(c, "C", "2026-03-10", 100, cat=ali)
        criar_tx(c, "D", "2026-02-15", 50, cat=tra)
        criar_tx(c, "E", "2026-02-20", 500, "entrada")  # sem categoria
        yield c


def descs(c, **params):
    r = c.get("/transacoes", params=params)
    assert r.status_code == 200
    return [t["descricao"] for t in r.json()]


# ---- cada filtro isolado ----

def test_sem_filtros_lista_tudo(client):
    assert descs(client) == ["C", "E", "D", "B", "A"]


def test_filtro_categoria(client):
    assert descs(client, categoria="alimentacao") == ["C", "B", "A"]


def test_filtro_data_inicio(client):
    assert descs(client, data_inicio="2026-02-15") == ["C", "E", "D"]


def test_filtro_data_fim(client):
    assert descs(client, data_fim="2026-02-15") == ["D", "B", "A"]


def test_filtro_periodo(client):
    assert descs(client, data_inicio="2026-02-01", data_fim="2026-02-28") == ["E", "D", "B"]


def test_filtro_valor_min(client):
    assert descs(client, valor_min=100) == ["C", "E"]


def test_filtro_valor_max(client):
    assert descs(client, valor_max=50) == ["D", "B", "A"]


def test_filtro_faixa_de_valor(client):
    assert descs(client, valor_min=10, valor_max=50) == ["D", "B", "A"]


def test_limites_sao_inclusivos(client):
    assert descs(client, data_inicio="2026-02-10", data_fim="2026-02-10") == ["B"]
    assert descs(client, valor_min=50, valor_max=50) == ["D", "B"]


def test_valor_com_centavos(client):
    criar_tx(client, "F", "2026-04-01", 0.1)
    assert descs(client, valor_max=0.1) == ["F"]
    assert descs(client, valor_min=0.1, valor_max=0.1) == ["F"]


# ---- combinações ----

def test_categoria_periodo_e_faixa_juntos(client):
    # alimentacao (C, B, A) + fev/mar (C, B) + valor 50..100 (C, B) -> exclui A por data
    assert descs(client, categoria="alimentacao", data_inicio="2026-02-01",
                 valor_min=50, valor_max=100) == ["C", "B"]
    # cada condição elimina alguém: faixa 60..100 deixa só C
    assert descs(client, categoria="alimentacao", data_inicio="2026-02-01",
                 valor_min=60, valor_max=100) == ["C"]
    # trocar a categoria muda o resultado
    assert descs(client, categoria="transporte", data_inicio="2026-02-01",
                 valor_min=50, valor_max=100) == ["D"]


def test_categoria_por_id_combinada(client):
    assert descs(client, categoria="1", data_fim="2026-02-28") == ["B", "A"]


def test_combinacao_sem_resultado(client):
    assert descs(client, categoria="transporte", valor_min=100) == []


def test_categoria_inexistente_com_outros_filtros(client):
    assert descs(client, categoria="lazer", valor_min=1) == []


def test_filtro_nao_altera_ordenacao(client):
    r = client.get("/transacoes", params={"valor_min": 10}).json()
    datas = [t["data"] for t in r]
    assert datas == sorted(datas, reverse=True)


# ---- erros ----

def test_periodo_invertido_422(client):
    r = client.get("/transacoes", params={"data_inicio": "2026-03-01", "data_fim": "2026-02-01"})
    assert r.status_code == 422
    assert r.json() == {"erro": "A data_inicio não pode ser posterior à data_fim"}


def test_faixa_invertida_422(client):
    r = client.get("/transacoes", params={"valor_min": 100, "valor_max": 10})
    assert r.status_code == 422
    assert r.json() == {"erro": "O valor_min não pode ser maior que o valor_max"}


@pytest.mark.parametrize(
    "params,mensagem",
    [
        ({"data_inicio": "01/02/2026"}, "A data_inicio deve ser válida e estar no formato YYYY-MM-DD"),
        ({"data_inicio": "2026-02-30"}, "A data_inicio deve ser válida e estar no formato YYYY-MM-DD"),
        ({"data_fim": "amanha"}, "A data_fim deve ser válida e estar no formato YYYY-MM-DD"),
        ({"valor_min": "abc"}, "O valor_min deve ser um número maior ou igual a zero"),
        ({"valor_min": "-1"}, "O valor_min deve ser um número maior ou igual a zero"),
        ({"valor_max": "abc"}, "O valor_max deve ser um número maior ou igual a zero"),
        ({"valor_max": "-5"}, "O valor_max deve ser um número maior ou igual a zero"),
    ],
)
def test_filtros_invalidos_422(client, params, mensagem):
    r = client.get("/transacoes", params=params)
    assert r.status_code == 422
    assert r.json() == {"erro": mensagem}


@pytest.mark.parametrize("nome", ["' OR 1=1 --", "x'; DROP TABLE transacao; --", "%", "alimentacao' --"])
def test_categoria_com_sql_malicioso_nao_vaza_nem_quebra(client, nome):
    assert descs(client, categoria=nome) == []
    assert len(descs(client)) == 5  # tabela intacta


# ---- Robustez do parâmetro categoria (achados da revisão) ----

@pytest.mark.parametrize(
    "valor",
    [
        "²",                             # dígito Unicode que str.isdigit() aceita mas int() rejeita
        "¹",
        "9223372036854775807",           # maior inteiro do SQLite
        "9223372036854775808",           # estoura o SQLite
        "99999999999999999999999",
        "-1",
        "1.5",
    ],
)
def test_categoria_estranha_nao_quebra_e_retorna_vazio(client, valor):
    r = client.get("/transacoes", params={"categoria": valor})
    assert r.status_code == 200
    assert r.json() == []


def test_digito_nao_ascii_nao_e_tratado_como_id(client):
    # '١' (árabe-índico) vale 1 para int(), mas não deve virar o id 1
    assert descs(client, categoria="١") == []
    assert descs(client, categoria="1") == ["C", "B", "A"]


@pytest.mark.parametrize("vazio", ["", "   "])
def test_categoria_vazia_422(client, vazio):
    r = client.get("/transacoes", params={"categoria": vazio})
    assert r.status_code == 422
    assert r.json() == {"erro": "A categoria não pode ser vazia"}


@pytest.mark.parametrize("param", ["valor_min", "valor_max", "data_inicio", "data_fim"])
def test_parametros_vazios_422(client, param):
    r = client.get("/transacoes", params={param: ""})
    assert r.status_code == 422
    assert set(r.json()) == {"erro"}


@pytest.mark.parametrize("valor", ["nan", "inf", "-inf"])
def test_valores_especiais_422(client, valor):
    r = client.get("/transacoes", params={"valor_min": valor})
    assert r.status_code == 422


@pytest.mark.parametrize("data", ["2026-01-10T10:00:00", "2026-01-10 10:00", "20260110"])
def test_data_com_horario_ou_sem_hifen_422(client, data):
    r = client.get("/transacoes", params={"data_inicio": data})
    assert r.status_code == 422


@pytest.mark.parametrize("valor", [0.29, 19.99, 1.15, 100.05, 33.33])
def test_limite_inclusivo_em_centavos(client, valor):
    criar_tx(client, "CENT", "2026-05-01", valor)
    assert descs(client, valor_min=valor, valor_max=valor) == ["CENT"]


def test_erro_de_formato_vem_antes_das_regras_cruzadas(client):
    r = client.get("/transacoes", params={"data_inicio": "x", "valor_min": 10, "valor_max": 1})
    assert r.status_code == 422
    assert r.json() == {"erro": "A data_inicio deve ser válida e estar no formato YYYY-MM-DD"}


def test_periodo_invertido_tem_prioridade_sobre_faixa_invertida(client):
    r = client.get("/transacoes", params={"data_inicio": "2026-03-01", "data_fim": "2026-01-01",
                                          "valor_min": 10, "valor_max": 1})
    assert r.json() == {"erro": "A data_inicio não pode ser posterior à data_fim"}


def test_expoente_gigante_e_numero_finito_valido(client):
    # número finito, só muito grande: nenhuma transação o alcança / todas ficam abaixo dele
    assert descs(client, valor_min="1e999999999999") == []
    assert descs(client, valor_max="1e999999999999") == ["C", "E", "D", "B", "A"]
