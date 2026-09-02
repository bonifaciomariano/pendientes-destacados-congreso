#!/usr/bin/env python3
"""
Genera los datos de la app a partir de las fuentes crudas en data/source/.

Uso:
    python scripts/build_data.py

Lee:
  - data/source/Pendientes destacados en el Congreso.xlsx  (planilla curada)
  - data/source/bloques/*.xlsx, *.csv                       (senadores/diputados y bloques)
  - data/source/informes/*.md                                (informes de análisis)

Escribe:
  - assets/data/expedientes.js   -> window.EXPEDIENTES = [...]
  - assets/data/bloques.js       -> window.BLOQUES = [...]
  - informes/{slug}.html         -> una subpágina estática por expediente con informe

Volver a correr este script cada vez que cambie la planilla o se agreguen/actualicen
informes. Es idempotente: pisa los archivos generados por completo.
"""
import csv
import html as htmllib
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import markdown
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
SOURCE_XLSX = ROOT / "data" / "source" / "Pendientes destacados en el Congreso.xlsx"
BLOQUES_DIR = ROOT / "data" / "source" / "bloques"
INFORMES_MD_DIR = ROOT / "data" / "source" / "informes"
OUT_DATA_DIR = ROOT / "assets" / "data"
OUT_INFORMES_DIR = ROOT / "informes"

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def fmt_fecha(value) -> str:
    if isinstance(value, datetime):
        return f"{value.day} {MESES[value.month - 1]} {value.year}"
    return str(value)


def clean_cell(value):
    if value is None:
        return None
    if isinstance(value, str):
        v = value.strip()
        return None if v in ("", "-") else v
    return value


def parse_codigo(numero_raw: str, link: str | None, camara_actual: str) -> dict:
    """Deriva el código de expediente a partir de la col. N° y su hipervínculo.
    Cuando la celda acumula varios expedientes (proyectos de distintos autores
    sobre el mismo tema), se toma el primero como código principal."""
    primero = str(numero_raw).split("\n")[0].strip()
    m = re.match(r"^\s*(\d+)", primero)
    n = m.group(1) if m else primero

    if link and "/PE/PL" in link:
        codigo = f"PE-{n}/26"
    elif link and "/CD/PL" in link:
        codigo = f"CD-{n}/26"
    elif link and "/S/PL" in link:
        # proyecto de origen Senado: la celda ya suele traer el código completo (S-N/AA)
        codigo = primero if primero.upper().startswith("S-") else f"S-{n}/26"
    else:
        # todavía no tiene expediente propio en el Senado (link de hcdn.gob.ar u otro)
        codigo = f"{camara_actual} · N° {n}"

    return {"codigo": codigo, "link": link}


def parse_otros_numeros(numero_raw: str) -> list:
    """Cuando la celda de N° acumula varios expedientes (proyectos de distintos
    autores sobre el mismo tema), devuelve los que no son el principal."""
    lineas = [l.strip() for l in str(numero_raw).split("\n") if l.strip()]
    return lineas[1:]


def parse_autores(autor_raw) -> str | None:
    """La col. Autor puede traer una lista con viñetas ("* Fulano") cuando hay
    varios expedientes acumulados de distintos autores sobre el mismo tema."""
    autor_raw = clean_cell(autor_raw)
    if autor_raw is None:
        return None
    if "\n" not in str(autor_raw):
        return str(autor_raw)
    lineas = [re.sub(r"^\*\s*", "", l.strip()) for l in str(autor_raw).split("\n") if l.strip()]
    return ", ".join(lineas)


# Reconoce fechas tipo d/m/aa, d/m/aaaa o dd/mm/aaaa, con un sufijo opcional entre
# paréntesis (ej. "(HSN)", "(HCDN)"), sin importar si en la celda están separadas
# por salto de línea o por un espacio.
FECHA_RE = re.compile(r"\d{1,2}/\d{1,2}/\d{2,4}(?:\s*\([^)]*\))?")

# Excel solo permite un hipervínculo por celda: cuando una celda de "Reuniones de
# comisión" trae varias fechas, todas comparten ese único link salvo que se agregue
# acá el link real de esa fecha puntual (a mano, pasado por el usuario).
REUNIONES_LINKS_OVERRIDE = {
    "salud-mental": {
        "29/4/26": "https://www.senado.gob.ar/micrositios/nota/23774/noticias",
        "12/5/26": "https://www.senado.gob.ar/micrositios/nota/23807/noticias",
        "20/5/26": "https://www.senado.gob.ar/micrositios/nota/23853/noticias",
    },
    "inviolabilidad-de-la-propiedad-privada": {
        "8/4/26 (HSN)": "https://www.senado.gob.ar/micrositios/nota/23774/noticias",
        "15/4/26 (HSN)": "https://www.senado.gob.ar/micrositios/nota/23715/noticias",
        "29/4/26 (HSN)": "https://www.senado.gob.ar/micrositios/nota/23774/noticias",
    },
    "super-rigi": {
        "3/6/26 (HCDN)": "https://www.youtube.com/watch?v=JRQyX7OMS2s",
        "10/6/26 (HCDN)": "https://www.youtube.com/watch?v=wt99OlXKpp8",
        "17/6/26 (HCDN)": "https://www.youtube.com/watch?v=KXNzEImozpE",
    },
    "lobby": {
        "3/6/26": "https://www.youtube.com/watch?v=04BtGovsg3w",
        "10/6/26": "https://www.youtube.com/watch?v=m860bXKybu4",
    },
    "reforma-ley-de-sociedades": {
        "24/6/26": "https://www.senado.gob.ar/micrositios/nota/24010/noticias",
        "11/8/26": "https://www.senado.gob.ar/micrositios/nota/24164/noticias",
        "19/8/26": "https://www.senado.gob.ar/prensa/24196/noticias",
    },
    "inocencia-fiscal-2": {
        "5/8/26": "https://www.youtube.com/watch?v=ycE_vgk9Qp0",
        "12/8/26": "https://www.youtube.com/watch?v=qyw226xlmq0",
    },
    "bcra": {
        "5/8/26": "https://www.youtube.com/watch?v=I5IXVomnDMY",
        "12/8/26": "https://www.youtube.com/watch?v=LJiWSKDWUpw",
    },
}


def parse_reuniones(cell, slug: str) -> list | None:
    """La celda puede traer varias fechas separadas por salto de línea o por un
    espacio. Por defecto todas comparten el único hipervínculo de la celda, salvo
    que haya un override con el link real de esa fecha puntual (ver
    REUNIONES_LINKS_OVERRIDE)."""
    valor, link = cell
    valor = clean_cell(valor)
    if valor is None:
        return None
    if isinstance(valor, datetime):
        fechas = [fmt_fecha(valor)]
    else:
        fechas = FECHA_RE.findall(str(valor)) or [str(valor).strip()]

    overrides = REUNIONES_LINKS_OVERRIDE.get(slug, {})
    return [{"fecha": f, "link": overrides.get(f, link)} for f in fechas]


def parse_link_cell(cell) -> dict | None:
    valor, link = cell
    valor = clean_cell(valor)
    if valor is None:
        return None
    texto = fmt_fecha(valor) if isinstance(valor, datetime) else str(valor)
    return {"texto": texto, "link": link}


def build_expedientes():
    wb = openpyxl.load_workbook(SOURCE_XLSX, data_only=True)
    ws = wb["Hoja 1"]

    informe_files = {p.stem: p for p in INFORMES_MD_DIR.glob("*.md")}

    expedientes = []
    for row in ws.iter_rows(min_row=2):
        nombre = clean_cell(row[0].value)
        if not nombre:
            continue

        autor = parse_autores(row[1].value)
        numero_cell = row[2]
        camara_origen = clean_cell(row[3].value)
        camara_actual = clean_cell(row[4].value)
        giros = [clean_cell(row[i].value) for i in (5, 6, 7)]
        giros = [g for g in giros if g]

        slug = slugify(nombre)

        reuniones = parse_reuniones(
            (row[8].value, row[8].hyperlink.target if row[8].hyperlink else None), slug
        )
        dictamen = parse_link_cell((row[9].value, row[9].hyperlink.target if row[9].hyperlink else None))
        resultado = parse_link_cell((row[10].value, row[10].hyperlink.target if row[10].hyperlink else None))
        observaciones = clean_cell(row[11].value)
        informe_titulo = clean_cell(row[12].value)
        informe_link = row[12].hyperlink.target if row[12].hyperlink else None

        codigo_info = parse_codigo(
            numero_cell.value,
            numero_cell.hyperlink.target if numero_cell.hyperlink else None,
            camara_actual,
        )
        otros_numeros = parse_otros_numeros(numero_cell.value)

        # match explícito para Hojarasca: la celda "Informe" de la planilla apunta al
        # PDF de terceros original (o está vacía), no a un Google Doc propio. Se
        # transcribió/adaptó a data/source/informes/Hojarasca.md para no redistribuir
        # el PDF ajeno ni tergiversar su contenido.
        if codigo_info["codigo"] == "CD-1/26" and "Hojarasca" in informe_files:
            informe_titulo = "Hojarasca"

        # informe: .md si el título de la col. Informe (o el match de arriba) matchea un archivo
        informe_slug = slug if informe_titulo and informe_titulo in informe_files else None

        expedientes.append(
            {
                "slug": slug,
                "nombre": nombre,
                "autor": autor,
                "codigo": codigo_info["codigo"],
                "codigo_link": codigo_info["link"],
                "otros_numeros": otros_numeros,
                "camara_origen": camara_origen,
                "camara_actual": camara_actual,
                "giros": giros,
                "reuniones": reuniones,
                "dictamen": dictamen,
                "resultado": resultado,
                "observaciones": observaciones,
                "informe_titulo": informe_titulo,
                "informe_link": informe_link,
                "informe_slug": informe_slug,
                "tiene_informe": informe_slug is not None,
            }
        )

    return expedientes


def build_bloques():
    """Lee senadores (xlsx) y diputados (csv) con su bloque político.
    No se cruza todavía con firmantes/votos individuales porque la planilla
    de expedientes no trae ese detalle fila por fila; queda listo para
    usarse cuando esa información esté disponible."""
    legisladores = []

    sen_xlsx = BLOQUES_DIR / "Senadores 2026.xlsx"
    if sen_xlsx.exists():
        wb = openpyxl.load_workbook(sen_xlsx, data_only=True)
        ws = wb.active
        headers = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
        idx = {h: i for i, h in enumerate(headers)}
        for row in ws.iter_rows(min_row=2, values_only=True):
            apellido = row[idx.get("APELLIDO")] if "APELLIDO" in idx else None
            if not apellido:
                continue
            legisladores.append(
                {
                    "camara": "Senado",
                    "apellido": apellido,
                    "nombre": row[idx.get("NOMBRE")] if "NOMBRE" in idx else None,
                    "bloque": row[idx.get("BLOQUE")] if "BLOQUE" in idx else None,
                    "provincia": row[idx.get("PROVINCIA")] if "PROVINCIA" in idx else None,
                }
            )

    dip_csv = BLOQUES_DIR / "diputados.csv"
    if dip_csv.exists():
        with open(dip_csv, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                apellido = r.get("Apellido")
                if not apellido:
                    continue
                legisladores.append(
                    {
                        "camara": "Diputados",
                        "apellido": apellido,
                        "nombre": r.get("Nombre"),
                        "bloque": r.get("Bloque"),
                        "provincia": r.get("Distrito"),
                    }
                )

    return legisladores


MD = markdown.Markdown(extensions=["tables", "sane_lists", "nl2br"])


def render_informe_md(md_path: Path) -> str:
    text = md_path.read_text(encoding="utf-8")
    MD.reset()
    return MD.convert(text)


INFORME_TEMPLATE = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo} · Informe · Expedientes destacados</title>
<link rel="stylesheet" href="../assets/css/style.css">
</head>
<body class="informe-page">
<header class="informe-header">
  <a class="volver" href="../index.html">&larr; Volver a expedientes</a>
  <h1>{titulo}</h1>
  <p class="informe-codigo">{codigo}</p>
</header>
<main class="informe-contenido">
{contenido}
</main>
</body>
</html>
"""

def build_informe_pages(expedientes):
    informe_files = {p.stem: p for p in INFORMES_MD_DIR.glob("*.md")}
    OUT_INFORMES_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_INFORMES_DIR.glob("*.html"):
        old.unlink()

    for exp in expedientes:
        if not exp["informe_slug"]:
            continue

        titulo_esc = htmllib.escape(exp["nombre"])
        codigo_esc = htmllib.escape(exp["codigo"])
        contenido = render_informe_md(informe_files[exp["informe_titulo"]])
        html_out = INFORME_TEMPLATE.format(titulo=titulo_esc, codigo=codigo_esc, contenido=contenido)

        (OUT_INFORMES_DIR / f"{exp['slug']}.html").write_text(html_out, encoding="utf-8")


def main():
    OUT_DATA_DIR.mkdir(parents=True, exist_ok=True)

    expedientes = build_expedientes()
    bloques = build_bloques()

    (OUT_DATA_DIR / "expedientes.js").write_text(
        "window.EXPEDIENTES = " + json.dumps(expedientes, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )
    (OUT_DATA_DIR / "bloques.js").write_text(
        "window.BLOQUES = " + json.dumps(bloques, ensure_ascii=False, indent=2) + ";\n",
        encoding="utf-8",
    )

    build_informe_pages(expedientes)

    n_informes = sum(1 for e in expedientes if e["tiene_informe"])
    print(f"OK: {len(expedientes)} expedientes, {n_informes} con informe, {len(bloques)} legisladores.")


if __name__ == "__main__":
    main()
