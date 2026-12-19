#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Desplaza todos los polígonos y etiquetas de una fracción en las 6 capas JS de WEB-APP
sin usar QGIS. Usa únicamente la biblioteca estándar de Python 3.
"""

import json
import math
import os
import re
import shutil
from pathlib import Path

# ======================== CONFIGURACIÓN ========================
CODIGO = "31"  # Código de la fracción (ej: "31" para Villa Beatriz)

# OPCIÓN A (Recomendada): Pegar (lat, lon) directo desde Google Maps
# Dejar en None si preferís mover por metros en la Opción B
ORIGEN = (-25.000000, -57.000000)   # Dónde está ahora una esquina del polígono
DESTINO = (-25.000000, -57.000000)  # Dónde debería quedar esa misma esquina

# OPCIÓN B: Mover en metros (solo se usa si ORIGEN o DESTINO son None)
DESPLAZAR_ESTE_M = 0.0   # + hacia el Este (derecha), - hacia el Oeste (izquierda)
DESPLAZAR_NORTE_M = 0.0  # + hacia el Norte (arriba), - hacia el Sur (abajo)
# ===============================================================

BASE_DIR = Path(__file__).resolve().parent
LAYERS_DIR = BASE_DIR / "layers"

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
    cuerpo = texto[i_ini:i_fin + 1]
    cuerpo_json = re.sub(r",\s*([}\]])", r"\1", cuerpo)
    cuerpo_json = KEY_RE.sub(r'\1"\2"\3', cuerpo_json)
    return prefijo, json.loads(cuerpo_json), sufijo


def guardar_js_geojson(ruta: Path, prefijo: str, data: dict, sufijo: str):
    backup = ruta.with_suffix(".js.bak")
    if not backup.exists():
        shutil.copy2(ruta, backup)
    nuevo = prefijo + json.dumps(data, indent=2, ensure_ascii=False) + sufijo
    tmp = ruta.with_suffix(".js.tmp")
    tmp.write_text(nuevo, encoding="utf-8")
    os.replace(tmp, ruta)


def desplazar_coords(coords, d_lon: float, d_lat: float):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0] + d_lon, 15), round(coords[1] + d_lat, 15)]
    return [desplazar_coords(c, d_lon, d_lat) for c in coords]


def extraer_puntos(coords, acc: list):
    if not coords:
        return
    if isinstance(coords[0], (int, float)):
        acc.append((coords[0], coords[1]))
    else:
        for c in coords:
            extraer_puntos(c, acc)


def centroide_geom(geom: dict):
    pts = []
    extraer_puntos(geom.get("coordinates", []), pts)
    if not pts:
        return None
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def dentro_bbox(pt, bbox) -> bool:
    return pt is not None and bbox[0] <= pt[0] <= bbox[2] and bbox[1] <= pt[1] <= bbox[3]


def main():
    # 1. Leer Combinado_3.js para ubicar la fracción y su bounding box
    ruta_comb = LAYERS_DIR / "Combinado_3.js"
    pref_c, data_c, suf_c = leer_js_geojson(ruta_comb)

    lotes_idx = []
    pts_frac = []
    for i, ft in enumerate(data_c["features"]):
        lid = str(ft.get("properties", {}).get("ID", ""))
        if lid.startswith(f"{CODIGO}-"):
            lotes_idx.append(i)
            extraer_puntos(ft["geometry"]["coordinates"], pts_frac)

    if not lotes_idx:
        print(f"[ERROR] No se encontraron lotes con ID '{CODIGO}-*' en Combinado_3.js.")
        return

    lat_ref = sum(p[1] for p in pts_frac) / len(pts_frac)
    if ORIGEN and DESTINO:
        d_lat = DESTINO[0] - ORIGEN[0]
        d_lon = DESTINO[1] - ORIGEN[1]
    else:
        d_lat = DESPLAZAR_NORTE_M / 110780.0
        d_lon = DESPLAZAR_ESTE_M / (111320.0 * math.cos(math.radians(lat_ref)))

    if abs(d_lat) < 1e-12 and abs(d_lon) < 1e-12:
        print("[AVISO] El desplazamiento es 0. Configura ORIGEN/DESTINO o los metros.")
        return

    margen = 0.0005  # ~50m alrededor de los lotes para detectar manzanas/etiquetas
    bbox = (
        min(p[0] for p in pts_frac) - margen,
        min(p[1] for p in pts_frac) - margen,
        max(p[0] for p in pts_frac) + margen,
        max(p[1] for p in pts_frac) + margen,
    )

    print(f"Fracción {CODIGO}: {len(lotes_idx)} lotes encontrados.")
    print(f"Desplazamiento: dLon={d_lon:.8f}, dLat={d_lat:.8f}")

    # Mover lotes en Combinado_3.js
    for i in lotes_idx:
        g = data_c["features"][i]["geometry"]
        g["coordinates"] = desplazar_coords(g["coordinates"], d_lon, d_lat)
    guardar_js_geojson(ruta_comb, pref_c, data_c, suf_c)
    print(f"  [OK] Combinado_3.js ({len(lotes_idx)} lotes movidos)")

    # 2. Mover las otras 5 capas sincronizadas
    otras_capas = [
        ("MANZANAS_7.js", lambda ft: dentro_bbox(centroide_geom(ft["geometry"]), bbox)),
        ("FRACCION_0.js", lambda ft: dentro_bbox(centroide_geom(ft["geometry"]), bbox)),
        ("fraccion_5.js", lambda ft: str(ft.get("properties", {}).get("FRACCION", "")) == CODIGO),
        ("FRACCIONcopiar_4.js", lambda ft: str(ft.get("properties", {}).get("FRACCION", "")) == CODIGO),
        ("NOMBREFRACCION_6.js", lambda ft: dentro_bbox(centroide_geom(ft["geometry"]), bbox)),
    ]

    for nombre_js, filtro in otras_capas:
        ruta = LAYERS_DIR / nombre_js
        if not ruta.exists():
            print(f"  [OMITIDO] No existe {nombre_js}")
            continue
        pref, data, suf = leer_js_geojson(ruta)
        movidos = 0
        for ft in data["features"]:
            if ft.get("geometry") and filtro(ft):
                ft["geometry"]["coordinates"] = desplazar_coords(ft["geometry"]["coordinates"], d_lon, d_lat)
                movidos += 1
        if movidos:
            guardar_js_geojson(ruta, pref, data, suf)
            print(f"  [OK] {nombre_js} ({movidos} elemento(s) movido(s))")
        else:
            print(f"  [AVISO] {nombre_js}: no se encontró ningún elemento de la fracción {CODIGO}")

    print("\nListo. Recarga index.html (Ctrl + F5) para verificar el ajuste.")


if __name__ == "__main__":
    main()