# src/utils/checkpoint.py
from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import json


def load_checkpoint(path: Path) -> Dict[str, int]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_checkpoint(path: Path, state: Dict[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def key(entidad: str, term: str) -> str:
    return f"{entidad}||{term}"