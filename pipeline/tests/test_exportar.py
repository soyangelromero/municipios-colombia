import pytest

from municipios.exportar import formato
from municipios.exportar.paginas import sigla, tramo
from municipios.exportar.plantillas import Pagina, barra, documento, semaforo
from municipios.exportar.portada import _de_cada
from municipios.exportar.sitio import versionar_html, versionar_js


@pytest.mark.parametrize(
    ("valor", "decimales", "esperado"),
    [(1234567.89, 0, "1.234.568"), (1234.5, 1, "1.234,5"), (None, 0, "—")],
)
def test_numero_en_formato_colombiano(valor, decimales, esperado):
    assert formato.numero(valor, decimales) == esperado


@pytest.mark.parametrize(
    ("valor", "unidad", "esperado"),
    [
        (1.2e12, "pesos corrientes", "$ 1,2 billones"),
        (345e9, "pesos corrientes", "$ 345 mil millones"),
        (1.04e6, "pesos corrientes", "$ 1 millón"),
        (1.4e6, "pesos corrientes", "$ 1,4 millones"),
        (12.3e6, "pesos corrientes", "$ 12 millones"),
        (1.0e12, "pesos corrientes", "$ 1 billón"),
        (2650826, "pesos por habitante", "$ 2.650.826"),
        (87.04, "% del gasto comprometido", "87,0 %"),
        (100, "sí/no", "Sí"),
        (0, "sí/no", "No"),
        (670.4, "habitantes por km²", "670 hab./km²"),
        (207.3, "km²", "207 km²"),
        (138796, "personas (proyección)", "138.796"),
    ],
)
def test_segun_unidad(valor, unidad, esperado):
    assert formato.segun_unidad(valor, unidad) == esperado


def test_periodo_legible():
    assert formato.periodo("2026-01/2026-08") == "ene-ago 2026"
    assert formato.periodo("2019-S2") == "2.º sem. 2019"
    assert formato.periodo("2026-10") == "oct 2026"
    assert formato.periodo("2025") == "2025"


@pytest.mark.parametrize(
    ("ruta", "raiz"),
    [("", ""), ("ranking/", "../"), ("m/boyaca--samaca/", "../../"), ("404.html", "")],
)
def test_raiz_relativa_de_cada_pagina(ruta, raiz):
    assert Pagina(ruta, "t", "d", "").raiz == raiz


def test_fragmentos_y_escala():
    assert "semaforo--verde" in semaforo("verde", 81.4) and "81,4" in semaforo("verde", 81.4)
    assert "Sin índice" in semaforo(None)
    assert "sin dato" in barra(None)
    assert "width:55.0%" in barra(55)
    assert [tramo(v) for v in (None, 10, 45, 55, 65, 95)] == ["sin", "e1", "e2", "e3", "e4", "e5"]
    assert sigla("cgr_cuipo_gastos") == "Contraloría (CUIPO)"


def test_leer_transparencia_auto_agrupa_por_municipio(tmp_path):
    from municipios.exportar.datos_web import leer_transparencia_auto

    ruta = tmp_path / "t.csv"
    ruta.write_text(
        "divipola,criterio,resultado\n05001,pqrsd,enlace_encontrado\n05001,datos_abiertos,no_encontrado\n08001,pqrsd,error\n",
        encoding="utf-8",
    )
    datos = leer_transparencia_auto(ruta)
    assert len(datos["05001"]) == 2
    assert datos["08001"][0]["resultado"] == "error"
    assert leer_transparencia_auto(tmp_path / "no.csv") == {}


def test_url_reporte_prellena_el_issue():
    from types import SimpleNamespace

    from municipios.exportar.datos_web import url_reporte

    m = SimpleNamespace(nombre="Sopó", departamento="Cundinamarca")
    datos = SimpleNamespace(
        municipios={"25758": m}, sitio={"repositorio": "https://github.com/x/y"}
    )
    url = url_reporte(datos, "25758")
    assert url.startswith("https://github.com/x/y/issues/new?template=error-en-dato.yml")
    assert "25758" in url and "Sop%C3%B3" in url


def test_documento_incluye_seo_basico():
    sitio = {
        "nombre": "Sitio",
        "url_base": "https://x.org/s/",
        "idioma": "es-CO",
        "repositorio": "https://github.com/x/y",
        "actualizado": "2026-10-18",
        "correo": "a@b.c",
    }
    pagina = Pagina(
        "m/a/",
        "A",
        "Descripción",
        "<p>hola</p>",
        titulo_seo="Título completo | Sitio",
        jsonld=({"@type": "Thing", "name": "</script><b>"},),
    )
    html = documento(pagina, sitio)
    assert "<title>Título completo | Sitio</title>" in html
    assert 'rel="canonical" href="https://x.org/s/m/a/"' in html
    assert 'property="og:image" content="https://x.org/s/assets/img/og.jpg"' in html
    assert "noindex" not in html
    assert "</script><b>" not in html  # el JSON-LD escapa «</»
    assert 'type="application/ld+json"' in html
    sin_indexar = documento(Pagina("404.html", "x", "y", "", indexar=False), sitio)
    assert 'name="robots" content="noindex, follow"' in sin_indexar


def test_los_hallazgos_usan_proporciones_faciles_de_decir():
    assert [_de_cada(x) for x in (0.588, 0.329, 0.874, 0.51)] == [(6, 10), (1, 3), (9, 10), (1, 2)]


def test_los_archivos_de_interfaz_llevan_la_version_publicada():
    html = '<link href="../../assets/css/carta.css"><img src="assets/fotos/1.webp">'
    assert versionar_html(html, "abc") == html.replace("carta.css", "carta.css?v=abc")
    js = "import './comun.js'; new URL('../css/historia.css', u); f('data/x.json')"
    assert versionar_js(js, "abc") == js.replace("comun.js", "comun.js?v=abc").replace(
        "historia.css", "historia.css?v=abc"
    )
