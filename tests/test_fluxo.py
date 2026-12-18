from fastapi.testclient import TestClient

from app.main import app


def test_fluxo_completo():
    with TestClient(app) as c:
        # categorias
        ali = c.post("/categorias", json={"nome": "alimentacao"}).json()["id"]
        sal = c.post("/categorias", json={"nome": "salario"}).json()["id"]

        # criar
        def novo(**kw):
            r = c.post("/transacoes", json=kw)
            assert r.status_code == 201
            return r.json()

        salario = novo(data="2026-08-05", descricao="Salario", valor=3000, tipo="entrada", categoria_id=sal)
        mercado = novo(data="2026-08-10", descricao="Mercado", valor=250.75, tipo="saida", categoria_id=ali)
        novo(data="2026-08-20", descricao="Padaria", valor=20, tipo="saida", categoria_id=ali)
        novo(data="2026-09-02", descricao="Cinema", valor=40, tipo="saida")

        # listar (mais recentes primeiro)
        assert [t["descricao"] for t in c.get("/transacoes").json()] == [
            "Cinema", "Padaria", "Mercado", "Salario"]

        # filtrar
        r = c.get("/transacoes", params={"categoria": "alimentacao", "data_inicio": "2026-08-15"})
        assert [t["descricao"] for t in r.json()] == ["Padaria"]

        # saldo e resumo
        assert c.get("/saldo").json() == {"entradas": 3000, "saidas": 310.75, "saldo": 2689.25}
        resumo = c.get("/resumo", params={"mes": "2026-08"}).json()
        assert resumo["entradas"] == 3000 and resumo["saidas"] == 270.75 and resumo["saldo"] == 2729.25
        assert resumo["por_categoria"] == [{"categoria": "alimentacao", "total": 270.75}]

        # editar e ver o efeito no resumo
        editado = {**mercado, "valor": 150.75}
        editado.pop("id")
        assert c.put(f"/transacoes/{mercado['id']}", json=editado).status_code == 200
        assert c.get("/resumo", params={"mes": "2026-08"}).json()["saidas"] == 170.75

        # excluir e ver o efeito; depois 404
        assert c.delete(f"/transacoes/{salario['id']}").status_code == 204
        assert c.get("/saldo").json()["entradas"] == 0
        assert c.delete(f"/transacoes/{salario['id']}").status_code == 404
        assert c.put(f"/transacoes/{salario['id']}", json=editado).status_code == 404

        # erros continuam no formato { "erro": ... }
        r = c.post("/transacoes", json={**editado, "valor": -1})
        assert r.status_code == 422 and set(r.json()) == {"erro"}
