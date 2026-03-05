# src/denue/schema.py
from __future__ import annotations

from typing import Any, Dict, List, Optional

# Positional mapping for BuscarAreaActEstr (from your documentation)
# We only strictly need a subset, but keeping more is helpful for debugging/analysis.
AREA_ACT_ESTR_FIELDS = [
    "clee",                # 1
    "id",                  # 2
    "nombre",              # 3
    "razon_social",        # 4
    "clase_actividad",     # 5
    "estrato",             # 6
    "tipo_vialidad",       # 7
    "calle",               # 8
    "num_ext",             # 9
    "num_int",             # 10
    "colonia",             # 11
    "cp",                  # 12
    "loc_mun_ent",         # 13
    "telefono",            # 14
    "correo_e",            # 15
    "www",                 # 16
    "tipo_establecimiento",# 17
    "longitud",            # 18
    "latitud",             # 19
    "tipo_corredor",       # 20
    "nombre_corredor",     # 21
    "num_local",           # 22
    "ageb",                # 23
    "manzana",             # 24
    "id_clase",            # 25
    "num_piso",            # 26
    "id_sector",           # 27
    "id_subsector",        # 28
    "id_rama",             # 29
    "id_subrama",          # 30
    "edificio",            # 31
    "tipo_asentamiento",   # 32
    "fecha_alta",          # 33
    "cve_area_geo",        # 34
]

# Aliases if DENUE returns dict keys in Spanish (common in practice)
KEY_ALIASES = {
    "id": ["Id", "id", "ID", "id_establecimiento"],
    "nombre": ["Nombre", "nombre", "Nombre del establecimiento"],
    "razon_social": ["Razon_social", "Razón social", "Razon Social", "razon_social"],
    "latitud": ["Latitud", "latitud", "Latitude"],
    "longitud": ["Longitud", "longitud", "Longitude"],
    "fecha_alta": ["Fecha_Alta", "FECHA_ALTA", "fecha_alta", "FechaAlta", "Fecha alta"],
    "clee": ["CLEE", "Clave CLEE", "clee"],
    "estrato": ["Estrato", "estrato"],
    "clase_actividad": ["Clase_de_la_actividad", "Clase de la actividad", "clase_actividad"],
}


def _get_first(d: Dict[str, Any], keys: List[str]) -> Optional[Any]:
    for k in keys:
        if k in d:
            return d[k]
    return None


def normalize_record(obj: Any) -> Dict[str, Any]:
    """
    Normalize a single DENUE record to our canonical column names.
    Supports dict-like or list/tuple positional records.
    """
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for canonical, aliases in KEY_ALIASES.items():
            out[canonical] = _get_first(obj, aliases)
        # keep full raw record too (useful for debugging)
        out["_raw"] = obj
        return out

    if isinstance(obj, (list, tuple)):
        out = {}
        for i, name in enumerate(AREA_ACT_ESTR_FIELDS):
            out[name] = obj[i] if i < len(obj) else None
        out["_raw"] = obj
        return out

    # unexpected
    return {"_raw": obj}