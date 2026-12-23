"""El mapa por municipios se superpone al de departamentos: deben coincidir punto por punto."""

import re

from municipios.exportar.mapa_svg import Forma, svg


def _cuadro(x: float, y: float, lado: float) -> list:
    return [[(x, y), (x + lado, y), (x + lado, y + lado), (x, y + lado), (x, y)]]


def _islas(dibujo: str) -> list[str]:
    return re.findall(r'data-codigo="88[^"]*"[^>]* d="([^"]*)"', dibujo)


def test_las_islas_coinciden_entre_el_mapa_departamental_y_el_municipal():
    continente = _cuadro(0, 0, 1000)
    san_andres, providencia = _cuadro(-900, 1400, 100), _cuadro(-500, 1500, 60)
    santa_catalina = _cuadro(-480, 1561, 20)  # contigua a Providencia, demasiado chica para celda

    departamental = svg(
        [
            Forma("05", "", "", [continente]),
            Forma("88", "", "", [san_andres, providencia, santa_catalina]),
        ],
        "x",
        "departamentos",
        recuadro={"88"},
    )
    municipal = svg(
        [
            Forma("05001", "", "", [continente]),
            Forma("88001", "", "", [san_andres]),
            Forma("88564", "", "", [providencia, santa_catalina]),
        ],
        "x",
        "municipios",
        recuadro={"88001", "88564"},
    )
    assert len(_islas(departamental)) == 2
    assert _islas(municipal) == _islas(departamental)
