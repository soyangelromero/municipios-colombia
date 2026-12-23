# Arquitectura

```
          (tu PC o GitHub Actions)                                 (hosting)
 datos.gov.co ─┐
 DANE / DNP  ──┤   pipeline/ (Python + Scrapling)                web/  (estático)
 SUI / INS   ──┼─► descargar → normalizar → indicadores ──►  ├─ index.html, m/<slug>/…  (HTML generado)
 webs alcaldías┤   → índice → exportar JSON/HTML/SVG            ├─ data/*.json             (datos generados)
 CSV manuales ─┘                                                ├─ assets/ css, js, img    (escritos a mano)
                                                                └─ api/*.php ─► SQLite (fuera de web/)
```

## Principios

1. **El hosting solo sirve archivos.** Todo el cálculo pesado ocurre antes, en el pipeline. El sitio funciona en cualquier hosting compartido o en un servicio de páginas estáticas.
2. **Sin frameworks ni compilación en la web.** HTML semántico, CSS con tokens y módulos ES nativos. PHP solo para recibir formularios.
3. **Las cifras se escriben en el HTML.** Las páginas por municipio son legibles sin JavaScript. El JS solo agrega interactividad: buscador, mapa, comparador y modo historia.
4. **Cada cifra tiene fuente.** El pipeline nunca produce un número sin `periodo` ni `fuente` (ver [modelo-de-datos.md](modelo-de-datos.md)).
5. **Reproducible.** Con el mismo código y las mismas descargas en caché, el resultado es idéntico.

## Pipeline (`pipeline/municipios/`)

| Módulo | Responsabilidad |
|---|---|
| `comun/socrata.py` | Cliente de datos.gov.co: paginación, caché en disco, token opcional, transporte inyectable para pruebas. |
| `comun/modelos.py` | Tipos de datos compartidos: `Fuente`, `Municipio`, `Observacion`. |
| `comun/textos.py` | Slugs y nombres legibles (de `SAN ANDRÉS DE TUMACO` a `San Andrés de Tumaco`). |
| `comun/registro.py` | Lee `config/fuentes.toml`. |
| `fuentes/<nombre>.py` | Una fuente por módulo: `descargar()` (con red) + `normalizar()` (función pura, probada). |
| `comun/geometria.py` | Geometría plana mínima: Douglas-Peucker, áreas, cajas. Sin dependencias. |
| `exportar/mapa_svg.py` | Convierte contornos en SVG: un `<path>` por entidad, coordenadas relativas, recuadros y paneles. |
| `exportar/mapas.py` | Arma el mapa nacional (departamentos) y uno por departamento (municipios). |
| `cli.py` | Punto de entrada: `python -m municipios …`. |

Fases siguientes: `indice/` (pares, puntajes, sensibilidad), más exportaciones (JSON, HTML, sitemap) y `relevamiento/` (transparencia con Scrapling).

## Mapas

- Fuente: MGN 2025 del DANE, en Web Mercator (la misma proyección de casi todos los mapas web).
- Al leer cada entidad se pre-simplifica a 10 m para no tener millones de puntos en memoria. Luego cada mapa se simplifica a su escala: 0,6 unidades del viewBox de 1.000 de ancho. Se descartan islotes de menos de 2 unidades², pero ninguna entidad queda sin dibujo.
- Salida en `datos/mapas/`, **versionada** (el MGN cambia una vez al año y su servidor falla a menudo). `sitio` la copia a `dist/data/mapas/`; `todo` no descarga el MGN. Para renovarla: `python -m municipios --refrescar mapas` y commit.
  - `colombia.svg` (departamentos) y `<departamento>.svg` (municipios), de entre 4 y 110 KB cada uno;
  - `colombia-municipios.svg` (todos los municipios y la retícula, unos 75 KB comprimido): la portada lo carga debajo de `colombia.svg`, así que ambos deben compartir encuadre (`tests/test_mapa_municipal.py`);
  - `index.html`, una vista previa para revisar;
  - `territorio.json`, la superficie oficial de cada municipio (no se publica).
- Cada `<path>` lleva `data-codigo` (DIVIPOLA) y `data-slug`. Los colores los pone la web con CSS. El SVG trae un estilo base con `:where()` (especificidad cero), fácil de reemplazar.
- San Andrés y Providencia va en un recuadro en el mapa nacional, con una celda por isla principal y sin cayos lejanos. En su mapa departamental, cada municipio va en su propio panel.

## Web: `web/` (fuente) y `dist/` (generado)

- **`web/`:** lo escrito a mano.
  - `assets/css/`: `tokens.css` (colores y tipografía, modo claro y oscuro), `base.css`, `componentes.css` y `editorial.css` (piezas compartidas).
  - `assets/css/carta.css`: identidad «carta geográfica» (portada, ficha, ranking, comparador, departamento y textos). Se carga al final. `historia.css` y `pedidos.css` se cargan solo cuando hacen falta.
  - Color: la escala de cinco tramos va de «tierra» a «agua» y se distingue con daltonismo rojo-verde. El amarillo de marca (`--marca`) nunca significa un puntaje.
  - `assets/js/`: módulos ES sin dependencias.
    - `comun.js`: carga de datos y formato.
    - `busqueda.js`: buscador accesible.
    - `mapa.js`: interacción de los mapas.
    - `tema.js`: cambio entre modo oscuro y claro.
    - `compartir.js`: tarjeta de imagen (canvas) para compartir una ficha.
    - `formularios.js`: envío opcional de los formularios (a PHP, GitHub o correo).
    - `inicio.js`, `departamento.js`, `ficha.js` (mapa, compartir y modo historia), `ranking.js` (orden y filtros), `tablas.js` (tablas ordenables) y `comparar.js`.
  - `assets/img/` y `assets/fonts/` (Geist y Geist Mono).
  - `api/` (fase 6): PHP 8.1+ con PDO SQLite. La configuración y la base viven en `privado/`, fuera de la carpeta pública.
- **`dist/`:** lo genera `python -m municipios sitio` y no se versiona.
  - Copia `web/`.
  - Escribe todas las páginas HTML (`exportar/portada.py` y `exportar/paginas.py`, con las cifras ya en el HTML) y los datos JSON compactos en `data/`:
    - `pais.json`: resumen de todos los municipios;
    - `m/<codigo>.json`: ficha de cada municipio;
    - `indice.json`: configuración, fichas y fuentes;
    - `mapas/*.svg`.
  - Además genera `sitemap.xml`, `robots.txt` y `404.html`.
- **Rutas relativas:** cada página conoce su profundidad (`<meta name="raiz">`), así el sitio funciona igual en un dominio propio o en una subcarpeta como GitHub Pages.
- **Mapas sin JavaScript:** se incrustan en el HTML con una regla de color por municipio. El JavaScript solo agrega el dato al pasar el cursor, la navegación y el cambio de capa.

## Despliegue

- **GitHub Pages (hoy):** el workflow `.github/workflows/pages.yml` publica `dist/` en https://soyangelromero.github.io/municipios-colombia/.
  - Corre en cada push a `main`, el día 1 de cada mes y a mano.
  - Corre el pipeline completo una vez al mes o si cambia el código de datos; si no, usa la caché.
  - Si una fuente falla o el índice cambia de golpe, protege lo publicado (`control.py`; ver [despliegue.md](despliegue.md)).
- **Hosting propio con PHP (fase 7):** se sube el contenido de `dist/` por SFTP con `.github/workflows/deploy.yml` (manual). La configuración y la base viven en `privado/`, fuera de la carpeta pública, y las credenciales en los *secrets* de GitHub, nunca en el repositorio. Paso a paso en [despliegue.md](despliegue.md).
