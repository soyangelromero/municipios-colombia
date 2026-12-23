"""Arma el sitio publicable en dist/: copia web/ (CSS, JS, imágenes, PHP) y genera las páginas.

dist/ no se versiona: es lo que se sube a GitHub Pages o a cualquier hosting.
"""

import hashlib
import logging
import re
import shutil
from html import escape
from pathlib import Path

from municipios.exportar import paginas, portada
from municipios.exportar.datos_web import DIR_FOTOS, DatosSitio, exportar
from municipios.exportar.plantillas import Pagina, documento

log = logging.getLogger(__name__)


# Estilos, módulos e imágenes de interfaz enlazados desde una página o desde otro módulo.
ENLACE_HTML = re.compile(r'((?:href|src)="(?:\.\./|/)*assets/(?:css|js|img)/[\w.-]+)"')
ENLACE_JS = re.compile(r"""(['"])(\.{1,2}/(?:css/|img/)?[\w-]+\.(?:js|css|svg))\1""")


def _version(destino: Path) -> str:
    """Huella de la interfaz y los datos: cambia si cambia cualquiera de sus archivos."""
    huella = hashlib.sha256()
    archivos = [a for sub in ("css", "js", "img") for a in (destino / "assets" / sub).glob("*")]
    for archivo in sorted([*archivos, *(destino / "data").glob("*.json")]):
        huella.update(archivo.name.encode() + archivo.read_bytes())
    return huella.hexdigest()[:10]


def versionar_html(html: str, version: str) -> str:
    """Añade ?v= a los archivos de interfaz.

    El servidor deja guardarlos 10 minutos: sin esto, tras publicar, una página nueva puede
    pintarse con los estilos viejos que el navegador tenía guardados.
    """
    return ENLACE_HTML.sub(rf'\1?v={version}"', html)


def versionar_js(codigo: str, version: str) -> str:
    """Lo mismo para los módulos y estilos que un módulo carga por su cuenta."""
    return ENLACE_JS.sub(rf"\1\2?v={version}\1", codigo)


def _escribir(destino: Path, pagina: Pagina, sitio: dict, version: str) -> None:
    ruta = destino / (
        pagina.ruta + "index.html" if pagina.ruta.endswith("/") or not pagina.ruta else pagina.ruta
    )
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(versionar_html(documento(pagina, sitio), version), encoding="utf-8")


def construir(datos: DatosSitio, dir_web: Path, destino: Path, origen_mapas: Path) -> int:
    """Genera dist/ completo y devuelve el número de páginas escritas."""
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in ("m", "d"):  # fichas de municipios que ya no existan no deben quedar publicadas
        shutil.rmtree(destino / viejo, ignore_errors=True)
    shutil.copytree(dir_web, destino, dirs_exist_ok=True)
    exportar(datos, destino / "data")
    _copiar_fotos(datos, destino / "assets" / "fotos")

    dir_mapas = destino / "data" / "mapas"
    shutil.rmtree(dir_mapas, ignore_errors=True)
    shutil.copytree(origen_mapas, dir_mapas, ignore=shutil.ignore_patterns("*.json"))
    lista = [
        portada.inicio(datos, dir_mapas),
        paginas.ranking(datos),
        paginas.comparar(datos),
        paginas.metodologia(datos),
        paginas.fuentes(datos),
        paginas.acerca(datos),
        paginas.no_encontrada(datos),
        *(paginas.departamento(datos, cod, dir_mapas) for cod in datos.por_departamento()),
        *(paginas.ficha(datos, codigo, dir_mapas) for codigo in datos.municipios),
    ]
    version = _version(destino)
    for modulo in (destino / "assets" / "js").glob("*.js"):
        modulo.write_text(
            versionar_js(modulo.read_text(encoding="utf-8"), version), encoding="utf-8"
        )
    for pagina in lista:
        _escribir(destino, pagina, datos.sitio, version)

    _sitemap(destino, [p.ruta for p in lista if p.ruta != "404.html"], datos.sitio)
    (destino / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages: servir tal cual
    log.info("Sitio: %d páginas → %s", len(lista), destino)
    return len(lista)


def _copiar_fotos(datos: DatosSitio, destino: Path) -> None:
    shutil.rmtree(destino, ignore_errors=True)
    destino.mkdir(parents=True)
    for codigo in datos.fotos:
        for archivo in DIR_FOTOS.glob(f"{codigo}-*.webp"):
            shutil.copy2(archivo, destino / archivo.name)


def _sitemap(destino: Path, rutas: list[str], sitio: dict) -> None:
    base = sitio["url_base"]
    urls = "".join(
        f"<url><loc>{escape(base + r)}</loc><lastmod>{sitio['actualizado'][:10]}</lastmod></url>"
        for r in rutas
    )
    (destino / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n',
        encoding="utf-8",
    )
    (destino / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {base}sitemap.xml\n", encoding="utf-8"
    )
