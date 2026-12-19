#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script generado automáticamente por el Ajustador Visual de Fracciones.
Colocar en la carpeta raíz del repositorio (junto a index.html y layers/) y ejecutar:
    python aplicar_ajuste.py
Crea copias de respaldo .bak antes de modificar cualquier archivo.
"""

import json
import math
import os
import re
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LAYERS_DIR = BASE_DIR / "layers"
M_PER_DEG_LAT = 110780.0

LAYER_FILES = {
  "combinado": "Combinado_3.js",
  "copiar_pt": "FRACCIONcopiar_4.js",
  "perimetro": "FRACCION_0.js",
  "fraccion_pt": "fraccion_5.js",
  "manzanas": "MANZANAS_7.js",
  "nombre_pt": "NOMBREFRACCION_6.js"
}

AJUSTES = [
  {
    "codigo": "31",
    "nombre": "31 - VILLA BEATRIZ",
    "pivot": [
      -57.30828627614609,
      -25.101781725343365
    ],
    "dx_m": 4.1888,
    "dy_m": 5.4619,
    "rot_deg": 0,
    "label_dx_m": 0,
    "label_dy_m": 0,
    "lot_idxs": [
      1682,
      1683,
      1684,
      1685,
      1686,
      1687,
      1688,
      1689,
      1690,
      1691,
      1692,
      1693,
      1694,
      1695,
      1696,
      1697
    ],
    "mz_idxs": [
      37
    ],
    "perim_idxs": [
      8
    ],
    "f5_idxs": [
      7
    ],
    "n6_idxs": [],
    "c4_idxs": [
      6
    ]
  }
]

JS_KEYS = (
    "type", "name", "crs", "properties", "features", "geometry", "coordinates",
    "id", "ID", "F", "NAME", "FRACCION", "DISTRITO", "DEPARTAMENTO",
)
KEY_RE = re.compile(r'([{,]\s*)(' + "|".join(JS_KEYS) + r')(\s*:)')


def leer_js_geojson(ruta: Path):
    texto = ruta.read_text(encoding="utf-8")
    i_ini = texto.find("{")
    i_fin = texto.rfind("}")
    prefijo = texto[:i_ini]
    sufijo = texto[i_fin + 1:]
    cuerpo = texto[i_ini:i_fin + 1].replace(" ", " ")
    try:
        data = json.loads(cuerpo)
    except json.JSONDecodeError:
        cuerpo_json = re.sub(r",\s*([}\]])", r"\1", cuerpo)
        cuerpo_json = KEY_RE.sub(r'\1"\2"\3', cuerpo_json)
        data = json.loads(cuerpo_json)
    return prefijo, data, sufijo


def guardar_js_geojson(ruta: Path, prefijo: str, data: dict, sufijo: str):
    bak = ruta.with_suffix(".js.bak")
    if not bak.exists():
        shutil.copy2(ruta, bak)
    nuevo = prefijo + json.dumps(data, indent=2, ensure_ascii=False) + sufijo
    tmp = ruta.with_suffix(".js.tmp")
    tmp.write_text(nuevo, encoding="utf-8")
    os.replace(tmp, ruta)


def m_per_deg_lon(lat: float) -> float:
    return 111320.0 * math.cos(math.radians(lat))


def transformar_punto(pt, pivot, dx_m, dy_m, rot_deg):
    lon0, lat0 = pivot
    m_lon = m_per_deg_lon(lat0)
    x = (pt[0] - lon0) * m_lon
    y = (pt[1] - lat0) * M_PER_DEG_LAT
    rad = math.radians(-rot_deg)
    c, s = math.cos(rad), math.sin(rad)
    xr = x * c - y * s
    yr = x * s + y * c
    return [
        round(lon0 + (xr + dx_m) / m_lon, 15),
        round(lat0 + (yr + dy_m) / M_PER_DEG_LAT, 15),
    ]


def transformar_coords(coords, pivot, dx_m, dy_m, rot_deg):
    if not coords:
        return coords
    if isinstance(coords[0], (int, float)):
        return transformar_punto(coords, pivot, dx_m, dy_m, rot_deg)
    return [transformar_coords(c, pivot, dx_m, dy_m, rot_deg) for c in coords]


def resolver_archivo(nombre: str):
    directo = LAYERS_DIR / nombre
    if directo.exists():
        return directo
    for p in LAYERS_DIR.iterdir():
        if p.is_file() and p.name.lower() == nombre.lower():
            return p
    return None


def main():
    if not LAYERS_DIR.exists():
        print(f"[ERROR] No se encontró la carpeta layers/ en {BASE_DIR}")
        return

    role_to_key = {
        "combinado": "lot_idxs",
        "manzanas": "mz_idxs",
        "perimetro": "perim_idxs",
        "fraccion_pt": "f5_idxs",
        "nombre_pt": "n6_idxs",
        "copiar_pt": "c4_idxs",
    }

    for role, filename in LAYER_FILES.items():
        ruta = resolver_archivo(filename)
        if ruta is None:
            print(f"[AVISO] No se encontró layers/{filename}")
            continue
        pref, data, suf = leer_js_geojson(ruta)
        feats = data.get("features", [])
        is_label = role in ("fraccion_pt", "nombre_pt", "copiar_pt")
        movidos = 0

        for aj in AJUSTES:
            for idx in aj.get(role_to_key[role], []):
                if idx >= len(feats):
                    continue
                geom = feats[idx].get("geometry")
                if not geom or not geom.get("coordinates"):
                    continue
                if is_label:
                    moved = transformar_punto(geom["coordinates"], aj["pivot"], aj["dx_m"], aj["dy_m"], aj["rot_deg"])
                    geom["coordinates"] = [
                        round(moved[0] + aj["label_dx_m"] / m_per_deg_lon(moved[1]), 15),
                        round(moved[1] + aj["label_dy_m"] / M_PER_DEG_LAT, 15),
                    ]
                else:
                    geom["coordinates"] = transformar_coords(geom["coordinates"], aj["pivot"], aj["dx_m"], aj["dy_m"], aj["rot_deg"])
                movidos += 1

        if movidos:
            guardar_js_geojson(ruta, pref, data, suf)
            print(f"[OK] {ruta.name}: {movidos} elemento(s) ajustado(s).")

    print("\n¡Listo! Recargá index.html (Ctrl + F5) y verificá el resultado.")


if __name__ == "__main__":
    main()
