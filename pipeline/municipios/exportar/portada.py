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
    enlaces_fuente,
    foto_img,
    lectura,
    mapa_en_linea,
)
from municipios.exportar.plantillas import Pagina, semaforo, tramo
from municipios.exportar.silueta import Siluetas
from municipios.fuentes.divipola import DEPARTAMENTOS

PROPORCIONES = ((1, 4), (1, 3), (1, 2), (2, 3), (3, 4), *((n, 10) for n in range(1, 10)))


def _de_cada(parte: float) -> tuple[int, int]:
    """La proporción fácil de decir más cercana: 0,59 -> (6, 10); 0,33 -> (1, 3)."""
    return min(PROPORCIONES, key=lambda p: abs(p[0] / p[1] - parte))


def _hallazgos(datos: DatosSitio, ranking: list[str]) -> str:
    """Cuatro hechos que se entienden sin conocer el índice; se calculan con los datos vigentes."""

    def con(indicador: str) -> list[dict]:
        filas = (datos.indice[c]["datos"] for c in ranking)
        return [f[indicador] for f in filas if indicador in f]

    lista: list[tuple[str, str, str, list[dict]]] = []

    def proporcion(parte: float, singular: str, plural: str, usados: list[dict]) -> None:
        n, de = _de_cada(parte)
        lista.append((str(n), f"de cada {de}", singular if n == 1 else plural, usados))

    contratan = [
        (f["contratos_valor"], f["pct_contratacion_directa"])
        for f in (datos.indice[c]["datos"] for c in ranking)
        if "contratos_valor" in f and "pct_contratacion_directa" in f
    ]
    if total := sum(v["valor"] for v, _ in contratan):
        directa = sum(v["valor"] * p["valor"] / 100 for v, p in contratan)
        texto = (
            "que contrataron las alcaldías se {} sin licitación ni concurso. "
            "Es la contratación directa, que la ley permite en ciertos casos."
        )
        proporcion(
            directa / total,
            "peso " + texto.format("entregó"),
            "pesos " + texto.format("entregaron"),
            [p for _, p in contratan],
        )
    if auditadas := con("ita_auditoria"):
        texto = "menos de 50 sobre 100 en publicar la información que exige la ley."
        proporcion(
            sum(d["valor"] < 50 for d in auditadas) / len(auditadas),
            f"alcaldías que revisó la Procuraduría sacó {texto}",
            f"alcaldías que revisó la Procuraduría sacaron {texto}",
            auditadas,
        )
    if ingresos := con("dependencia_transferencias"):
        texto = "de la plata que le giran: más de la mitad de sus ingresos son transferencias, como las de la Nación."
        proporcion(
            sum(d["valor"] > 50 for d in ingresos) / len(ingresos),
            f"municipios vive {texto}",
            f"municipios viven {texto.replace('le giran', 'les giran')}",
            ingresos,
        )
    homicidios = con("tasa_homicidios")
    if sin_homicidios := sum(d["valor"] == 0 for d in homicidios):
        desde, _, hasta = homicidios[0]["periodo"].partition("-")
        lista.append(
            (
                formato.numero(sin_homicidios),
                "municipios" if sin_homicidios > 1 else "municipio",
                f"sin un solo homicidio registrado entre {desde} y {hasta}.",
                homicidios,
            )
        )
    return "".join(
        f"<li><strong>{escape(cifra)} <small>{escape(unidad)}</small></strong>"
        f"<p>{escape(texto)}</p><small>{_origen(datos, usados)}</small></li>"
        for cifra, unidad, texto, usados in lista
    )


def _origen(datos: DatosSitio, usados: list[dict]) -> str:
    """Fuentes y período de un hallazgo: «SECOP I · SECOP II, 2025»."""
    claves = sorted({c for d in usados for c in d["fuentes"] if not c.startswith("dane_")})
    anios = sorted({a for d in usados for a in d["periodo"].split("-")})
    periodo = anios[0] if len(anios) == 1 else f"{anios[0]} a {anios[-1]}"
    return f"{enlaces_fuente(datos, claves)}, {periodo}"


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
  <h2 id="t-hallazgos">Los municipios de Colombia en cuatro datos</h2>
  <ul class="hz">{_hallazgos(datos, ranking)}</ul>
</section>

<section class="sc" aria-labelledby="t-mide">
  <div class="sc__cab"><h2 id="t-mide">Qué mide el índice</h2>
    <p>A cada municipio le ponemos una nota de 0 a 100: entre más alta, mejor. Junta cuatro temas, y el ancho de cada bloque es lo que pesa. <a href="metodologia/">Cómo se calcula, paso a paso</a></p></div>
  <ol class="ps">{pesos}</ol>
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
    <p>Datos que la gente quiere que su alcaldía publique. Cada persona cuenta una vez. No mide calidad ni acusa a nadie.</p></div>
  <label class="vp-filtro"><span>Departamento</span><span class="sel"><select data-vp-dep><option value="">Todo el país</option></select></span></label>
  <div class="vp-tk" data-vp-cinta aria-live="polite" hidden></div>
  <div data-vp-cuerpo><p class="nota">Elige un municipio y pide los datos que quieres que su alcaldía publique. <a href="ranking/">Ver el ranking completo</a>.</p></div>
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
