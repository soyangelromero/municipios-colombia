"""Contenido de cada página del sitio. Todas se generan con las cifras ya escritas en el HTML."""

import re
from html import escape
from pathlib import Path

from municipios.comun.modelos import Municipio
from municipios.exportar import formato
from municipios.exportar.aligerar import aligerar_svg
from municipios.exportar.datos_web import NOMBRES_GRUPOS, DatosSitio, url_reporte
from municipios.exportar.plantillas import (
    SEMAFORO_TEXTO,
    Pagina,
    bar2,
    barra,
    color_puntaje,
    kpi,
    miga,
    regla,
    semaforo,
    sin_dato,
    tramo,
)
from municipios.exportar.silueta import Siluetas
from municipios.fuentes.divipola import DEPARTAMENTOS
from municipios.relevamiento.criterios import CRITERIOS

# Nombre corto de cada organismo, para los enlaces «Fuente».
SIGLAS = {
    "dane_": "DANE",
    "mindefensa_": "MinDefensa",
    "pgn_": "Procuraduría",
    "mintic_": "MinTIC",
    "funcion_publica_": "Función Pública",
    "cgr_": "Contraloría (CUIPO)",
    "cce_secop1": "SECOP I",
    "cce_secop2": "SECOP II",
    "men_": "MinEducación",
    "adres_": "ADRES",
    "dnp_": "DNP",
}
CAPAS = (("indice", "Índice"), ("T", "Transparencia"), ("S", "Servicios"), ("G", "Gestión"), ("C", "Control"))  # fmt: skip

NOMBRE_CORTO = {"T": "Transparencia", "S": "Servicios", "G": "Gestión", "C": "Control"}


def sigla(clave: str) -> str:
    return next((s for prefijo, s in SIGLAS.items() if clave.startswith(prefijo)), clave)


def _fecha_corta(iso: str) -> str:
    """'2026-10-18' -> '18/10/2026'."""
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}"


def _peso(valor: float) -> str:
    """Peso en porcentaje, con un decimal solo si hace falta (30,8 pero 25)."""
    return formato.numero(valor, 0 if abs(valor - round(valor)) < 0.05 else 1)


def _num(valor: float | None, decimales: int = 1) -> str:
    return formato.numero(valor, decimales) if valor is not None else "—"


def _nota_descartados(fila: dict) -> str:
    """Avisa cuántos contratos quedaron fuera de la suma por tener un valor imposible."""
    dato = fila.get("datos", {}).get("contratos_descartados")
    if not dato:
        return ""
    n = int(dato["valor"])
    cuantos = "1 contrato" if n == 1 else f"{n} contratos"
    return f" · Sin sumar {cuantos} con un valor imposible en SECOP"


# --- piezas compartidas ---------------------------------------------------------------------
def enlaces_fuente(datos: DatosSitio, claves: list[str] | tuple[str, ...]) -> str:
    """Un enlace por organismo (dos conjuntos de ADRES dan un solo «ADRES»)."""
    por_sigla: dict[str, list] = {}
    for clave in dict.fromkeys(claves):
        if fuente := datos.fuentes.get(clave):
            por_sigla.setdefault(sigla(clave), []).append(fuente)
    enlaces = [
        f'<a href="{escape(fuentes[0].url)}" title="{escape(fuentes[0].organismo)}: '
        f'{escape("; ".join(f.titulo for f in fuentes))}" rel="noopener">{escape(s)}</a>'
        for s, fuentes in por_sigla.items()
    ]
    return " · ".join(enlaces) or "—"


def foto_img(
    datos: DatosSitio, codigo: str, raiz: str, *, primera: bool, tamanos: str, alt: str = ""
) -> str:
    """<img> de la foto del municipio con srcset, o cadena vacía si no hay foto libre."""
    if codigo not in datos.fotos:
        return ""
    base = f"{raiz}assets/fotos/{codigo}"
    carga = 'fetchpriority="high"' if primera else 'loading="lazy" decoding="async"'
    return (
        f'<img class="foto" src="{base}-1080.webp" '
        f'srcset="{base}-480.webp 480w, {base}-1080.webp 1080w" sizes="{tamanos}" alt="{escape(alt)}" {carga}>'
    )


def credito_foto(datos: DatosSitio, codigo: str) -> str:
    """Crédito y licencia de la foto (siempre visibles junto a ella)."""
    f = datos.fotos.get(codigo)
    if not f:
        return ""
    autor = re.sub(r"\s+([,.;:])", r"\1", f["autor"])
    autor = autor if len(autor) <= 70 else autor[:67] + "…"
    licencia = escape(formato.licencia(f["licencia"]))
    if f["url_licencia"]:
        licencia = f'<a href="{escape(f["url_licencia"])}" rel="noopener">{licencia}</a>'
    return (
        f'<p class="credito">Foto: {escape(autor)} · {licencia} · '
        f'<a href="{escape(f["url_pagina"])}" rel="noopener">Wikimedia Commons</a></p>'
    )


def formulario(
    tipo: str,
    datos: DatosSitio,
    *,
    titulo: str,
    ayuda: str,
    municipio: str = "",
    asunto: bool = False,
) -> str:
    """Formulario opcional: con PHP envía a la API; sin PHP cae a GitHub o al correo."""
    repo = escape(datos.sitio["repositorio"])
    correo = escape(datos.sitio["correo"])
    campo_asunto = (
        '<label>Asunto <input type="text" name="asunto" maxlength="160" required></label>'
        if asunto
        else ""
    )
    # El reporte sin servidor termina en GitHub, que es público: ahí no se pide el correo.
    campo_correo = '<label data-solo-servidor hidden>Tu correo (opcional) <input type="email" name="contacto" maxlength="120"></label>'
    oculto_municipio = (
        f'<input type="hidden" name="municipio" value="{escape(municipio)}">' if municipio else ""
    )
    return f"""
<details class="enviar">
  <summary>{escape(titulo)}</summary>
  <form class="formulario" data-formulario="{tipo}" data-repo="{repo}" data-correo="{correo}">
    <input type="hidden" name="t" data-tiempo value="">
    <p class="visualmente-oculto" aria-hidden="true">
      <label>No llenar este campo <input type="text" name="web" tabindex="-1" autocomplete="off"></label>
    </p>
    {oculto_municipio}{campo_asunto}
    <label>Mensaje <textarea name="mensaje" rows="4" minlength="5" required></textarea></label>
    {campo_correo}
    <button type="submit" class="boton">Enviar</button>
    <p class="formulario__aviso" role="status" data-aviso></p>
    <p class="nota">{escape(ayuda)}</p>
  </form>
</details>"""


NOMBRES_TRAMOS = ("0 a 39", "40 a 49", "50 a 59", "60 a 69", "70 o más")


def lectura(datos: DatosSitio, codigos: list[str], lugar: str) -> str:
    """Panel junto al mapa: promedio y número de municipios por tramo (es también la leyenda)."""
    conteo = datos.tramos(codigos)
    mayor = max(conteo) or 1
    barras = "".join(
        f'<li><b data-n>{formato.numero(n)}</b><i class="lec__b lec__b--e{i}" style="--n:{n / mayor:.3f}"></i>'
        f"<span>{nombre}</span></li>"
        for i, (n, nombre) in enumerate(zip(conteo, NOMBRES_TRAMOS, strict=True), 1)
    )
    return (
        '<div class="lec" data-lectura aria-live="polite">'
        f'<p class="lec__tit"><span data-lugar>{escape(lugar)}</span> <a data-ver hidden>Ver departamento</a></p>'
        f'<p class="lec__num"><strong data-valor>{_num(datos.promedio(codigos))}</strong>'
        "<span>promedio, sobre 100</span></p>"
        f'<ol class="lec__hist" aria-label="Municipios en cada tramo del índice">{barras}</ol></div>'
    )


def leyenda_escala() -> str:
    pasos = [("e1", "menos de 40"), ("e2", "40 a 49"), ("e3", "50 a 59"), ("e4", "60 a 69"), ("e5", "70 o más"), ("sin", "sin dato")]  # fmt: skip
    items = "".join(f'<li><span class="muestra muestra--{c}"></span>{t}</li>' for c, t in pasos)
    return f'<ul class="leyenda" aria-label="Escala de colores">{items}</ul>'


def mapa_en_linea(ruta_svg: Path, colores: dict[str, str], etiqueta: str) -> str:
    """Inserta el SVG del mapa con una regla de color por entidad (funciona sin JavaScript)."""
    if not ruta_svg.exists():
        return '<p class="nota">El mapa no está disponible en esta versión.</p>'
    tolerancia = 0.8 if ruta_svg.stem == "colombia" else 0.35
    svg = aligerar_svg(ruta_svg.read_text(encoding="utf-8"), tolerancia)
    svg = svg.replace("<svg ", '<svg class="mapa__svg" focusable="false" ', 1)
    reglas = "".join(f'[data-codigo="{c}"]{{fill:var(--escala-{t})}}' for c, t in colores.items())
    return (
        f'<figure class="mapa" aria-label="{escape(etiqueta)}"><style>{reglas}</style>'
        f'{svg}<figcaption class="mapa__ayuda">Toca o pasa el cursor sobre el mapa para ver el dato.'
        f"</figcaption></figure>"
    )


def tabla_ranking(datos: DatosSitio, codigos: list[str], raiz: str, con_departamento: bool) -> str:
    filas = []
    for c in codigos:
        m, f = datos.municipios[c], datos.indice[c]
        pilares = "".join(
            f'<td class="num extra" data-v="{datos.valor(c, p) or ""}">{_num(datos.valor(c, p), 0)}</td>'
            for p in "TSGC"
        )
        poblacion = f.get("datos", {}).get("poblacion", {}).get("valor")
        dep = f"<td>{escape(m.departamento)}</td>" if con_departamento else ""
        filas.append(
            f'<tr data-dep="{m.departamento_codigo}" data-grupo="{escape(f.get("grupo") or "")}"'
            f' data-semaforo="{f.get("semaforo") or ""}" data-nombre="{escape(m.nombre.lower())}">'
            f'<td class="num" data-v="{f["puesto"]["nacional"]}">{f["puesto"]["nacional"]}</td>'
            f'<th scope="row"><a href="{raiz}m/{m.slug}/">{escape(m.nombre)}</a></th>{dep}'
            f"<td class='extra'>{escape(NOMBRES_GRUPOS.get(f.get('grupo') or '', '').split(' (')[0])}</td>"
            f'<td class="num" data-v="{f["indice"]}">{semaforo(f["semaforo"], f["indice"])}</td>'
            f'{pilares}<td class="num extra" data-v="{poblacion or 0}">{formato.numero(poblacion)}</td></tr>'
        )
    cabecera_dep = '<th scope="col">Departamento</th>' if con_departamento else ""
    return (
        '<div class="tabla-contenedor"><table class="tabla tabla--ranking" data-ordenable>'
        '<thead><tr><th scope="col" data-orden="num">Puesto</th><th scope="col">Municipio</th>'
        f'{cabecera_dep}<th class="extra" scope="col" title="Grupo de capacidades del DNP">Grupo</th>'
        '<th scope="col" data-orden="num">Índice</th>'
        '<th class="extra" scope="col" data-orden="num">Transparencia</th>'
        '<th class="extra" scope="col" data-orden="num">Servicios</th>'
        '<th class="extra" scope="col" data-orden="num">Gestión</th>'
        '<th class="extra" scope="col" data-orden="num">Control</th>'
        '<th class="extra" scope="col" data-orden="num">Población</th></tr></thead>'
        f"<tbody>{''.join(filas)}</tbody></table></div>"
    )


# --- datos estructurados (schema.org) -------------------------------------------------------
def _ld_migas(datos: DatosSitio, pasos: list[tuple[str, str]]) -> dict:
    """BreadcrumbList: pasos = [(ruta relativa a la raíz, nombre)]."""
    base = datos.sitio["url_base"]
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": nombre, "item": base + ruta}
            for i, (ruta, nombre) in enumerate(pasos, 1)
        ],
    }


def _ld_sitio(datos: DatosSitio) -> list[dict]:
    """Organización, sitio y conjunto de datos abiertos (aparece en Google Dataset Search)."""
    s = datos.sitio
    base = s["url_base"]
    return [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": s["nombre"],
            "url": base,
            "inLanguage": s["idioma"],
            "description": s["descripcion"],
        },
        {
            "@context": "https://schema.org",
            "@type": "Dataset",
            "name": "Índice municipal de Colombia",
            "description": (
                "Índice de transparencia, servicios y seguridad, gestión y control de los "
                "municipios de Colombia, con la fuente oficial de cada dato."
            ),
            "url": base,
            "license": "https://creativecommons.org/licenses/by-sa/4.0/",
            "isAccessibleForFree": True,
            "inLanguage": s["idioma"],
            "dateModified": s["actualizado"],
            "spatialCoverage": {"@type": "Country", "name": "Colombia"},
            "creator": {"@type": "Organization", "name": s["nombre"], "url": base},
            "distribution": [
                {
                    "@type": "DataDownload",
                    "encodingFormat": "application/json",
                    "contentUrl": base + "data/pais.json",
                }
            ],
        },
    ]


# --- inicio ---------------------------------------------------------------------------------
def _dato(fila: dict, clave: str) -> dict | None:
    return fila.get("datos", {}).get(clave)


def linea_alcalde(datos: DatosSitio, codigo: str) -> str:
    """«Alcaldía 2024-2027: Nombre», con su fuente; vacío si no hay un nombre sin duda."""
    a = datos.alcaldes.get(codigo)
    if not a:
        return ""
    desde = a["desde"].split("-")
    return (
        f'<p class="alcalde">Alcaldía 2024-2027: <strong>{escape(a["nombre"])}</strong> '
        f'<small>según <a href="{escape(a["fuente"])}" rel="noopener">SIGEP II</a>, '
        f"posesión registrada el {desde[2]}/{desde[1]}/{desde[0]}</small></p>"
    )


def linea_portada(datos: DatosSitio, fila: dict) -> str:
    """«137.624 habitantes · 876 km² · 157 hab./km²», sin los datos que falten."""
    partes = []
    if _dato(fila, "poblacion") is not None:
        partes.append(f"{_valor_dato(datos, fila, 'poblacion')} habitantes")
    partes += [
        _valor_dato(datos, fila, clave)
        for clave in ("superficie_km2", "densidad")
        if _dato(fila, clave) is not None
    ]
    return " · ".join(partes)


def _valor_dato(datos: DatosSitio, fila: dict, clave: str, unidad: str | None = None) -> str:
    """Valor formateado de un indicador de contexto (o «—»)."""
    dato = _dato(fila, clave)
    if dato is None:
        return "—"
    u = (
        unidad
        if unidad is not None
        else (datos.indicadores[clave].unidad if clave in datos.indicadores else "")
    )
    return formato.segun_unidad(dato["valor"], u)


# --- ficha de municipio ---------------------------------------------------------------------
def _valor_componente(
    datos: DatosSitio, fila: dict, comp_id: str, si_falta: float | None
) -> tuple[str, str, str]:
    """(valor para mostrar, período, fuentes) de un componente."""
    dato = fila.get("datos", {}).get(comp_id)
    ficha = datos.indicadores.get(comp_id)
    if dato is None:
        texto = "No reportó" if si_falta is not None else "Sin dato"
        fuente = enlaces_fuente(datos, [ficha.fuente]) if ficha else "—"
        return f'<span class="sin-dato">{texto}</span>', "—", fuente
    unidad = ficha.unidad if ficha else ""
    return (
        escape(formato.segun_unidad(dato["valor"], unidad)),
        escape(formato.periodo(dato["periodo"])),
        enlaces_fuente(datos, dato["fuentes"]),
    )


def _resumen(m: Municipio, fila: dict) -> str:
    if fila.get("indice") is None:
        return escape(fila.get("motivo_sin_indice") or "Este municipio no tiene índice.")
    p = fila["puesto"]
    rango = fila.get("rango_puestos") or [p["nacional"], p["nacional"]]
    texto = (
        f"{m.nombre} tiene un índice de {_num(fila['indice'])} sobre 100 (nivel {SEMAFORO_TEXTO[fila['semaforo']].lower()}). "
        f"Es el puesto {p['nacional']} de {formato.numero(p['nacional_de'])} en el país, "
        f"{p['departamento']} de {p['departamento_de']} en {m.departamento} y "
        f"{p['grupo']} de {p['grupo_de']} entre los municipios de su grupo. "
        + (
            f"Si los pesos de los pilares cambian en ±10 puntos, sigue en el puesto {rango[0]}."
            if rango[0] == rango[1]
            else f"Si los pesos de los pilares cambian en ±10 puntos, queda entre el puesto {rango[0]} y el {rango[1]}."
        )
    )
    if fila.get("tope"):
        texto += " Su índice está topado en 39,9 porque no reportó su ejecución presupuestal."
    return escape(texto)


def bloque_revision_automatica(datos: DatosSitio, codigo: str) -> str:
    """Resultado del relevamiento automático del sitio de la alcaldía (no puntúa)."""
    filas = datos.transparencia_auto.get(codigo)
    if not filas:
        return ""
    nombres = {c.id: c.nombre for c in CRITERIOS}
    mensajes = {
        "sitio_no_encontrado": "No se encontró el sitio web oficial.",
        "no_permitido": "El sitio no permite la revisión automática (robots.txt).",
        "error": "No se pudo abrir el menú de transparencia.",
        "menu_no_legible": "El menú de transparencia no se pudo leer de forma automática: no se sabe qué publica.",
    }
    estados = {f["resultado"] for f in filas}
    lee_el_sitio = bool(estados & {"enlace_encontrado", "no_encontrado"})
    problema = (
        next((m for e, m in mensajes.items() if e in estados), None) if not lee_el_sitio else None
    )
    items = []
    for f in filas:
        if f["resultado"] == "enlace_encontrado":
            estado = f'<a href="{escape(f["evidencia"])}" rel="noopener">Enlace encontrado</a>'
        elif f["resultado"] == "fuente_oficial":
            estado = (
                f'<a href="{escape(f["evidencia"])}" rel="noopener">Fuente oficial</a>: '
                f"{escape(f.get('detalle', ''))}"
            )
        elif f["resultado"] == "no_encontrado":
            estado = "No se encontró un enlace en las páginas revisadas"
        else:
            continue
        items.append(
            f"<li><span>{escape(nombres.get(f['criterio'], f['criterio']))}</span> <small>{estado}</small></li>"
        )
    sitio = filas[0]["sitio"]
    origen = (
        f' Sitio revisado: <a href="{escape(sitio)}" rel="noopener">{escape(sitio)}</a>.'
        if sitio
        else ""
    )
    cuerpo = (f'<p class="nota">{problema}</p>' if problema else "") + (
        f'<ul class="revision">{"".join(items)}</ul>' if items else ""
    )
    return (
        '<aside class="revision-auto"><h3>Revisión automática del sitio web '
        "<small>sin verificación humana, no puntúa</small></h3>"
        f"{cuerpo}"
        f'<p class="nota">Un robot buscó estos criterios el {escape(filas[0]["fecha"])} en el menú de transparencia y hasta dos niveles de sus secciones, y los cruzó con fuentes oficiales (SECOP, SIGEP, datos.gov.co). '
        f"Que no halle un enlace no prueba que no se publique, y que haya uno no prueba que el documento esté completo ni al día.{origen}</p></aside>"
    )


TITULOS_CAP = {
    "T": "¿Muestra sus cuentas?",
    "S": "Qué servicios llegan y qué tan segura es",
    "G": "Cómo gestiona su presupuesto",
    "C": "Qué dice el control",
}


def _componentes(datos: DatosSitio, codigo: str) -> list[tuple[str, str, float, str]]:
    """(id del pilar, nombre, puntaje, id) de los componentes con puntaje, de mayor a menor."""
    puntajes = datos.indice[codigo].get("componentes", {})
    lista = [
        (p.id, c.nombre, puntajes[c.id]["puntaje"], c.id)
        for p in datos.config.pilares
        for c in p.componentes
        if puntajes.get(c.id, {}).get("puntaje") is not None
    ]
    return sorted(lista, key=lambda x: -x[2])


def _cap_pilar(datos: DatosSitio, codigo: str, p) -> str:
    """Una sección por pilar: puntaje frente a sus pares y una fila por componente."""
    fila = datos.indice[codigo]
    valor_pilar = datos.valor(codigo, p.id)
    pares = datos.promedios_grupo.get(fila.get("grupo") or "", {}).get(p.id)
    con_puntaje = datos.municipios[codigo].tiene_alcaldia
    filas = []
    for c in p.componentes:
        valor, periodo, fuentes = _valor_componente(datos, fila, c.id, c.si_falta)
        comp = fila.get("componentes", {}).get(c.id, {}).get("puntaje")
        filas.append(
            f'<li class="fx"><p class="fx__nombre">{escape(c.nombre)}<small>{periodo} · {fuentes}</small></p>'
            f'<p class="fx__valor">{valor}</p>{bar2(comp, etiqueta=c.nombre) if con_puntaje else ""}</li>'
        )
    extra = bloque_revision_automatica(datos, codigo) if p.id == "T" else ""
    if not datos.municipios[codigo].tiene_alcaldia:
        cabecera = "<p>No puntúa: aquí no se calcula el índice.</p>"
    else:
        comparado = (
            f'<p class="cx__pares">Promedio de sus pares: {_num(pares)}</p>'
            if pares is not None
            else ""
        )
        cabecera = (
            f'<p class="cx__num"><strong>{_num(valor_pilar)}</strong> {semaforo(color_puntaje(valor_pilar))}</p>'
            f"{regla(valor_pilar, p.nombre, pares)}{comparado}"
            f"<p>{escape(p.descripcion)} Pesa {p.peso:g} % del índice.</p>"
        )
    return (
        f'<section class="cx" id="cap-{p.id}" data-capitulo="{escape(p.nombre)}">'
        f'<header class="cx__cab"><h2>{TITULOS_CAP.get(p.id, escape(p.nombre))}</h2>'
        f"{cabecera}</header>"
        f'<div class="cx__cuerpo"><ul class="fxs">{"".join(filas)}</ul>{extra}</div></section>'
    )


def _cap_contexto(datos: DatosSitio, codigo: str) -> str:
    fila = datos.indice[codigo]
    gasto = _dato(fila, "gasto_por_habitante")
    if gasto is not None:
        cifra = f'<p class="big money">{formato.segun_unidad(gasto["valor"], "pesos por habitante")}</p>'
        pie = (
            f'<p class="mono">{escape(formato.periodo(gasto["periodo"]))} · '
            f"{enlaces_fuente(datos, gasto['fuentes'])}</p>"
        )
    else:
        cifra = sin_dato("gasto por habitante", "se buscó en CUIPO (Contraloría)")
        pie = ""
    kpis = []
    for ind in datos.config.contexto:
        if ind == "gasto_por_habitante":
            continue
        dato, ficha_ind = _dato(fila, ind), datos.indicadores.get(ind)
        if dato is None or ficha_ind is None:
            continue
        kpis.append(
            kpi(
                ficha_ind.etiqueta,
                escape(formato.segun_unidad(dato["valor"], ficha_ind.unidad)),
                f'<span class="mono">{escape(formato.periodo(dato["periodo"]))}</span> · '
                f"{enlaces_fuente(datos, dato['fuentes'])}",
            )
        )
    if not datos.municipios[codigo].tiene_alcaldia:
        return (
            '<section class="cx" id="cap-contexto" data-capitulo="Contexto">'
            '<header class="cx__cab"><h2>El territorio en cifras</h2></header>'
            f'<div class="cx__cuerpo kpi-grid">{"".join(kpis) or "<p>Sin datos de contexto.</p>"}</div></section>'
        )
    return (
        '<section class="cx" id="cap-contexto" data-capitulo="Contexto">'
        '<header class="cx__cab"><h2>Cuánto gastó por habitante</h2>'
        f"{cifra}{pie}<p>Es contexto y no puntúa: gastar más o menos no es bueno ni malo por sí solo.</p></header>"
        f'<div class="cx__cuerpo kpi-grid">{"".join(kpis) or "<p>Sin datos de contexto.</p>"}</div></section>'
    )


def _titulo_ficha(datos: DatosSitio, codigo: str) -> str:
    """Título de la pestaña y de los buscadores: nombre, índice y puesto (hasta ~70 caracteres)."""
    m, f = datos.municipios[codigo], datos.indice[codigo]
    nombre = datos.sitio["nombre"]
    if f.get("indice") is None:
        temas = (
            "transparencia, servicios y gestión" if m.tiene_alcaldia else "servicios y población"
        )
        return f"{m.nombre} ({m.departamento}): {temas} | {nombre}"
    p = f["puesto"]
    completo = (
        f"{m.nombre} ({m.departamento}): índice {_num(f['indice'])}/100, "
        f"puesto {p['nacional']} de {formato.numero(p['nacional_de'])} | {nombre}"
    )
    if len(completo) <= 72:
        return completo
    # Los buscadores cortan hacia los 60-70 caracteres: se quita primero el puesto, luego la marca.
    medio = f"{m.nombre} ({m.departamento}): índice {_num(f['indice'])}/100 | {nombre}"
    return (
        medio
        if len(medio) <= 72
        else f"{m.nombre} ({m.departamento}): índice {_num(f['indice'])}/100"
    )


def ficha(datos: DatosSitio, codigo: str, dir_mapas: Path | None = None) -> Pagina:
    m = datos.municipios[codigo]
    fila = datos.indice[codigo]
    ruta = f"m/{m.slug}/"
    raiz = "../../"
    grupo = NOMBRES_GRUPOS.get(fila.get("grupo") or "", "")
    # Sin alcaldía no hay a quién exigirle cuentas: solo van los servicios que recibe la población.
    pilares = [p for p in datos.config.pilares if m.tiene_alcaldia or p.id == "S"]

    resumen_pilares = "".join(
        f'<li><a href="#pilar-{p.id}">{escape(p.nombre)}</a> <small>{p.peso:g} %</small>'
        f"{barra(datos.valor(codigo, p.id), p.nombre)}</li>"
        for p in pilares
    )
    secciones = []
    for p in pilares:
        info = fila.get("pilares", {}).get(p.id, {})
        filas_comp = []
        for c in p.componentes:
            valor, periodo, fuentes = _valor_componente(datos, fila, c.id, c.si_falta)
            puntaje = fila.get("componentes", {}).get(c.id, {}).get("puntaje")
            como = "entre pares" if c.puntaje == "pares" else "escala absoluta"
            filas_comp.append(
                f'<tr><th scope="row">{escape(c.nombre)}<small>{como}</small></th>'
                f'<td class="num">{valor}</td><td>{periodo}</td>'
                f"<td>{barra(puntaje, c.nombre)}</td><td>{fuentes}</td></tr>"
            )
        cobertura = info.get("cobertura")
        aviso = (
            f'<p class="nota">Este pilar tiene datos para el {formato.numero(100 * cobertura)} % de su peso'
            + (" y no alcanza el mínimo para contar." if not info.get("valido") else ".")
            + "</p>"
            if cobertura is not None and cobertura < 1
            else ""
        )
        secciones.append(
            f'<section class="tarjeta" id="pilar-{p.id}">'
            f'<header class="tarjeta__cabecera"><h2>{escape(p.nombre)} <small>{p.peso:g} % del índice</small></h2>'
            f"{barra(datos.valor(codigo, p.id), p.nombre)}</header>"
            f"<p>{escape(p.descripcion)}</p>{aviso}"
            '<div class="tabla-contenedor"><table class="tabla tabla--ficha"><thead><tr><th scope="col">Indicador</th>'
            '<th scope="col">Valor</th><th scope="col">Período</th><th scope="col">Puntaje</th>'
            f'<th scope="col">Fuente</th></tr></thead><tbody>{"".join(filas_comp)}</tbody></table></div>'
            f"{bloque_revision_automatica(datos, codigo) if p.id == 'T' else ''}</section>"
        )

    contexto = []
    for ind in datos.config.contexto:
        dato = fila.get("datos", {}).get(ind)
        ficha_ind = datos.indicadores.get(ind)
        if dato is None or ficha_ind is None:
            continue
        contexto.append(
            f"<div><dt>{escape(ficha_ind.etiqueta)}</dt>"
            f"<dd>{escape(formato.segun_unidad(dato['valor'], ficha_ind.unidad))}"
            f"<small>{escape(formato.periodo(dato['periodo']))} · {enlaces_fuente(datos, dato['fuentes'])}"
            f"{_nota_descartados(fila) if ind == 'contratos_valor' else ''}</small></dd></div>"
        )

    reportar = url_reporte(datos, codigo)
    puesto_html = ""
    if fila.get("puesto"):
        p = fila["puesto"]
        puesto_html = (
            '<dl class="puestos">'
            f"<div><dt>En el país</dt><dd>{p['nacional']}<small> de {formato.numero(p['nacional_de'])}</small></dd></div>"
            f"<div><dt>En {escape(m.departamento)}</dt><dd>{p['departamento']}<small> de {p['departamento_de']}</small></dd></div>"
            f"<div><dt>En su grupo</dt><dd>{p['grupo']}<small> de {p['grupo_de']}</small></dd></div>"
            "</dl>"
        )
    foto = foto_img(
        datos,
        codigo,
        raiz,
        primera=True,
        tamanos="(max-width:900px) 100vw, 45vw",
        alt=f"Vista de {m.nombre}, {m.departamento}",
    )
    fondo = foto or (
        Siluetas(dir_mapas).de(m.departamento_slug, codigo) if dir_mapas is not None else None
    )
    capitulos = "".join(_cap_pilar(datos, codigo, p) for p in pilares)
    capitulos += _cap_contexto(datos, codigo)
    pares = datos.promedios_grupo.get(fila.get("grupo") or "", {})
    pilares_cab = "".join(
        f'<li><a href="#cap-{p.id}"><span>{NOMBRE_CORTO[p.id]}</span>'
        f"{regla(datos.valor(codigo, p.id), p.nombre, pares.get(p.id))}"
        f"<b>{_num(datos.valor(codigo, p.id), 0)}</b></a></li>"
        for p in pilares
        if m.tiene_alcaldia
    )
    componentes = _componentes(datos, codigo)
    fuertes = [c for c in componentes if c[3] not in datos.cumplidos_por_casi_todos]
    extremos = (
        '<dl class="fm__extremos">'
        f'<div><dt>Lo más fuerte</dt><dd><a href="#cap-{fuertes[0][0]}">{escape(fuertes[0][1])}</a></dd></div>'
        f'<div><dt>Lo más débil</dt><dd><a href="#cap-{componentes[-1][0]}">{escape(componentes[-1][1])}</a></dd></div>'
        "</dl>"
        if len(fuertes) > 1
        else ""
    )
    if fila.get("indice") is None:
        puntaje = f'<p class="fm__sin">Sin índice</p><p class="nota">{_resumen(m, fila)}</p>'
    else:
        puntaje = (
            f'<div class="fm__puntaje"><p class="fm__num">{_num(fila["indice"])}</p>'
            f'<div><p class="fm__de">Índice municipal, de 100 {semaforo(fila["semaforo"])}</p>'
            f"{regla(fila['indice'], 'Índice municipal', pares.get('indice'), escala=True)}"
            f'<p class="fm__leyenda">Sus pares promedian {_num(pares.get("indice"))}</p></div></div>'
        )
    indice_ficha = "".join(
        f'<a href="#{ancla}">{texto}</a>'
        for ancla, texto in (
            *((f"cap-{p.id}", NOMBRE_CORTO[p.id]) for p in pilares),
            ("cap-contexto", "Gasto" if m.tiene_alcaldia else "Cifras"),
            ("en-el-mapa", "Mapa"),
            ("reportar", "Reportar"),
        )
    )
    largo = "corto" if len(m.nombre) <= 12 else "medio" if len(m.nombre) <= 18 else "largo"
    anexo = (
        f'<h3>Los cuatro pilares</h3><ul class="pilares">{resumen_pilares}</ul>'
        f"{''.join(secciones)}"
        "<h3>Contexto <small>no puntúa</small></h3>"
        f'<dl class="contexto">{"".join(contexto) or "<p>Sin datos de contexto.</p>"}</dl>'
    )
    if not m.tiene_alcaldia:
        anexo = ""
    detalle = (
        '<section class="anexo"><details><summary class="pill">Ver los datos técnicos y las fuentes</summary>'
        f"{anexo}</details></section>"
        if anexo
        else ""
    )
    linea = " · ".join(
        x for x in (escape(m.departamento), escape(grupo), linea_portada(datos, fila)) if x
    )
    acciones = (
        '<button type="button" class="pill pill--claro" data-historia hidden>Ver en historia</button>'
        f'<a class="pill" href="{raiz}comparar/?a={codigo}">Comparar</a>'
        '<button type="button" class="pill" data-compartir hidden>Compartir</button>'
        if m.tiene_alcaldia
        else f'<a class="pill" href="{raiz}d/{m.departamento_slug}/">Ver {escape(m.departamento)}</a>'
    )
    lista_pilares = f'<ul class="fm__pilares">{pilares_cab}</ul>' if pilares_cab else ""
    resumen = (
        f'<section class="fr"><p class="ficha__resumen">{_resumen(m, fila)}</p>'
        f"<div>{puesto_html}{linea_alcalde(datos, codigo)}</div></section>"
        if fila.get("indice") is not None
        else ""
    )
    contenido = f"""
{miga(raiz, [("", "Inicio"), (f"d/{m.departamento_slug}/", m.departamento), ("", m.nombre)])}
<article class="ficha" data-codigo="{codigo}" data-slug="{m.slug}" data-nombre="{escape(m.nombre)}"
  data-indice="{"" if fila.get("indice") is None else fila["indice"]}" data-semaforo="{fila.get("semaforo") or ""}"
  data-reportar="{escape(reportar)}"{f' data-foto="{raiz}assets/fotos/{codigo}-1080.webp"' if foto else ""}>
<header class="fm{" fm--sin-foto" if not foto else ""}" data-capitulo="Portada">
  <div class="fm__datos">
    <h1 class="fm__nombre fm__nombre--{largo}">{escape(m.nombre)}</h1>
    <p class="fm__linea">{linea}</p>
    {puntaje}
    {lista_pilares}
    {extremos}
    <div class="acciones">
      {acciones}
    </div>
  </div>
  <figure class="fm__foto" style="view-transition-name:foto-{codigo}">{fondo or ""}{credito_foto(datos, codigo)}</figure>
</header>
<nav class="fi" aria-label="Secciones de la ficha" data-indice-ficha>{indice_ficha}</nav>
{resumen}

{capitulos}

<section class="cx cx--mapa" id="en-el-mapa">
  <h2>{escape(m.nombre)} en el mapa de {escape(m.departamento)}</h2>
  <div class="mapa mapa--ficha" data-mapa="{m.departamento_slug}" data-resaltar="{codigo}">
    <p class="nota"><a href="{raiz}d/{m.departamento_slug}/">Ver el mapa y el ranking de {escape(m.departamento)}</a></p>
  </div>
</section>

{detalle}

<section class="tarjeta reportes" id="reportar">
  <h2>¿Ves algo mal o falta un dato?</h2>
  <p class="nota">Revisamos cada aviso y, si procede, corregimos el dato con su fuente. {"Si trabajas en la alcaldía, este también es tu espacio de réplica." if m.tiene_alcaldia else ""}</p>
  {formulario("reporte", datos, titulo="Reportar un error en un dato", ayuda="Al enviar se abre GitHub con tu mensaje listo. Lo que escribas allí será público.", municipio=f"{m.nombre}, {m.departamento} ({codigo})")}
  {formulario("pedido", datos, titulo="Pedir un dato que no encontramos publicado", ayuda="Al enviar se abre tu correo con el mensaje listo. Nos ayuda a completar la ficha.", municipio=f"{m.nombre}, {m.departamento} ({codigo})", asunto=True)}
</section>
</article>
<footer class="nota-final contenedor">
  <p>Cada cifra tiene su fuente oficial. {"Los puntajes «entre pares» son el percentil del municipio dentro de su grupo de capacidades del DNP (0 = el peor del grupo, 100 = el mejor)." if m.tiene_alcaldia else ""} <a href="{raiz}metodologia/">Ver la metodología</a>.</p>
</footer>
"""
    descripcion = (
        f"{m.nombre} ({m.departamento}): población, educación, salud y seguridad, con fuentes oficiales."
        if fila.get("indice") is None
        else f"{m.nombre} ({m.departamento}): índice municipal {_num(fila.get('indice'))}/100. "
        "Transparencia, servicios, seguridad, gestión y control, con fuentes oficiales."
    )
    return Pagina(
        ruta,
        f"{m.nombre}, {m.departamento}",
        descripcion,
        contenido,
        ("ficha.js", "formularios.js"),
        "pagina-ficha",
        f"assets/fotos/{codigo}-1080.webp" if codigo in datos.fotos else "",
        titulo_seo=_titulo_ficha(datos, codigo),
        jsonld=(
            _ld_migas(
                datos,
                [
                    ("", "Inicio"),
                    (f"d/{m.departamento_slug}/", m.departamento),
                    (ruta, m.nombre),
                ],
            ),
            {
                "@context": "https://schema.org",
                "@type": "AdministrativeArea",
                "name": m.nombre,
                "containedInPlace": {"@type": "AdministrativeArea", "name": m.departamento},
                "url": datos.sitio["url_base"] + ruta,
            },
        ),
    )


# --- departamento ---------------------------------------------------------------------------
def departamento(datos: DatosSitio, cod: str, dir_mapas: Path) -> Pagina:
    nombre, slug = DEPARTAMENTOS[cod]
    municipios = datos.por_departamento().get(cod, [])
    codigos = [m.divipola for m in municipios]
    con_indice = sorted(
        (c for c in codigos if datos.indice[c].get("indice") is not None),
        key=lambda c: datos.indice[c]["puesto"]["nacional"],
    )
    sin_indice = [c for c in codigos if c not in con_indice]
    colores = {c: tramo(datos.indice[c].get("indice")) for c in codigos}
    raiz = "../../"
    lista_sin = ""
    if sin_indice:
        items = "".join(
            f'<li><a href="{raiz}m/{datos.municipios[c].slug}/">{escape(datos.municipios[c].nombre)}</a>'
            f" — {escape(datos.indice[c].get('motivo_sin_indice') or '')}</li>"
            for c in sin_indice
        )
        lista_sin = f"<h2>Sin índice</h2><ul>{items}</ul>"
    solo_municipios = all(m.tipo == "municipio" for m in municipios)
    unidades = "municipios" if solo_municipios else "municipios y áreas"
    if len(codigos) == 1:
        unidades = "municipio"
    extremos = ""
    if len(con_indice) > 1:
        primero, ultimo = (datos.municipios[con_indice[i]] for i in (0, -1))
        extremos = (
            f'. El índice más alto es el de <a href="{raiz}m/{primero.slug}/">{escape(primero.nombre)}</a>'
            f' y el más bajo, el de <a href="{raiz}m/{ultimo.slug}/">{escape(ultimo.nombre)}</a>.'
        )
    contenido = f"""
{miga(raiz, [("", "Inicio"), ("", nombre)])}
<section class="dm">
  <header class="dm__cab">
    <h1>{escape(nombre)}</h1>
    <p>{len(codigos)} {unidades}{extremos}</p>
    {lectura(datos, con_indice, "Índice promedio") if con_indice else ""}
  </header>
  <div class="dm__mapa" data-mapa-departamento>
    {mapa_en_linea(dir_mapas / f"{slug}.svg", colores, f"Mapa de los municipios de {nombre}, coloreado según el índice")}
  </div>
</section>
<section class="dm-tabla">
  <h2>Todos los municipios</h2>
  <p class="nota">El puesto es el nacional. Toca un encabezado para ordenar la tabla.</p>
  {tabla_ranking(datos, con_indice, raiz, con_departamento=False) if con_indice else "<p>Ningún municipio tiene índice.</p>"}
  {lista_sin}
</section>
"""
    return Pagina(
        f"d/{slug}/",
        f"Municipios de {nombre}",
        f"Índice municipal de los municipios de {nombre}: transparencia, servicios, seguridad, gestión y control.",
        contenido,
        ("departamento.js", "tablas.js"),
        "pagina-departamento",
        titulo_seo=f"Municipios de {nombre}: índice de transparencia y servicios | {datos.sitio['nombre']}",
        jsonld=(_ld_migas(datos, [("", "Inicio"), (f"d/{slug}/", nombre)]),),
    )


# --- ranking --------------------------------------------------------------------------------
def _fila_pagina(datos: DatosSitio, codigo: str, raiz: str) -> str:
    """Fila del ranking completo: lleva los cinco puntajes para ordenar y filtrar sin servidor."""
    m, f = datos.municipios[codigo], datos.indice[codigo]
    valores = {c: datos.valor(codigo, c) for c, _ in CAPAS}
    attrs = "".join(f' data-{c.lower()}="{v:.1f}"' for c, v in valores.items() if v is not None)
    valor = valores["indice"]
    pilares = "".join(f"<i>{_num(valores[p], 0)}</i>" for p in "TSGC")
    grupo = NOMBRES_GRUPOS.get(f.get("grupo") or "", "sin grupo")
    return (
        f'<li data-dep="{m.departamento_codigo}" data-grupo="{escape(f.get("grupo") or "")}"'
        f' data-semaforo="{f.get("semaforo") or ""}"{attrs}><a href="{raiz}m/{m.slug}/">'
        f'<span class="rq__n">{f["puesto"]["nacional"]}</span>'
        f'<span class="rq__m"><b>{escape(m.nombre)}</b><small>{escape(m.departamento)} · {escape(grupo)}</small></span>'
        f'<span class="rq__b" style="--v:{valor or 0:.0f}%;--c:var(--escala-{tramo(valor)})"></span>'
        f'<strong>{_num(valor, 1)}</strong><span class="rq__p">{pilares}</span></a></li>'
    )


def ranking(datos: DatosSitio) -> Pagina:
    codigos = datos.ranking()
    raiz = "../"
    deps = "".join(
        f'<option value="{cod}">{escape(nombre)}</option>'
        for cod, (nombre, _) in sorted(DEPARTAMENTOS.items(), key=lambda kv: kv[1][0])
    )
    grupos = "".join(f'<option value="{g}">{escape(n)}</option>' for g, n in NOMBRES_GRUPOS.items())
    tabs = "".join(
        f'<button type="button" data-campo="{c}" aria-pressed="{"true" if c == "indice" else "false"}">{t}</button>'
        for c, t in CAPAS
    )
    filas = "".join(_fila_pagina(datos, c, raiz) for c in codigos)
    contenido = f"""
{miga(raiz, [("", "Inicio"), ("", "Ranking")])}
<header class="cab">
  <h1>Ranking de municipios</h1>
  <p>{formato.numero(len(codigos))} municipios, del índice más alto al más bajo. Servicios y Gestión se miden contra municipios de <a href="{raiz}metodologia/#pares">capacidades parecidas</a>.</p>
</header>
<section class="rq">
  <div class="rq__filtros" data-rk-controles hidden>
    <label class="visualmente-oculto" for="rk-texto">Buscar por nombre</label>
    <input id="rk-texto" type="search" placeholder="Busca por nombre" autocomplete="off" data-rk-texto>
    <label class="sel"><span class="visualmente-oculto">Departamento</span><select data-rk-dep><option value="">Todos los departamentos</option>{deps}</select></label>
    <label class="sel"><span class="visualmente-oculto">Grupo de capacidades</span><select data-rk-grupo><option value="">Todos los grupos</option>{grupos}</select></label>
    <label class="sel"><span class="visualmente-oculto">Nivel</span><select data-rk-nivel><option value="">Todos los niveles</option><option value="verde">Alto (70 o más)</option><option value="amarillo">Medio (40 a 69)</option><option value="rojo">Bajo (menos de 40)</option></select></label>
    <div class="po__capas" role="group" aria-label="Ordenar por">{tabs}</div>
  </div>
  <div class="rq__cab"><p aria-live="polite" data-rk-conteo>{formato.numero(len(codigos))} municipios</p>
    <p class="rq__p" aria-hidden="true"><i>Transp.</i><i>Serv.</i><i>Gestión</i><i>Control</i></p></div>
  <ol class="rq__lista" data-rk>{filas}</ol>
  <p class="rq__vacio" data-rk-vacio hidden>Ningún municipio cumple esos filtros. <button type="button" class="pill" data-rk-limpiar>Quitar filtros</button></p>
  <button type="button" class="pill rq__mas" data-rk-mas hidden>Ver más</button>
</section>
"""
    return Pagina(
        "ranking/",
        "Ranking de municipios",
        "Ranking de los municipios de Colombia según el índice municipal, con filtros por departamento y grupo.",
        contenido,
        ("ranking.js",),
        "pagina-ranking",
    )


# --- comparar -------------------------------------------------------------------------------
def _lado_comparador(campo: str, etiqueta: str, invitacion: str) -> str:
    return f"""<div class="vs__lado vs__lado--{campo}" data-lado="{campo}">
    <label for="cmp-{campo}"><i class="vs__marca vs__marca--{campo}" aria-hidden="true"></i>{etiqueta}</label>
    <div class="busqueda" data-busqueda data-busqueda-campo="{campo}">
      <input id="cmp-{campo}" type="search" placeholder="{invitacion}" autocomplete="off"
        role="combobox" aria-expanded="false" aria-controls="cmp-{campo}-lista">
      <ul id="cmp-{campo}-lista" class="busqueda__lista" role="listbox" hidden></ul>
    </div>
    <div class="vs__quien" data-quien="{campo}"></div>
  </div>"""


def comparar(datos: DatosSitio) -> Pagina:
    raiz = "../"
    ranking_pares = [("11001", "05001"), ("76001", "08001"), ("54001", "68001")]
    ejemplos = "".join(
        f'<li><a href="?a={a}&amp;b={b}">{escape(datos.municipios[a].nombre)} y {escape(datos.municipios[b].nombre)}</a></li>'
        for a, b in ranking_pares
        if a in datos.municipios and b in datos.municipios
    )
    contenido = f"""
{miga(raiz, [("", "Inicio"), ("", "Comparar")])}
<header class="cab">
  <h1>Compara dos municipios</h1>
  <p>Elige dos y mira en qué se parecen y en qué no. El enlace guarda la comparación para que la compartas.</p>
</header>
<section class="vs" data-comparador>
  <div class="vs__elegir">
    {_lado_comparador("a", "Primer municipio", "Escribe un nombre")}
    {_lado_comparador("b", "Segundo municipio", "Escribe otro nombre")}
  </div>
  <div class="vs__resultado" data-cmp-resultado aria-live="polite">
    <div class="vs__vacio"><h2>Prueba con estas</h2><ul>{ejemplos}</ul></div>
  </div>
</section>
<noscript><p class="nota">El comparador necesita JavaScript. Puedes ver cada municipio en su ficha desde el <a href="{raiz}ranking/">ranking</a>.</p></noscript>
"""
    return Pagina(
        "comparar/",
        "Comparar municipios",
        "Compara dos municipios de Colombia lado a lado: índice, pilares y cada dato con su fuente.",
        contenido,
        ("comparar.js",),
        "pagina-comparar",
    )


# --- metodología ----------------------------------------------------------------------------
def metodologia(datos: DatosSitio) -> Pagina:
    c = datos.config
    r = c.reglas
    pilares = []
    for p in c.pilares:
        total = sum(x.peso for x in p.componentes)
        filas = "".join(
            f'<tr><th scope="row">{escape(x.nombre)}</th><td class="num">{_peso(100 * x.peso / total)} %</td>'
            f"<td>{'entre pares' if x.puntaje == 'pares' else 'escala absoluta'}</td>"
            f"<td>{'más alto es mejor' if x.sentido == 'mayor_mejor' else 'más bajo es mejor'}</td>"
            f"<td>{'no reportar cuenta como 0' if x.si_falta is not None else 'si falta, su peso se reparte'}</td></tr>"
            for x in p.componentes
        )
        pilares.append(
            f'<section class="tarjeta" id="pilar-{p.id}"><h3>{escape(p.nombre)} <small>{p.peso:g} % del índice</small></h3>'
            f"<p>{escape(p.descripcion)}</p>"
            '<div class="tabla-contenedor"><table class="tabla"><thead><tr><th scope="col">Componente</th>'
            '<th scope="col">Peso en el pilar</th><th scope="col">Puntaje</th><th scope="col">Sentido</th>'
            f'<th scope="col">Si no hay dato</th></tr></thead><tbody>{filas}</tbody></table></div></section>'
        )
    derivados = "".join(
        f"<li><strong>{escape(i.etiqueta)}:</strong> {escape(i.descripcion)}</li>"
        for i in datos.indicadores.values()
        if i.descripcion and any(i.clave == x.id for p in c.pilares for x in p.componentes)
    )
    grupos = "".join(
        f"<li><strong>{g}</strong>: {escape(n)}</li>" for g, n in NOMBRES_GRUPOS.items()
    )
    nombres_ref = {"gasto_compromisos": "presupuesto", "contratos_numero": "contratación", "homicidios": "homicidios", "hurto_personas": "hurtos"}  # fmt: skip
    refs = ", ".join(f"{nombres_ref.get(k, k)} {v}" for k, v in datos.anios_referencia.items() if v)
    contenido = f"""
{miga("../", [("", "Inicio"), ("", "Metodología")])}
<header class="cab">
  <h1>Metodología del índice municipal <small>v{escape(c.version)}</small></h1>
  <p>Un número de 0 a 100 que resume si la alcaldía muestra sus cuentas, qué servicios y seguridad recibe su población, cómo gestiona su presupuesto y su contratación, y qué capacidad institucional tiene. Esta página se genera desde el mismo archivo de configuración que usa el cálculo, <a href="{escape(datos.sitio["repositorio"])}/blob/main/pipeline/config/indice.toml"><code>indice.toml</code></a>.</p>
</header>

<section id="pares">
  <h2>Con quién se compara cada municipio</h2>
  <p>Con su <strong>grupo de capacidades iniciales</strong> del Departamento Nacional de Planeación (Medición de Desempeño Municipal). Es la agrupación oficial para comparar municipios con condiciones de partida parecidas:</p>
  <ul>{grupos}</ul>
  <p>En los componentes «entre pares», el puntaje es el <strong>percentil dentro del grupo</strong>: 0 es el peor del grupo y 100 el mejor; los empates comparten percentil. Los grupos con menos de {r["pares_minimos"]:g} municipios se comparan con todo el país.</p>
</section>

<section>
  <h2>Pilares y componentes</h2>
  {"".join(pilares)}
</section>

<section>
  <h2>Reglas</h2>
  <ol>
    <li><strong>Obligaciones no reportadas cuentan como 0.</strong> Si una alcaldía no diligencia el ITA o el FURAG, ese componente vale 0 y su peso no se reparte.</li>
    <li><strong>Lo que no depende del municipio sí se reparte.</strong> La auditoría del ITA depende del muestreo de la Procuraduría: si no la hay, su peso se reparte dentro del pilar.</li>
    <li>Un pilar cuenta si tiene datos para al menos el {formato.numero(100 * r["cobertura_minima_pilar"])} % de su peso.</li>
    <li>El índice exige el pilar de transparencia y al menos {r["pilares_minimos"]:g} de los {len(c.pilares)} pilares.</li>
    <li><strong>Tope sin cuentas:</strong> si la alcaldía no reportó su ejecución presupuestal (CUIPO) del último año completo, su índice no pasa de {formato.numero(r["tope_sin_cuentas"], 1)}.</li>
    <li>No entran datos de más de {r["antiguedad_maxima_anios"]:g} años atrás.</li>
    <li>Cada indicador anual se compara en el mismo año para todos ({escape(refs)}): el último año completo con datos de al menos la mitad de los municipios.</li>
    <li><strong>Tasas de delitos suavizadas:</strong> promedio de 3 años, suavizado hacia la tasa de su grupo con una población ficticia de {formato.numero(r["suavizado_poblacion"])} habitantes, para que en un municipio muy pequeño un hecho aislado no lo convierta en el peor del país. La ficha muestra la tasa sin suavizar.</li>
  </ol>
</section>

<section>
  <h2>Niveles</h2>
  <p>{semaforo("rojo")} menos de {c.semaforo["rojo_menor_a"]:g} · {semaforo("amarillo")} de {c.semaforo["rojo_menor_a"]:g} a {formato.numero(c.semaforo["verde_desde"] - 0.1, 1)} · {semaforo("verde")} {c.semaforo["verde_desde"]:g} o más.</p>
</section>

<section>
  <h2>Qué tan estable es el puesto</h2>
  <p>Se recalcula el índice moviendo ±{r["sensibilidad_puntos"]:g} puntos el peso de cada pilar (y reescalando los demás). Cada ficha muestra el rango de puestos resultante: un rango amplio significa que el puesto depende mucho de cómo se ponderen los pilares.</p>
</section>

<section>
  <h2>Cómo se calculan los indicadores derivados</h2>
  <ul>{derivados}</ul>
</section>

<section>
  <h2>Limitaciones de esta versión</h2>
  <ul>
    <li>El autodiagnóstico del ITA lo reporta la propia alcaldía y la mayoría declara 99 o 100; por eso pesa poco frente a la auditoría de la Procuraduría.</li>
    <li>Todavía no hay datos de acueducto, alcantarillado ni calidad del agua (no hay un conjunto de datos abierto que se pueda consultar de forma automática).</li>
    <li>Contratación: suma SECOP I y SECOP II. El valor de un contrato no se suma si es imposible: más que todo el gasto del municipio en ese año, o una mínima cuantía de más de 1.000 millones. Un error de digitación más pequeño no se detecta.</li>
    <li>Casi todas las alcaldías publican algún contrato en SECOP, así que ese dato distingue poco: no dice si los publican todos ni a tiempo.</li>
    <li>Los grupos del DNP son de la medición 2020, la última en datos abiertos. Nuevo Belén de Bajirá toma el grupo de Riosucio (del que se segregó) y Barrancominas el G5.</li>
    <li>Las áreas no municipalizadas y San Andrés (administrado por el departamento) no tienen alcaldía ni índice: su ficha solo muestra servicios y datos de contexto.</li>
  </ul>
  <p>¿Ves un error o tienes una propuesta? <a href="{escape(datos.sitio["repositorio"])}/issues/new/choose">Repórtalo en GitHub</a> o escribe a <a href="mailto:{escape(datos.sitio["correo"])}">{escape(datos.sitio["correo"])}</a>.</p>
</section>
"""
    return Pagina(
        "metodologia/",
        "Metodología",
        "Cómo se calcula el índice municipal: pilares, pesos, comparación entre pares, reglas y limitaciones.",
        contenido,
        clase="pagina-texto",
    )


APORTES = {
    "dane_divipola": "Código y nombre oficial de cada municipio",
    "sigep_pep": "Nombre del alcalde o alcaldesa",
}


# --- fuentes --------------------------------------------------------------------------------
def fuentes(datos: DatosSitio) -> Pagina:
    usa: dict[str, list[str]] = {}
    for ind in datos.indicadores.values():
        usa.setdefault(ind.fuente, []).append(ind.etiqueta)
    filas = "".join(
        f'<tr><th scope="row">{escape(f.organismo)}</th><td><a href="{escape(f.url)}" rel="noopener">{escape(f.titulo)}</a></td>'
        f"<td>{escape(', '.join(usa.get(f.clave, [])) or APORTES.get(f.clave, '—'))}</td><td>{escape(f.licencia)}</td></tr>"
        for f in datos.fuentes.values()
    )
    contenido = f"""
{miga("../", [("", "Inicio"), ("", "Fuentes")])}
<header class="cab">
  <h1>Fuentes de datos</h1>
  <p>Todas las cifras salen de fuentes oficiales y abiertas. Cada dato del sitio enlaza a su fuente. El detalle técnico de cada una (cómo se descarga, cómo se cruza con el código DIVIPOLA y sus problemas de calidad) está en el <a href="{escape(datos.sitio["repositorio"])}/blob/main/docs/fuentes.md">repositorio</a>.</p>
</header>
<div class="tabla-contenedor"><table class="tabla">
<thead><tr><th scope="col">Organismo</th><th scope="col">Conjunto de datos</th><th scope="col">Qué aporta</th><th scope="col">Licencia</th></tr></thead>
<tbody>{filas}</tbody></table></div>
"""
    return Pagina(
        "fuentes/",
        "Fuentes de datos",
        "Fuentes oficiales y abiertas de cada dato del índice municipal.",
        contenido,
        clase="pagina-texto",
    )


# --- acerca ---------------------------------------------------------------------------------
def acerca(datos: DatosSitio) -> Pagina:
    s = datos.sitio
    contenido = f"""
{miga("../", [("", "Inicio"), ("", "Acerca")])}
<header class="cab"><h1>Acerca del proyecto</h1></header>
<section>
  <p><strong>{escape(s["nombre"])}</strong> es un observatorio ciudadano, abierto y neutral. Muestra, para cada municipio de Colombia, si su alcaldía publica sus cuentas, qué servicios y seguridad recibe su población, cómo gestiona su presupuesto y su contratación, y qué dicen las mediciones oficiales de control. Cada cifra lleva su fuente.</p>
  <p>No toma partido político ni recibe financiación de partidos o campañas. La metodología es pública y cualquier cambio queda registrado en el repositorio.</p>
</section>
<section>
  <h2>Correcciones y derecho de réplica</h2>
  <p>Si una alcaldía o una persona encuentra un dato equivocado, puede reportarlo con el botón «Reportar un error en un dato» de cada ficha, en <a href="{escape(s["repositorio"])}/issues/new/choose">GitHub</a> o escribiendo a <a href="mailto:{escape(s["correo"])}">{escape(s["correo"])}</a>. Cada cambio queda en el historial público del repositorio.</p>
</section>
<section id="privacidad">
  <h2>Privacidad</h2>
  <p>Este sitio no usa cookies, no usa herramientas de analítica ni publicidad y no carga recursos de terceros, salvo el servicio que cuenta los pedidos de datos cuando está activo (corre en Cloudflare Workers: al ver «Lo que más piden los vecinos» o usar «Súmate al pedido», tu navegador lo consulta y Cloudflare ve tu IP). No recopila datos personales. Si usas «Súmate al pedido», se guarda el municipio, el dato y una huella cifrada de tu conexión (no la IP) para que cuentes una sola vez; se borra al año. Si escribes por correo o reportas un error en GitHub, esos datos los gestiona tu proveedor de correo o GitHub, donde los reportes son públicos.</p>
</section>
<section>
  <h2>Código y datos abiertos</h2>
  <p>El código está en <a href="{escape(s["repositorio"])}">GitHub</a> bajo licencia MIT. Los datos propios (relevamientos, cálculos e índice) se publican bajo <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es" rel="license noopener">CC BY-SA 4.0</a>: puedes usarlos y adaptarlos si citas la fuente y compartes lo que adaptes con la misma licencia. Los datos de terceros conservan la licencia de su fuente.</p>
  <p>¿Quieres ayudar? Lee la <a href="{escape(s["repositorio"])}/blob/main/CONTRIBUTING.md">guía para contribuir</a>.</p>
</section>
<section id="contacto">
  <h2>Escríbenos</h2>
  {formulario("contacto", datos, titulo="Enviar un mensaje", ayuda="Al enviar se abre tu correo con el mensaje listo.", asunto=True)}
</section>
"""
    return Pagina(
        "acerca/",
        "Acerca y privacidad",
        "Qué es el proyecto, cómo corregir un dato, privacidad y licencias.",
        contenido,
        ("formularios.js",),
        "pagina-texto",
    )


def no_encontrada(datos: DatosSitio) -> Pagina:
    contenido = """
<header class="cab">
  <h1>No encontramos esa página</h1>
  <p>Puede que el enlace esté mal escrito o que la página haya cambiado de lugar. Busca tu municipio o vuelve al <a href="./">inicio</a>.</p>
  <form class="buscador" data-busqueda action="ranking/" role="search">
    <svg class="buscador__ico" aria-hidden="true"><use href="#i-lupa"/></svg>
    <label class="visualmente-oculto" for="buscar-404">Busca tu municipio</label>
    <input id="buscar-404" name="q" type="search" placeholder="Busca tu municipio" autocomplete="off"
      role="combobox" aria-expanded="false" aria-controls="buscar-404-lista">
    <ul id="buscar-404-lista" class="busqueda__lista" role="listbox" hidden></ul>
  </form>
</header>
"""
    return Pagina(
        "404.html",
        "Página no encontrada",
        "Página no encontrada.",
        contenido,
        clase="pagina-texto",
        indexar=False,
    )
