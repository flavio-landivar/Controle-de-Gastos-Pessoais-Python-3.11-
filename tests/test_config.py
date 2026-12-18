from pathlib import Path

import app.config as config
import app.database as database
from app.main import app
from fastapi.testclient import TestClient


def test_padrao_sem_variavel():
    assert config.db_path_from_env({}) == config.BASE_DIR / "gastos.db"
    assert config.db_path_from_env({"GASTOS_DB_PATH": "   "}) == config.BASE_DIR / "gastos.db"


def test_variavel_define_o_banco(tmp_path):
    destino = tmp_path / "outro" / "dados.db"
    assert config.db_path_from_env({"GASTOS_DB_PATH": str(destino)}) == destino


def test_app_usa_o_banco_configurado(tmp_path, monkeypatch):
    destino = tmp_path / "configurado.db"
    monkeypatch.setattr(database, "DB_PATH", config.db_path_from_env({"GASTOS_DB_PATH": str(destino)}))
    with TestClient(app) as c:
        c.post("/transacoes", json={"data": "2026-01-01", "descricao": "x", "valor": 1, "tipo": "saida"})
    assert Path(destino).exists()


def test_nenhum_segredo_no_codigo():
    raiz = config.BASE_DIR
    suspeitos = ("github_pat_", "ghp_", "sk-ant-", "AKIA", "BEGIN PRIVATE KEY", "password=", "secret=")
    for arquivo in list((raiz / "app").rglob("*.py")) + [raiz / "Dockerfile", raiz / "Procfile", raiz / ".env.example"]:
        texto = arquivo.read_text(encoding="utf-8")
        for s in suspeitos:
            assert s not in texto, f"{s!r} encontrado em {arquivo.name}"
