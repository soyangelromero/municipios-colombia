"""Portada: buscador, mapa de todos los municipios, hallazgos y departamentos."""

from html import escape
from pathlib import Path

from municipios.exportar import formato
from municipios.exportar.datos_web import NOMBRES_GRUPOS, DatosSitio
from municipios.exportar.paginas import (
    CAPAS,
    _fecha_corta,
    _ld_sitio,
    _num,
    credito_foto,
    foto_img,
    lectura,
    mapa_en_linea,
)
from municipios.exportar.plantillas import Pagina, semaforo, tramo
from municipios.exportar.silueta import Siluetas
from municipios.fuentes.divipola import DEPARTAMENTOS


def _completo(datos: DatosSitio, codigo: str) -> bool:
    """Si el municipio tiene todos los componentes: con datos a medias no se destaca a nadie."""
    pilares = datos.indice[codigo].get("pilares", {}).values()
    return bool(pilares) and all((p.get("cobertura") or 0) >= 1 for p in pilares)


def _hallazgos(datos: DatosSitio, ranking: list[str]) -> str:
    """Cuatro lecturas calculadas con los datos vigentes; ninguna está escrita a mano."""
    lista: list[tuple[str, str, str]] = []
    # Servicios y Gestión se puntúan por percentil entre pares (promedian 50 por construcción):
    # entre grupos solo se puede comparar un pilar absoluto, como Transparencia.
    ciudades = datos.promedios_grupo.get("C", {}).get("T")
    menores = datos.promedios_grupo.get("G5", {}).get("T")
    if ciudades is not None and menores is not None and ciudades > menores:
        lista.append(
            (
                _num(ciudades - menores, 0),
                f"puntos de Transparencia separan a las ciudades ({_num(ciudades, 0)}) de los "
                f"municipios con menos capacidades ({_num(menores, 0)}).",
                "metodologia/#pares",
            )
        )
    altos = sum(1 for c in ranking if datos.indice[c]["semaforo"] == "verde")
    if ranking:
        lista.append(
            (
                f"{100 * altos / len(ranking):.0f} %",
                f"de los municipios llega al nivel alto: {formato.numero(altos)} de "
                f"{formato.numero(len(ranking))}.",
                "ranking/",
            )
        )
    con_menos = [c for c in ranking if datos.indice[c].get("grupo") == "G5"]
    if con_menos:
        c = con_menos[0]
        m, puesto = datos.municipios[c], datos.indice[c]["puesto"]["nacional"]
        lista.append(
            (
                f"{puesto}.º",
                f"puesto del país para {m.nombre} ({m.departamento}), del grupo de "
                "municipios con menos capacidades.",
                f"m/{m.slug}/",
            )
        )
    brechas = []
    for cod, municipios in datos.por_departamento().items():
        orden = sorted(
            (v, m.divipola)
            for m in municipios
            if (v := datos.valor(m.divipola, "indice")) is not None and _completo(datos, m.divipola)
        )
        if len(orden) > 1:
            brechas.append((orden[-1][0] - orden[0][0], cod, orden[0][1], orden[-1][1]))
    if brechas:
        brecha, cod, peor, mejor = max(brechas)
        nombre, slug = DEPARTAMENTOS[cod]
        lista.append(
            (
                _num(brecha, 0),
                f"puntos separan a {datos.municipios[mejor].nombre} de {datos.municipios[peor].nombre}: "
                f"{nombre} tiene la mayor brecha entre municipios con datos completos.",
                f"d/{slug}/",
            )
        )
    return "".join(
        f'<li><a href="{ruta}"><strong>{escape(cifra)}</strong><span>{escape(texto)}</span></a></li>'
        for cifra, texto, ruta in lista
    )


def _departamentos(datos: DatosSitio) -> str:
    """Una fila por departamento: del municipio más bajo al más alto, y el promedio."""
    filas = []
    for cod, municipios in datos.por_departamento().items():
        codigos = [m.divipola for m in municipios]
        valores = [v for c in codigos if (v := datos.valor(c, "indice")) is not None]
        promedio = datos.promedio(codigos)
        if promedio is None:
            continue
        nombre, slug = DEPARTAMENTOS[cod]
        minimo, maximo = min(valores), max(valores)
        filas.append(
            (
                -promedio,
                f'<li><a href="d/{slug}/"><span class="dp__nombre">{escape(nombre)}</span>'
                f'<span class="dp__pista" role="img" aria-label="Promedio {_num(promedio)}; entre {_num(minimo)} y {_num(maximo)}">'
                f'<i class="dp__rango" style="left:{minimo:.1f}%;right:{100 - maximo:.1f}%"></i>'
                f'<i class="dp__punto" style="left:{promedio:.1f}%;--c:var(--escala-{tramo(promedio)})"></i></span>'
                f"<b>{_num(promedio, 0)}</b></a></li>",
            )
        )
    return "".join(html for _, html in sorted(filas))


def _mejores(datos: DatosSitio, ranking: list[str], siluetas: Siluetas) -> str:
    """El municipio con mejor índice de cada grupo de capacidades."""
    tarjetas = []
    for grupo, nombre in NOMBRES_GRUPOS.items():
        codigo = next((c for c in ranking if datos.indice[c].get("grupo") == grupo), None)
        if codigo is None:
            continue
        m, fila = datos.municipios[codigo], datos.indice[codigo]
        foto = foto_img(
            datos, codigo, "", primera=False, tamanos="(max-width:620px) 72vw, 400px"
        ) or (siluetas.de(m.departamento_slug, codigo) or "")
        tarjetas.append(
            f'<li class="mj"><a href="m/{m.slug}/">'
            f'<span class="mj__foto" style="view-transition-name:foto-{codigo}">{foto}</span>'
            f'<span class="mj__grupo">{escape(nombre)}</span>'
            f'<span class="mj__nombre">{escape(m.nombre)} <b>{_num(fila["indice"], 0)}</b></span>'
            f'<span class="mj__dep">{escape(m.departamento)} {semaforo(fila["semaforo"])}</span></a>'
            f"{credito_foto(datos, codigo)}</li>"
        )
    return "".join(tarjetas)


def inicio(datos: DatosSitio, dir_mapas: Path) -> Pagina:
    ranking = datos.ranking()
    por_dep = datos.por_departamento()
    colores = {
        cod: tramo(datos.promedio([m.divipola for m in por_dep.get(cod, [])]))
        for cod in DEPARTAMENTOS
    }
    total = sum(1 for m in datos.municipios.values() if m.tipo in ("municipio", "isla"))
    capas = "".join(
        f'<button type="button" data-capa="{c}" aria-pressed="{"true" if c == "indice" else "false"}">{t}</button>'
        for c, t in CAPAS
    )
    mapa = mapa_en_linea(
        dir_mapas / "colombia.svg",
        colores,
        "Mapa de Colombia, coloreado según el índice de cada municipio",
    )
    pesos = "".join(
        f'<li style="--peso:{p.peso:g}"><b>{p.peso:g} %</b><h3>{escape(p.nombre)}</h3><p>{escape(p.descripcion)}</p></li>'
        for p in datos.config.pilares
    )
    contenido = f"""
<section class="po" data-portada>
  <div class="po__texto">
    <h1>¿Tu municipio muestra <mark>sus cuentas?</mark></h1>
    <p class="po__lede">Transparencia, servicios, gestión y control de los {formato.numero(total)} municipios de Colombia, con la fuente oficial de cada dato.</p>
    <form class="buscador" data-busqueda action="ranking/" role="search">
      <svg class="buscador__ico" aria-hidden="true"><use href="#i-lupa"/></svg>
      <label class="visualmente-oculto" for="buscar-portada">Busca tu municipio</label>
      <input id="buscar-portada" name="q" type="search" placeholder="Busca tu municipio"
        autocomplete="off" role="combobox" aria-expanded="false" aria-controls="buscar-portada-lista">
      <ul id="buscar-portada-lista" class="busqueda__lista" role="listbox" hidden></ul>
    </form>
  </div>
  <div class="po__mapa">{mapa}</div>
  <div class="po__panel">
    {lectura(datos, ranking, "Colombia")}
    <div class="po__capas" role="group" aria-label="Qué mostrar en el mapa">{capas}</div>
    <p class="po__fecha">Datos oficiales, actualizados el <a href="fuentes/">{_fecha_corta(datos.sitio["actualizado"])}</a>.</p>
  </div>
</section>

<section class="sc" aria-labelledby="t-hallazgos">
  <h2 id="t-hallazgos">Lo que muestran los datos</h2>
  <ul class="hz">{_hallazgos(datos, ranking)}</ul>
</section>

<section class="sc" aria-labelledby="t-dep">
  <div class="sc__cab"><h2 id="t-dep">Cómo va cada departamento</h2>
    <p>Ordenados por el índice promedio de sus municipios, que es el punto. La línea va del municipio más bajo al más alto, y la marca vertical señala el 50.</p></div>
  <ol class="dp">{_departamentos(datos)}</ol>
</section>

<section class="sc" aria-labelledby="t-mejores">
  <div class="sc__cab"><h2 id="t-mejores">El mejor de cada grupo</h2>
    <p>Un pueblo pequeño no se mide contra Medellín: cada municipio se compara con los de <a href="metodologia/#pares">capacidades parecidas</a>, según el DNP.</p></div>
  <ul class="mjs">{_mejores(datos, ranking, Siluetas(dir_mapas))}</ul>
  <p><a class="pill pill--claro" href="ranking/">Ver los {formato.numero(len(ranking))} municipios del ranking</a></p>
</section>

<section class="sc vp" id="vecinos-piden" data-vecinos aria-labelledby="vp-t">
  <div class="sc__cab"><h2 id="vp-t">Lo que más piden los vecinos</h2>
    <p>Datos que no encontramos en el sitio web de la alcaldía. Cada persona cuenta una vez. No mide calidad ni acusa a nadie.</p></div>
  <label class="vp-filtro"><span>Departamento</span><span class="sel"><select data-vp-dep><option value="">Todo el país</option></select></span></label>
  <div class="vp-tk" data-vp-cinta aria-live="polite" hidden></div>
  <div data-vp-cuerpo><p class="nota">Elige un municipio, mira qué datos no encontramos en su sitio y súmate al pedido. <a href="ranking/">Ver el ranking completo</a>.</p></div>
</section>

<section class="sc" aria-labelledby="t-mide">
  <div class="sc__cab"><h2 id="t-mide">Qué mide el índice</h2>
    <p>Un número de 0 a 100. El ancho de cada bloque es lo que pesa. <a href="metodologia/">Cómo se calcula, paso a paso</a></p></div>
  <ol class="ps">{pesos}</ol>
</section>
"""
    return Pagina(
        "",
        datos.sitio["nombre"],
        datos.sitio["descripcion"],
        contenido,
        ("inicio.js",),
        "pagina-inicio",
        titulo_seo=f"Municipios Colombia: transparencia y servicios de los {formato.numero(total)} municipios",
        jsonld=tuple(_ld_sitio(datos)),
    )
