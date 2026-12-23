from datetime import date

from municipios.comun import periodos
from municipios.fuentes import secop, seguridad


def test_diciembre_sigue_siendo_un_anio_sin_terminar():
    """Si contara como completo, el índice compararía un año a medias desde el 1 de diciembre."""
    assert periodos.en_curso(2026, 12) == "2026-01/2026-12"
    assert seguridad.periodo(2026, date(2026, 12, 20)) == "2026-01/2026-12"
    assert seguridad.periodo(2026, date(2026, 12, 31)) == "2026"
    filas = [
        {"nit_entidad": "890905211", "anio": a, "contratos": 1, "valor": 5} for a in (2025, 2026)
    ]
    resultado = secop.normalizar(
        filas, lambda fila: {"890905211": "05001"}.get(fila["nit_entidad"]), date(2026, 12, 1)
    )
    assert {o.periodo for o in resultado.observaciones} == {"2025", "2026-01/2026-12"}
