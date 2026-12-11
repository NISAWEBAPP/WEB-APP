#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Actualizador automático de capas para el Mapa Web (GitHub Pages).
Lee archivos *.json colocados en la carpeta "nuevas_fracciones/" e inserta
automáticamente la nueva fracción en los 6 archivos dentro de "layers/":
  1. layers/fraccion_5.js
  2. layers/FRACCIONcopiar_4.js
  3. layers/NOMBREFRACCION_6.js
  4. layers/FRACCION_0.js
  5. layers/MANZANAS_7.js
  6. layers/Combinado_3.js

Sin dependencias externas (usa únicamente la biblioteca estándar de Python 3).
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LAYERS_DIR = BASE_DIR / "layers"
INBOX_DIR = BASE_DIR / "nuevas_fracciones"
PROCESSED_DIR = INBOX_DIR / "procesados"


def insertar_en_array_features(texto: str, bloque_item: str, estilo_compacto: bool = False) -> str:
    """
    Inserta `bloque_item` (uno o varios objetos Feature separados por coma, SIN coma inicial)
    justo antes del cierre `]` del array `features` al final del archivo JS.
    Detecta automáticamente si el elemento previo ya tiene coma final (trailing comma) o no.
    """
    # Buscar el último `]` del archivo (el que cierra `features: [ ... ]`)
    idx_close = texto.rfind("]")
    if idx_close == -1:
        raise ValueError("No se encontró el cierre ']' del array 'features'.")

    antes = texto[:idx_close]
    despues = texto[idx_close:]

    # Limpiar espacios en blanco y espacios no separables (\u00a0) al final de `antes`
    antes_limpio = antes.rstrip(" \t\r\n\u00a0")

    # Verificar si el array está vacío (termina en `[`) o si ya tiene una coma final
    if antes_limpio.endswith("["):
        separador = "" if estilo_compacto else "\n"
    elif antes_limpio.endswith(","):
        separador = "" if estilo_compacto else "\n"
    else:
        separador = "," if estilo_compacto else ",\n"

    if estilo_compacto:
        return antes_limpio + separador + bloque_item.strip() + despues
    else:
        # Preservar la indentación original del cierre `]`
        salto = "\n"
        # Extraer indentación del `]` si existía en la línea original
        ultimo_nl = antes.rfind("\n")
        if ultimo_nl != -1:
            indent_cierre = antes[ultimo_nl + 1:].replace("\u00a0", "")
        else:
            indent_cierre = "  "
        return antes_limpio + separador + bloque_item.rstrip() + salto + indent_cierre + despues


def construir_fraccion_5(paq: dict) -> str:
    obj = {
        "type": "Feature",
        "properties": {
            "FRACCION": str(paq["codigo"]),
            "DISTRITO": paq["distrito"],
            "DEPARTAMENTO": paq["departamento"],
        },
        "geometry": {
            "type": "Point",
            "coordinates": paq["punto"],
        },
    }
    raw = json.dumps(obj, indent=2, ensure_ascii=False)
    return "\n".join("    " + line for line in raw.splitlines())


def construir_fraccion_copiar_4(paq: dict) -> str:
    lon, lat = paq["punto"]
    codigo = str(paq["codigo"])
    nombre = paq["nombre"]
    return (
        "    {\n"
        '      type: "Feature",\n'
        "      properties: {\n"
        f'        FRACCION: "{codigo}",\n'
        f'        "FRACCIONES_Código - Nombre de Fracción": "{nombre}",\n'
        "      },\n"
        "      geometry: {\n"
        '        type: "Point",\n'
        f"        coordinates: [{lon}, {lat}],\n"
        "      },\n"
        "    },"
    )


def construir_nombre_fraccion_6(paq: dict) -> str:
    lon, lat = paq["punto"]
    nombre = paq["nombre"]
    return (
        "    {\n"
        '      type: "Feature",\n'
        f'      properties: {{ NAME: "{nombre}" }},\n'
        "      geometry: {\n"
        '        type: "Point",\n'
        f"        coordinates: [{lon}, {lat}],\n"
        "      },\n"
        "    },"
    )


def construir_fraccion_0(paq: dict) -> str:
    nombre = paq["nombre"]
    coords_lines = ",\n".join(f"              [{c[0]}, {c[1]}]" for c in paq["perimetro"])
    return (
        "    {\n"
        '      type: "Feature",\n'
        "      properties: {\n"
        f'        "FRACCIONES_Código - Nombre de Fracción": "{nombre}",\n'
        "      },\n"
        "      geometry: {\n"
        '        type: "MultiPolygon",\n'
        "        coordinates: [\n"
        "          [\n"
        "            [\n"
        f"{coords_lines},\n"
        "            ],\n"
        "          ],\n"
        "        ],\n"
        "      },\n"
        "    },"
    )


def construir_manzanas_7(paq: dict, es_multilinea: bool) -> str:
    if not es_multilinea:
        bloques = []
        for mz in paq["manzanas"]:
            ft = {
                "type": "Feature",
                "properties": {"id": str(mz["id"])},
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": [[mz["coordenadas"]]],
                },
            }
            bloques.append(json.dumps(ft, separators=(",", ":"), ensure_ascii=False))
        return ",".join(bloques)
    else:
        bloques = []
        for mz in paq["manzanas"]:
            coords_lines = ",\n".join(f"              [{c[0]}, {c[1]}]" for c in mz["coordenadas"])
            bloques.append(
                "    {\n"
                '      type: "Feature",\n'
                f'      properties: {{ id: "{mz["id"]}" }},\n'
                "      geometry: {\n"
                '        type: "MultiPolygon",\n'
                "        coordinates: [\n"
                "          [\n"
                "            [\n"
                f"{coords_lines},\n"
                "            ],\n"
                "          ],\n"
                "        ],\n"
                "      },\n"
                "    },"
            )
        return "\n".join(bloques)


def construir_combinado_3(paq: dict) -> str:
    bloques = []
    for lt in paq["lotes"]:
        ft = {
            "type": "Feature",
            "properties": {
                "ID": str(lt["ID"]),
                "Manzana": str(lt["Manzana"]),
                "Lote": str(lt["Lote"]),
                "Superficie": str(lt["Superficie"]),
                "Lados": lt.get("Lados"),
                "Estado": lt.get("Estado", "Libre"),
                "Cuota": lt.get("Cuota", "0 Gs."),
                "Total": lt.get("Total", "0 Gs."),
                "Descuento": lt.get("Descuento", "50%"),
                "Contado": lt.get("Contado", "0 Gs."),
                "Entrega": lt.get("Entrega", None),
                "FALSE": None,
                "ID 3": None,
                "field_11": None,
                "✅ EXITO": None,
            },
            "geometry": {
                "type": "MultiPolygon",
                "coordinates": [[lt["coordenadas"]]],
            },
        }
        raw = json.dumps(ft, indent=1, ensure_ascii=False)
        bloques.append("\n".join("  " + line for line in raw.splitlines()))
    return ",\n".join(bloques)


def ya_existe_en_texto(texto: str, patron_regex: str) -> bool:
    return re.search(patron_regex, texto) is not None


def procesar_paquete(ruta_json: Path) -> bool:
    print(f"\n============================================================")
    print(f"Procesando paquete: {ruta_json.name}")
    print(f"============================================================")

    with open(ruta_json, "r", encoding="utf-8") as f:
        paq = json.load(f)

    codigo = str(paq["codigo"])
    nombre = paq["nombre"]
    primer_id_lote = str(paq["lotes"][0]["ID"]) if paq.get("lotes") else f"{codigo}-1-1"

    print(f"  Fracción : {nombre} (Código {codigo})")
    print(f"  Ubicación: {paq['distrito']}, {paq['departamento']}")
    print(f"  Manzanas : {len(paq['manzanas'])} | Lotes/Polígonos: {len(paq['lotes'])}")

    archivos_plan = [
        (
            "fraccion_5.js",
            rf'"FRACCION"\s*:\s*"{re.escape(codigo)}"',
            lambda txt: insertar_en_array_features(txt, construir_fraccion_5(paq), estilo_compacto=False),
        ),
        (
            "FRACCIONcopiar_4.js",
            rf'(?:"?FRACCION"?\s*:\s*"{re.escape(codigo)}"|"{re.escape(nombre)}")',
            lambda txt: insertar_en_array_features(txt, construir_fraccion_copiar_4(paq), estilo_compacto=False),
        ),
        (
            "NOMBREFRACCION_6.js",
            rf'"{re.escape(nombre)}"',
            lambda txt: insertar_en_array_features(txt, construir_nombre_fraccion_6(paq), estilo_compacto=False),
        ),
        (
            "FRACCION_0.js",
            rf'"{re.escape(nombre)}"',
            lambda txt: insertar_en_array_features(txt, construir_fraccion_0(paq), estilo_compacto=False),
        ),
        (
            "MANZANAS_7.js",
            # Comprobar por la primera coordenada exacta de la primera manzana
            re.escape(f"{paq['manzanas'][0]['coordenadas'][0][0]:.8f}") if paq.get("manzanas") else "__NUNCA__",
            lambda txt: insertar_en_array_features(
                txt,
                construir_manzanas_7(paq, es_multilinea=(txt.count("\n") > 10)),
                estilo_compacto=(txt.count("\n") <= 10),
            ),
        ),
        (
            "Combinado_3.js",
            rf'"ID"\s*:\s*"{re.escape(primer_id_lote)}"',
            lambda txt: insertar_en_array_features(txt, construir_combinado_3(paq), estilo_compacto=False),
        ),
    ]

    cambios_realizados = 0
    for nombre_archivo, patron_dup, fn_actualizar in archivos_plan:
        ruta_js = LAYERS_DIR / nombre_archivo
        if not ruta_js.exists():
            print(f"  [AVISO] No se encontró {ruta_js} -> se omite.")
            continue

        contenido = ruta_js.read_text(encoding="utf-8")

        if ya_existe_en_texto(contenido, patron_dup):
            print(f"  [OMITIDO] {nombre_archivo}: la fracción {codigo} ya estaba cargada.")
            continue

        nuevo_contenido = fn_actualizar(contenido)

        # Escritura atómica segura (escribe temporal y luego reemplaza)
        ruta_tmp = ruta_js.with_suffix(".js.tmp")
        ruta_tmp.write_text(nuevo_contenido, encoding="utf-8")
        os.replace(ruta_tmp, ruta_js)

        print(f"  [OK] {nombre_archivo} actualizado correctamente.")
        cambios_realizados += 1

    # Mover el JSON procesado a nuevas_fracciones/procesados/
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    destino = PROCESSED_DIR / ruta_json.name
    shutil.move(str(ruta_json), str(destino))
    print(f"  -> Paquete movido a: nuevas_fracciones/procesados/{ruta_json.name}")
    return cambios_realizados > 0


def main():
    print("============================================================")
    print("   ACTUALIZADOR AUTOMÁTICO DE PLANOS (NISA / WEB-APP)")
    print("============================================================")

    if not LAYERS_DIR.exists():
        print(f"\n[ERROR] No se encontró la carpeta 'layers/' en: {BASE_DIR}")
        print("Asegúrate de colocar 'agregar_fraccion.py' y 'actualizar_mapa.bat'")
        print("en la carpeta raíz de tu repositorio (al mismo nivel que 'index.html' y 'layers/').")
        sys.exit(1)

    INBOX_DIR.mkdir(exist_ok=True)
    PROCESSED_DIR.mkdir(exist_ok=True)

    paquetes = sorted(INBOX_DIR.glob("*.json"))
    if not paquetes:
        print(f"\nNo hay archivos .json nuevos en: {INBOX_DIR}")
        print("Guarda el archivo .json que te entregue Gemini dentro de 'nuevas_fracciones/'")
        print("y vuelve a ejecutar 'actualizar_mapa.bat'.")
        return

    print(f"\nSe encontraron {len(paquetes)} paquete(s) nuevo(s) para cargar.")
    for ruta_json in paquetes:
        try:
            procesar_paquete(ruta_json)
        except Exception as e:
            print(f"\n[ERROR] Falló al procesar {ruta_json.name}: {e}")
            sys.exit(1)

    print("\n============================================================")
    print("¡LISTO! Ya puedes abrir index.html para revisar el mapa")
    print("y luego hacer Commit + Push desde GitHub Desktop o VS Code.")
    print("============================================================")


if __name__ == "__main__":
    main()
