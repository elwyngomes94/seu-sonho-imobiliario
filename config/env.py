"""Leitura de variáveis de ambiente sem dependências externas.

Carrega um arquivo `.env` (se existir) na raiz do projeto e oferece helpers
tipados. Variáveis já definidas no ambiente têm prioridade sobre o arquivo.
"""
from __future__ import annotations

import os
from pathlib import Path


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    value = os.environ.get(key)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "sim"}


def env_int(key: str, default: int) -> int:
    value = os.environ.get(key)
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


def env_float(key: str, default: float) -> float:
    value = os.environ.get(key)
    try:
        return float(value) if value not in (None, "") else default
    except ValueError:
        return default


def env_list(key: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(key, default).split(",") if item.strip()]
