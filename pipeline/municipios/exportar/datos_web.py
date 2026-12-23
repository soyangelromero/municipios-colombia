"""Reúne lo que necesita el sitio (municipios, índice, fichas, fuentes) y exporta los JSON.

JSON publicados en dist/data/ (los lee el JavaScript; las páginas HTML ya traen las cifras):
- pais.json: resumen liviano de todos los municipios, para buscador, mapa y ranking.
- m/<codigo>.json: ficha completa de un municipio, para el comparador.
- indice.json: configuración del índice, fichas de indicadores y fuentes.
"""

import csv
import tomllib
from bisect import bisect_right
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from functools import cached_property
from pathlib import Path
from statistics import mean
from typing import Any
from urllib.parse import urlencode

from municipios.comun.modelos import Fuente, Indicador, Municipio
from municipios.comun.registro import cargar_fuentes, cargar_indicadores
from municipios.comun.salida import escribir_json, leer_json
from municipios.config import DIR_CONFIG, RAIZ
from municipios.fuentes.divipola import DEPARTAMENTOS
from municipios.indice.calculo import Config, cargar_config

NOMBRES_GRUPOS = {
    "C": "Ciudades",
    "G1": "Grupo 1 (capacidades altas)",
    "G2": "Grupo 2 (medio-altas)",
    "G3": "Grupo 3 (medias)",
    "G4": "Grupo 4 (medio-bajas)",
    "G5": "Grupo 5 (bajas)",
}


CORTES_ESCALA = (40, 50, 60, 70)  # límites de los cinco tramos de color
RUTA_TRANSPARENCIA_AUTO = RAIZ / "datos" / "relevamiento" / "transparencia_automatica.csv"
DIR_FOTOS = RAIZ / "datos" / "fotos"


def leer_transparencia_auto(ruta: Path) -> dict[str, list[dict[str, str]]]:
    """Lee el relevamiento automático agrupado por código DIVIPOLA ({} si no existe)."""
    if not ruta.exists():
        return {}
    por_municipio: dict[str, list[dict[str, str]]] = defaultdict(list)
    with ruta.open(encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            por_municipio[fila["divipola"]].append(fila)
    return dict(por_municipio)


def leer_alcaldes(ruta: Path) -> dict[str, dict[str, str]]:
    """Alcalde vigente por código DIVIPOLA ({} si todavía no se descargó)."""
    return leer_json(ruta)["alcaldes"] if ruta.exists() else {}


def leer_fotos(dir_fotos: Path) -> dict[str, dict[str, str]]:
    """Crédito de las fotos con licencia libre, por código DIVIPOLA ({} si no hay)."""
    ruta = dir_fotos / "fotos.csv"
    if not ruta.exists():
        return {}
    with ruta.open(encoding="utf-8", newline="") as f:
        return {
            fila["divipola"]: fila
            for fila in csv.DictReader(f)
            if (dir_fotos / f"{fila['divipola']}-1080.webp").exists()
        }


@dataclass
class DatosSitio:
    sitio: dict[str, Any]
    config: Config
    indicadores: dict[str, Indicador]
    fuentes: dict[str, Fuente]
    municipios: dict[str, Municipio]
    indice: dict[str, dict[str, Any]]
    anios_referencia: dict[str, int | None]
    # Revisión automática del menú de transparencia: código -> filas (una por criterio).
    transparencia_auto: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    # Alcalde vigente (SIGEP II): código -> {nombre, desde, fuente}. Solo donde no hay duda.
    alcaldes: dict[str, dict[str, str]] = field(default_factory=dict)
    # Fotos con licencia libre: código -> {autor, licencia, url_licencia, url_pagina, …}.
    fotos: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def cargar(cls, dir_intermedios: Path, generado: str) -> "DatosSitio":
        with (DIR_CONFIG / "sitio.toml").open("rb") as f:
            sitio = tomllib.load(f)
        sitio["actualizado"] = generado
        municipios = {
            m["divipola"]: Municipio(**m)
            for m in leer_json(dir_intermedios / "municipios.json")["municipios"]
        }
        indice = leer_json(dir_intermedios / "indice.json")
        return cls(
            sitio=sitio,
            config=cargar_config(),
            indicadores=cargar_indicadores(),
            fuentes=cargar_fuentes(),
            municipios=municipios,
            indice=indice["municipios"],
            anios_referencia=indice["anios_referencia"],
            transparencia_auto=leer_transparencia_auto(RUTA_TRANSPARENCIA_AUTO),
            fotos=leer_fotos(DIR_FOTOS),
            alcaldes=leer_alcaldes(dir_intermedios / "alcaldes.json"),
        )

    # --- consultas útiles para las páginas -------------------------------------------------
    def por_departamento(self) -> dict[str, list[Municipio]]:
        grupos: dict[str, list[Municipio]] = defaultdict(list)
        for m in sorted(self.municipios.values(), key=lambda m: m.nombre):
            grupos[m.departamento_codigo].append(m)
        return grupos

    def promedio(self, codigos: list[str], campo: str = "indice") -> float | None:
        valores = [v for c in codigos if (v := self.valor(c, campo)) is not None]
        return round(mean(valores), 1) if valores else None

    def valor(self, codigo: str, campo: str) -> float | None:
        """Índice ('indice') o puntaje de un pilar ('T', 'S', 'G', 'C')."""
        fila = self.indice.get(codigo, {})
        if campo == "indice":
            return fila.get("indice")
        pilar = fila.get("pilares", {}).get(campo)
        return pilar["puntaje"] if pilar and pilar.get("valido") else None

    @cached_property
    def promedios_grupo(self) -> dict[str, dict[str, float | None]]:
        """Promedio del índice y de cada pilar en cada grupo de capacidades."""
        codigos: dict[str, list[str]] = defaultdict(list)
        for codigo, fila in self.indice.items():
            if fila.get("grupo"):
                codigos[fila["grupo"]].append(codigo)
        return {
            grupo: {campo: self.promedio(lista, campo) for campo in ("indice", "T", "S", "G", "C")}
            for grupo, lista in codigos.items()
        }

    @cached_property
    def cumplidos_por_casi_todos(self) -> set[str]:
        """Componentes en los que más de la mitad de los municipios llega al máximo.

        Cumplirlos no distingue a nadie: la ficha no los presenta como fortaleza.
        """
        puntajes: dict[str, list[float]] = defaultdict(list)
        for fila in self.indice.values():
            for id_, componente in fila.get("componentes", {}).items():
                if componente.get("puntaje") is not None:
                    puntajes[id_].append(componente["puntaje"])
        return {id_ for id_, v in puntajes.items() if sum(x >= 99 for x in v) > len(v) / 2}

    def tramos(self, codigos: list[str], campo: str = "indice") -> list[int]:
        """Cuántos municipios hay en cada tramo de la escala de color (de menor a mayor)."""
        conteo = [0] * (len(CORTES_ESCALA) + 1)
        for c in codigos:
            if (v := self.valor(c, campo)) is not None:
                conteo[bisect_right(CORTES_ESCALA, v)] += 1
        return conteo

    def ranking(self) -> list[str]:
        con = [c for c, f in self.indice.items() if f.get("indice") is not None]
        return sorted(con, key=lambda c: (self.indice[c]["puesto"]["nacional"], c))


def url_reporte(datos: DatosSitio, codigo: str) -> str:
    """Issue de GitHub prellenado para reportar un error en la ficha de un municipio."""
    m = datos.municipios[codigo]
    return (
        datos.sitio["repositorio"]
        + "/issues/new?"
        + urlencode(
            {
                "template": "error-en-dato.yml",
                "title": f"[Dato] {m.nombre} ({m.departamento}): ",
                "municipio": f"{m.nombre}, {m.departamento} ({codigo})",
            }
        )
    )


def _foto_json(datos: DatosSitio, codigo: str) -> dict[str, str] | None:
    f = datos.fotos.get(codigo)
    if not f:
        return None
    return {k: f[k] for k in ("autor", "licencia", "url_licencia", "url_pagina")}


def _auto_json(datos: DatosSitio, codigo: str) -> dict[str, Any] | None:
    """Revisión automática del sitio web de la alcaldía (no puntúa), o None si no se hizo."""
    filas = datos.transparencia_auto.get(codigo)
    if not filas:
        return None
    return {
        "fecha": filas[0]["fecha"],
        "sitio": filas[0]["sitio"],
        "criterios": [
            [f["criterio"], f["resultado"], f["evidencia"], f.get("detalle", "")] for f in filas
        ],
    }


def _ficha_json(datos: DatosSitio, codigo: str) -> dict[str, Any]:
    m = datos.municipios[codigo]
    fila = datos.indice[codigo]
    return {
        "foto": _foto_json(datos, codigo),
        "auto": _auto_json(datos, codigo),
        "alcalde": datos.alcaldes.get(codigo),
        "reportar": url_reporte(datos, codigo),
        "codigo": codigo,
        "nombre": m.nombre,
        "slug": m.slug,
        "departamento": m.departamento,
        "departamento_slug": m.departamento_slug,
        "tipo": m.tipo,
        "grupo": fila.get("grupo"),
        "indice": fila.get("indice"),
        "semaforo": fila.get("semaforo"),
        "tope": fila.get("tope"),
        "motivo_sin_indice": fila.get("motivo_sin_indice"),
        "puesto": fila.get("puesto"),
        "rango_puestos": fila.get("rango_puestos"),
        "pilares": fila.get("pilares", {}),
        "componentes": fila.get("componentes", {}),
        "datos": fila.get("datos", {}),
    }


def exportar(datos: DatosSitio, destino: Path) -> None:
    destino.mkdir(parents=True, exist_ok=True)
    campos = [
        "codigo", "nombre", "slug", "dep", "grupo", "indice", "semaforo", "puesto",
        "T", "S", "G", "C", "poblacion",
    ]  # fmt: skip
    filas = []
    for codigo, m in sorted(datos.municipios.items()):
        f = datos.indice.get(codigo, {})
        poblacion = f.get("datos", {}).get("poblacion", {}).get("valor")
        filas.append(
            [
                codigo,
                m.nombre,
                m.slug,
                m.departamento_codigo,
                f.get("grupo"),
                f.get("indice"),
                f.get("semaforo"),
                (f.get("puesto") or {}).get("nacional"),
                *(datos.valor(codigo, p) for p in "TSGC"),
                poblacion,
            ]
        )
    por_dep = datos.por_departamento()
    departamentos = {
        cod: {
            "nombre": nombre,
            "slug": slug,
            "municipios": len(por_dep.get(cod, [])),
            **{
                campo: datos.promedio([m.divipola for m in por_dep.get(cod, [])], campo)
                for campo in ("indice", "T", "S", "G", "C")
            },
        }
        for cod, (nombre, slug) in DEPARTAMENTOS.items()
    }
    escribir_json(
        destino / "pais.json",
        {
            "generado": datos.sitio["actualizado"],
            "version": datos.config.version,
            "campos": campos,
            "municipios": filas,
            "departamentos": departamentos,
            "grupos": NOMBRES_GRUPOS,
        },
        compacto=True,
    )
    escribir_json(
        destino / "departamentos.json",
        {
            "generado": datos.sitio["actualizado"],
            "departamentos": {
                cod: d
                | {
                    "tramos": {
                        campo: datos.tramos([m.divipola for m in por_dep.get(cod, [])], campo)
                        for campo in ("indice", "T", "S", "G", "C")
                    }
                }
                for cod, d in departamentos.items()
            },
            "grupos": NOMBRES_GRUPOS,
        },
        compacto=True,
    )
    escribir_json(
        destino / "indice.json",
        {
            "version": datos.config.version,
            "semaforo": datos.config.semaforo,
            "pilares": [
                {
                    "id": p.id,
                    "nombre": p.nombre,
                    "peso": p.peso,
                    "descripcion": p.descripcion,
                    "componentes": [asdict(c) for c in p.componentes],
                }
                for p in datos.config.pilares
            ],
            "contexto": list(datos.config.contexto),
            "indicadores": {k: asdict(v) for k, v in datos.indicadores.items()},
            "fuentes": {k: asdict(v) for k, v in datos.fuentes.items()},
            "anios_referencia": datos.anios_referencia,
        },
        compacto=True,
    )
    for codigo in datos.municipios:
        escribir_json(destino / "m" / f"{codigo}.json", _ficha_json(datos, codigo), compacto=True)
