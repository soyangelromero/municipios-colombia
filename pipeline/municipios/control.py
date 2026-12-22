"""Controles antes de publicar: evitan que una descarga incompleta termine en puntajes falsos.

Se compara lo nuevo con lo último guardado. Los límites son amplios a propósito: dejan pasar una
actualización normal y detienen los saltos que solo produce una fuente caída, un cambio de formato
o el vencimiento en bloque de un dato.
"""

from collections import defaultdict
from collections.abc import Iterable
from statistics import mean
from typing import Any

from municipios.comun.modelos import Observacion

COBERTURA_MINIMA = 0.8  # municipios con dato, por indicador, frente a la descarga anterior
CON_INDICE_MINIMO = 0.95  # municipios con índice, frente al anterior
CAMBIO_MEDIA_MAXIMO = 3.0  # puntos del índice promedio
CAMBIO_COLOR_MAXIMO = 0.2  # fracción de municipios que cambian de semáforo


class ControlFallido(Exception):
    """Lo nuevo difiere demasiado de lo anterior para reemplazarlo sin revisión."""


def revisar_observaciones(anteriores: list[dict[str, Any]], nuevas: Iterable[Observacion]) -> None:
    """Falla si la fuente no trae nada o si un indicador perdió a muchos de sus municipios."""
    antes: dict[str, set[str]] = defaultdict(set)
    ahora: dict[str, set[str]] = defaultdict(set)
    for o in anteriores:
        antes[o["indicador"]].add(o["divipola"])
    for o in nuevas:
        ahora[o.indicador].add(o.divipola)
    if not ahora:
        raise ControlFallido("la fuente no trajo ningún dato")
    perdidos = [
        f"{indicador} ({len(ahora[indicador])} municipios, antes {len(codigos)})"
        for indicador, codigos in antes.items()
        if len(ahora[indicador]) < COBERTURA_MINIMA * len(codigos)
    ]
    if perdidos:
        raise ControlFallido("descarga incompleta: " + ", ".join(perdidos))


def revisar_indice(anterior: dict[str, Any], nuevo: dict[str, Any]) -> None:
    """Falla si el índice salta. No compara entre versiones: ahí el cambio es deliberado."""
    if anterior["version"] != nuevo["version"]:
        return
    antes = {c: f for c, f in anterior["municipios"].items() if f["indice"] is not None}
    ahora = {c: f for c, f in nuevo["municipios"].items() if f["indice"] is not None}
    if not antes:
        return
    if len(ahora) < CON_INDICE_MINIMO * len(antes):
        raise ControlFallido(f"{len(ahora)} municipios con índice, antes {len(antes)}")
    media_antes = mean(f["indice"] for f in antes.values())
    media_ahora = mean(f["indice"] for f in ahora.values())
    if abs(media_ahora - media_antes) > CAMBIO_MEDIA_MAXIMO:
        raise ControlFallido(
            f"el índice promedio pasa de {media_antes:.1f} a {media_ahora:.1f} puntos"
        )
    comunes = antes.keys() & ahora.keys()
    cambian = sum(antes[c]["semaforo"] != ahora[c]["semaforo"] for c in comunes)
    if cambian > CAMBIO_COLOR_MAXIMO * len(comunes):
        raise ControlFallido(f"{cambian} de {len(comunes)} municipios cambian de color")
