# Expedientes destacados · Senado

App estática que muestra los expedientes legislativos destacados con trámite
pendiente en el Congreso: tarjetas por expediente, ficha con los datos de la
planilla (giro, reuniones de comisión, dictamen, media sanción) e informes de
análisis en subpáginas dedicadas.

No usa framework ni build step para el front: es HTML/CSS/JS plano, servido
como sitio estático (funciona en GitHub Pages o abriendo `index.html` con un
server local).

## Estructura

```
data/source/                    fuentes crudas (no se editan a mano en el repo final)
  Pendientes destacados en el Congreso.xlsx   planilla curada, una fila por expediente
  bloques/                      senadores (xlsx) y diputados (csv) con su bloque político
  informes/*.md                 informes de análisis por expediente

scripts/build_data.py           script que cruza todo y genera los datos de la app

assets/data/expedientes.js      datos de tarjetas/modal (window.EXPEDIENTES)
assets/data/bloques.js          listado de legisladores y bloque (window.BLOQUES)
assets/css/style.css            estilos (paleta institucional del Senado + Montserrat)
assets/js/app.js                grilla, filtros, buscador y modal

informes/{slug}.html            una subpágina estática por expediente con informe
                                 (generada por el script, no se edita a mano)

index.html                      vista principal
```

## Cómo actualizar los datos

Cuando cambie la planilla o se agreguen/actualicen informes:

1. Reemplazar el archivo en `data/source/Pendientes destacados en el Congreso.xlsx`
   (mismo nombre, mismas columnas: Expediente, Autor, N°, Cámara de origen,
   Cámara en la que se encuentra, Giro 1/2/3, Reuniones de comisión, Dictamen,
   Resultados 1/2 sanción, Observaciones, Informe).
   - La columna **N°** debe tener el hipervínculo real al expediente
     (`.../PE/PL` → código `PE-N/26`, `.../CD/PL` → código `CD-N/26`,
     `.../S/PL` → código `S-N/26`, cualquier otro link, ej. hcdn.gob.ar →
     todavía no tiene expediente propio en el Senado).
   - La columna **Informe** debe tener como texto el mismo nombre que el
     archivo `.md` del informe (sin la extensión), y el link al Google Doc
     original.
   - Cuando un expediente acumula varios proyectos de distintos autores sobre
     el mismo tema (ej. Biocombustibles), las columnas **Autor** y **N°**
     pueden traer varias líneas separadas por salto de línea (una por
     proyecto, en el mismo orden). El script toma la primera línea de N°
     como código principal de la tarjeta y el resto queda listado en el
     modal como "Otros expedientes acumulados".
   - Si una celda de **Reuniones de comisión** tiene varias fechas con links
     distintos (Excel solo permite uno por celda), agregar el detalle real
     a mano en `REUNIONES_LINKS_OVERRIDE` dentro de `build_data.py` (clave =
     slug del expediente, valor = diccionario fecha → link tal como aparece
     en la celda). Las fechas que no estén en el override comparten el único
     link de la celda.
2. Agregar/actualizar los `.md` de informes en `data/source/informes/`. El
   nombre del archivo (sin `.md`) tiene que coincidir exactamente con el
   texto de la columna Informe de la planilla para esa fila.
   - No hace falta que todos los informes tengan la misma estructura de
     secciones: el script respeta los encabezados Markdown tal cual vienen
     en cada archivo, en el orden en que aparecen.
   - Si el insumo de un informe no es un Google Doc propio sino un documento
     de terceros (PDF, informe ajeno, etc. — como pasó con Hojarasca), **no
     se sube ni se embebe el archivo original** para evitar problemas de
     derecho de autor. En su lugar se escribe a mano un `.md` con un resumen
     adaptado y reescrito (fiel al contenido, sin copiarlo literalmente) y se
     aclara la fuente en el propio texto. El caso de Hojarasca está resuelto
     a mano en `build_data.py` (buscar `Hojarasca` en el script, que mapea la
     fila aunque la celda "Informe" de la planilla esté vacía); para otro
     expediente en la misma situación hay que agregar una regla equivalente.
3. (Opcional) Actualizar `data/source/bloques/Senadores 2026.xlsx` y
   `data/source/bloques/diputados.csv` si cambia la composición de bloques.
   Hoy este dato se genera en `assets/data/bloques.js` pero todavía no se
   cruza con firmantes de dictámenes o votos individuales porque la planilla
   de expedientes no trae ese detalle fila por fila — queda listo para
   usarse el día que se sume esa información.
4. Correr el script:

   ```bash
   pip install -r requirements.txt
   python scripts/build_data.py
   ```

   Esto regenera `assets/data/expedientes.js`, `assets/data/bloques.js` y
   todas las páginas en `informes/*.html` (las pisa por completo, no hace
   falta borrar nada a mano).
5. Revisar los cambios (`git diff`) y commitear.

## Ver la app localmente

Como usa `fetch`-free `<script>` tags para los datos, alcanza con abrir
`index.html` directo en el navegador. Si preferís servirlo (recomendado para
que los links relativos a `informes/` se comporten igual que en producción):

```bash
python -m http.server 8000
```

y abrir `http://localhost:8000`.
