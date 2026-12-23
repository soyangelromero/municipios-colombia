"""Plantillas HTML del sitio: esqueleto común y fragmentos reutilizables.

Sin motor de plantillas: funciones que devuelven texto, con todo valor externo escapado. Cada
página conoce su `raiz` (la ruta relativa hasta la carpeta del sitio, por ejemplo «../../»), así
el sitio funciona igual en un dominio propio o en una subcarpeta (GitHub Pages).
"""

import json
from dataclasses import dataclass
from html import escape

SEMAFORO_TEXTO = {"verde": "Alto", "amarillo": "Medio", "rojo": "Bajo"}


@dataclass(frozen=True)
class Pagina:
    ruta: str  # relativa a la raíz del sitio, termina en «/» o en «.html»
    titulo: str
    descripcion: str
    contenido: str
    scripts: tuple[str, ...] = ()
    clase: str = ""
    imagen: str = ""  # ruta (desde la raíz del sitio) de la imagen para redes sociales
    titulo_seo: str = (
        ""  # título completo de la pestaña y de los buscadores (si no, «titulo · sitio»)
    )
    jsonld: tuple[dict, ...] = ()  # datos estructurados (schema.org)
    indexar: bool = True  # False: la página lleva noindex (por ejemplo, la 404)

    @property
    def raiz(self) -> str:
        """'' en la raíz, '../' en 'ranking/', '../../' en 'm/slug/'."""
        profundidad = self.ruta.rstrip("/").count("/") + (1 if self.ruta.endswith("/") else 0)
        return "../" * profundidad


def documento(pagina: Pagina, sitio: dict) -> str:
    raiz = pagina.raiz
    url = sitio["url_base"] + pagina.ruta.removesuffix("index.html")
    titulo = pagina.titulo_seo or (
        f"{pagina.titulo} · {sitio['nombre']}"
        if pagina.titulo != sitio["nombre"]
        else pagina.titulo
    )
    # Sin foto propia, las redes y los buscadores usan la imagen de marca (1200 x 630).
    imagen = sitio["url_base"] + (pagina.imagen or "assets/img/og.jpg")
    medidas = (
        ""
        if pagina.imagen
        else '\n<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">'
    )
    og_imagen = (
        f'<meta property="og:image" content="{escape(imagen)}">{medidas}\n'
        f'<meta property="og:image:alt" content="{escape(sitio["nombre"])}">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{escape(titulo)}">\n'
        f'<meta name="twitter:image" content="{escape(imagen)}">'
    )
    verificacion = (
        f'<meta name="google-site-verification" content="{escape(sitio["google_verificacion"])}">\n'
        if sitio.get("google_verificacion")
        else ""
    )
    robots = "" if pagina.indexar else '<meta name="robots" content="noindex, follow">\n'
    datos_estructurados = "".join(
        '<script type="application/ld+json">'
        + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        + "</script>\n"
        for d in pagina.jsonld
    )
    scripts = "".join(
        f'<script type="module" src="{raiz}assets/js/{escape(s)}"></script>' for s in pagina.scripts
    )
    # La página 404 se sirve en cualquier URL inexistente: sus rutas relativas parten de la base.
    base = f'<base href="{escape(sitio["url_base"])}">\n' if pagina.ruta == "404.html" else ""
    fecha = "/".join(reversed(sitio["actualizado"][:10].split("-")))
    return f"""<!doctype html>
<html lang="{sitio["idioma"]}" data-tema="claro">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{base}<title>{escape(titulo)}</title>
<meta name="description" content="{escape(pagina.descripcion)}">
<link rel="canonical" href="{escape(url)}">
{verificacion}{robots}<meta property="og:type" content="website">
<meta property="og:locale" content="es_CO">
<meta property="og:site_name" content="{escape(sitio["nombre"])}">
<meta property="og:title" content="{escape(titulo)}">
<meta property="og:description" content="{escape(pagina.descripcion)}">
<meta property="og:url" content="{escape(url)}">
{og_imagen}
<meta name="theme-color" content="#eef2f0">
<meta name="raiz" content="{raiz}">
{datos_estructurados}
<link rel="icon" href="{raiz}assets/img/icono.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{raiz}assets/img/icono-180.png">
<link rel="preload" href="{raiz}assets/fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin>
<script>var d=document.documentElement;d.classList.add('js');try{{var t=localStorage.getItem('tema');if(t==='claro'||t==='oscuro')d.dataset.tema=t}}catch(e){{}}</script>
<link rel="stylesheet" href="{raiz}assets/css/tokens.css">
<link rel="stylesheet" href="{raiz}assets/css/base.css">
<link rel="stylesheet" href="{raiz}assets/css/componentes.css">
<link rel="stylesheet" href="{raiz}assets/css/editorial.css">
<link rel="stylesheet" href="{raiz}assets/css/carta.css">
</head>
<body class="{escape(pagina.clase)}">
<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">
  <symbol id="i-lupa" viewBox="0 0 20 20"><circle cx="9" cy="9" r="5"/><path d="m13 13 4 4"/></symbol>
</svg>
<a class="saltar" href="#contenido">Saltar al contenido</a>
<header class="top">
  <a class="top__marca" href="{raiz}" aria-label="{escape(sitio["nombre"])}, inicio">
    <img class="logo" src="{raiz}assets/img/icono.svg" width="30" height="30" alt="">
    <span class="top__nombre"><b>Municipios</b> <span>Colombia</span></span>
  </a>
  <nav class="top__nav" aria-label="Principal">
    <a href="{raiz}ranking/">Ranking</a>
    <a href="{raiz}comparar/">Comparar</a>
    <a class="top__extra" href="{raiz}metodologia/">Cómo se mide</a>
    <a class="top__extra" href="{raiz}acerca/#contacto">Contacto</a>
    <button type="button" class="top__tema" data-tema-boton hidden
      aria-label="Cambiar entre modo oscuro y claro"><svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true"><circle cx="10" cy="10" r="7.2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M10 2.8a7.2 7.2 0 0 1 0 14.4z" fill="currentColor"/></svg></button>
    <details class="top__menu"><summary>Más</summary>
      <div><a href="{raiz}metodologia/">Cómo se mide</a><a href="{raiz}fuentes/">Fuentes</a><a href="{raiz}acerca/#contacto">Contacto</a></div>
    </details>
  </nav>
</header>
<main id="contenido" class="contenedor">
{pagina.contenido}
</main>
<footer class="pie">
  <div class="pie__fila contenedor">
    <div class="pie__contacto">
      <p class="lede sm">¿Trabajas en una alcaldía o encuentras un dato equivocado? Escríbenos y lo corregimos con su fuente.</p>
      <a class="pill pill--claro" href="{raiz}acerca/#contacto">Contacto</a>
    </div>
    <nav class="pie__enlaces" aria-label="Pie de página">
      <a href="{raiz}metodologia/">Metodología</a>
      <a href="{raiz}fuentes/">Fuentes</a>
      <a href="{raiz}acerca/">Acerca y privacidad</a>
      <a href="{escape(sitio["repositorio"])}">Código abierto (MIT)</a>
      <a href="{escape(sitio["repositorio"])}/issues/new/choose">Reportar un error</a>
    </nav>
    <p class="mono pie__fecha">Datos actualizados el {fecha}.</p>
    <p class="pie__credito">Creado y mantenido por <a href="mailto:{escape(sitio["correo"])}">Angel Romero</a>.</p>
  </div>
</footer>
<script type="module" src="{raiz}assets/js/tema.js"></script>
<script type="module" src="{raiz}assets/js/busqueda.js"></script>
{scripts}
</body>
</html>
"""


def semaforo(color: str | None, valor: float | None = None) -> str:
    if color is None:
        return '<span class="semaforo semaforo--sin">Sin índice</span>'
    numero = "" if valor is None else f"{valor:.1f}".replace(".", ",") + " · "
    return f'<span class="semaforo semaforo--{color}">{numero}{SEMAFORO_TEXTO[color]}</span>'


TRAMOS = ((40, "e1"), (50, "e2"), (60, "e3"), (70, "e4"), (101, "e5"))


def tramo(valor: float | None) -> str:
    if valor is None:
        return "sin"
    return next(t for limite, t in TRAMOS if valor < limite)


def regla(
    valor: float | None, etiqueta: str, pares: float | None = None, escala: bool = False
) -> str:
    """Regla 0-100 con el valor y una marca en el promedio de sus pares.

    Con `escala` muestra de fondo los cinco tramos de color; sin ella, se llena hasta el valor.
    """
    if valor is None:
        return '<span class="regla regla--vacia">Sin dato</span>'
    marca_pares = (
        f'<i class="regla__pares" style="left:{pares:.1f}%"></i>' if pares is not None else ""
    )
    texto_pares = f"; promedio de sus pares, {_dec(pares)}" if pares is not None else ""
    return (
        f'<span class="regla{" regla--escala" if escala else ""}" style="--v:{valor:.1f}%;'
        f'--c:var(--escala-{tramo(valor)})" role="img" aria-label="{escape(etiqueta)}: {_dec(valor)} de 100{texto_pares}">'
        f'{marca_pares}<i class="regla__valor" style="left:{valor:.1f}%"></i></span>'
    )


def barra(puntaje: float | None, etiqueta: str = "") -> str:
    """Barra horizontal 0-100 con su valor (o «sin dato»)."""
    if puntaje is None:
        return '<span class="barra barra--vacia" title="Sin dato">sin dato</span>'
    color = "rojo" if puntaje < 40 else "verde" if puntaje >= 70 else "amarillo"
    texto = f"{puntaje:.0f}"
    return (
        f'<span class="barra" role="img" aria-label="{escape(etiqueta)} {texto} de 100">'
        f'<span class="barra__relleno barra__relleno--{color}" style="width:{max(puntaje, 1):.1f}%"></span>'
        f'<span class="barra__valor">{texto}</span></span>'
    )


def color_puntaje(valor: float | None) -> str | None:
    """Color del semáforo para un puntaje 0-100 (mismos cortes que el índice)."""
    if valor is None:
        return None
    return "rojo" if valor < 40 else "verde" if valor >= 70 else "amarillo"


def _dec(valor: float, decimales: int = 1) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def bar2(puntaje: float | None, color: str | None = None, etiqueta: str = "") -> str:
    """Barra fina (10 px) que crece de izquierda a derecha según el puntaje."""
    if puntaje is None:
        return '<span class="bar2 bar2--vacio" title="Sin dato"></span>'
    color = color or color_puntaje(puntaje)
    return (
        f'<span class="bar2" role="img" aria-label="{escape(etiqueta)} {_dec(puntaje)} de 100">'
        f'<i class="bar2__f bar2__f--{color}" style="width:{max(puntaje, 1):.1f}%"></i></span>'
    )


def kpi(etiqueta: str, valor: str, detalle: str = "", color: str | None = None) -> str:
    """Tarjeta de dato: etiqueta, valor grande y una línea de contexto con su fuente."""
    clase = f" kpi__valor--{color}" if color else ""
    detalle_html = f'<p class="kpi__detalle">{detalle}</p>' if detalle else ""
    return (
        f'<div class="kpi"><p class="kpi__etiqueta">{escape(etiqueta)}</p>'
        f'<p class="kpi__valor{clase}">{valor}</p>{detalle_html}</div>'
    )


def sin_dato(texto: str, buscado: str = "") -> str:
    """Aviso rojo de dato faltante (con dónde se buscó, si se indica)."""
    extra = f' <span class="nd-red__donde">{escape(buscado)}</span>' if buscado else ""
    return f'<p class="nd-red"><span class="nd-red__ico" aria-hidden="true">!</span>Sin dato de {escape(texto)}.{extra}</p>'


def miga(raiz: str, pasos: list[tuple[str, str]]) -> str:
    """Migas de pan: [(ruta relativa a la raíz o '', texto)]; el último no es enlace."""
    partes = [f'<a href="{raiz}{ruta}">{escape(t)}</a>' for ruta, t in pasos[:-1]]
    partes.append(f'<span aria-current="page">{escape(pasos[-1][1])}</span>')
    return f'<nav class="miga" aria-label="Ruta">{" / ".join(partes)}</nav>'
