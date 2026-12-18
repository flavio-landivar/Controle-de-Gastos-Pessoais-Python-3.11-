"""Configuração por variáveis de ambiente (nada sensível fica hardcoded).

- GASTOS_DB_PATH: caminho do arquivo SQLite (padrão: gastos.db na raiz do projeto).
- Host e porta do servidor: variáveis nativas do uvicorn (UVICORN_HOST / UVICORN_PORT)
  ou `--host/--port` (ver Dockerfile e Procfile, que usam $PORT).
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def db_path_from_env(env=os.environ) -> Path:
    valor = env.get("GASTOS_DB_PATH", "").strip()
    return Path(valor) if valor else BASE_DIR / "gastos.db"


DB_PATH = db_path_from_env()
