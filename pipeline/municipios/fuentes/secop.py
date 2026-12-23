"""SECOP I y II (Colombia Compra Eficiente): contratos firmados por cada alcaldía, por año.

Las alcaldías publican en una plataforma, en la otra o en ambas, así que se leen las dos. Se agrega
en la API por entidad, año y modalidad, y cada plataforma da sus propios indicadores (los de
SECOP I llevan el prefijo «secop1_»); el índice las suma.

Cómo se sabe de qué alcaldía es cada contrato:
- SECOP II se cruza por NIT. Sale de las entidades cuyo nombre indica alcaldía o municipio (y no
  concejo, personería, hospital, empresa…), por departamento y ciudad, o por el nombre; lo que
  falte se completa con el NIT del ITA.
- SECOP I se cruza por el departamento y el municipio de cada fila, con la misma regla de nombres.
  Sus NIT no sirven: muchas alcaldías aparecen con el de otra (Campamento, con el de Caloto).
Solo cuenta la administración central, no los entes descentralizados.

Valores imposibles: algunos contratos tienen ceros de más. Un contrato se cuenta, pero su valor no
se suma, si supera todo lo que el municipio gastó ese año o si es de mínima cuantía y pasa de
`TOPE_MINIMA_CUANTIA`, muy por encima del máximo legal (unos 100 salarios mínimos).
"""

import logging
import re
from collections import defaultdict
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from municipios.comun import periodos
from municipios.comun.contexto import Contexto, Resultado
from municipios.comun.cruce import Cruce, clave
from municipios.comun.modelos import Observacion
from municipios.comun.salida import leer_json
from municipios.config import DIR_INTERMEDIOS
from municipios.fuentes import ita

log = logging.getLogger(__name__)

ES_ALCALDIA = re.compile(r"\b(ALCALDIA|MUNICIPIO|DISTRITO)\b")
NO_ES_ALCALDIA = re.compile(
    r"\b(CONCEJO|PERSONERIA|CONTRALORIA|HOSPITAL|ESE|E S E|INSTITUTO|INSTITUCION|EMPRESA|"
    r"EMPRESAS|ESP|E S P|COLEGIO|UNIVERSIDAD|TERMINAL|AREA METROPOLITANA|ASOCIACION|"
    r"CORPORACION|FONDO|BOMBEROS|ACUEDUCTO|TRANSITO|LOTERIA|CAJA|CENTRO)\b"
)
PREFIJO_ALCALDIA = re.compile(
    r"^(ALCALDIA|MUNICIPIO|DISTRITO)( (MUNICIPAL|DISTRITAL|ESPECIAL))?( DE| DEL)? "
)

FUENTE = "cce_secop2_contratos"
CONJUNTO = "jbjy-vk9h"
FUENTE_1 = "cce_secop1_procesos"
CONJUNTO_1 = "f789-7hwg"
ANIOS = 3  # el año en curso y los dos anteriores
MODALIDADES_DIRECTAS = frozenset(
    {
        "Contratación directa",
        "Contratación Directa (con ofertas)",
        "Contratación Directa (Ley 1150 de 2007)",  # así la llama SECOP I
    }
)
# En SECOP I hay procesos sin contrato (convocados, descartados…): estos estados sí lo tienen.
ESTADOS_FIRMADOS = ("Celebrado", "Liquidado", "Terminado sin Liquidar")
VALOR_GRANDE = 3_000_000_000  # se revisan uno a uno; ningún municipio gasta menos que esto al año
TOPE_MINIMA_CUANTIA = 1_000_000_000
INDICADORES = (
    "contratos_numero",
    "contratos_valor",
    "contratos_directa_numero",
    "contratos_directa_valor",
)
PREFIJO_1 = "secop1_"


def _rango_de_fechas(hoy: date) -> str:
    # Sin filtrar por «orden»: SECOP clasifica algunas alcaldías como «Nacional» (p. ej. Toledo).
    return (
        f"fecha_de_firma >= '{hoy.year - ANIOS + 1}-01-01T00:00:00'"
        f" AND fecha_de_firma < '{hoy.year + 1}-01-01T00:00:00'"
    )


def descargar(contexto: Contexto, hoy: date) -> list[dict[str, Any]]:
    return contexto.cliente.consultar(
        CONJUNTO,
        select="nit_entidad, date_extract_y(fecha_de_firma) AS anio,"
        " modalidad_de_contratacion AS modalidad, count(*) AS contratos,"
        " sum(valor_del_contrato) AS valor",
        where=_rango_de_fechas(hoy),
        group="nit_entidad, anio, modalidad",
        refrescar=contexto.refrescar,
    )


def descargar_entidades(contexto: Contexto, hoy: date) -> list[dict[str, Any]]:
    """Entidades con contratos: NIT, nombre, departamento y ciudad."""
    return contexto.cliente.consultar(
        CONJUNTO,
        select="nit_entidad, nombre_entidad, departamento, ciudad, count(*) AS contratos",
        where=_rango_de_fechas(hoy),
        group="nit_entidad, nombre_entidad, departamento, ciudad",
        refrescar=contexto.refrescar,
    )


def descargar_grandes(contexto: Contexto, hoy: date) -> list[dict[str, Any]]:
    """Contratos lo bastante grandes como para revisar si su valor es posible."""
    return contexto.cliente.consultar(
        CONJUNTO,
        select="nit_entidad, date_extract_y(fecha_de_firma) AS anio,"
        " modalidad_de_contratacion AS modalidad, valor_del_contrato AS valor, id_contrato",
        where=f"{_rango_de_fechas(hoy)} AND (valor_del_contrato > {VALOR_GRANDE}"
        " OR (upper(modalidad_de_contratacion) like '%NIMA CUANT%'"
        f" AND valor_del_contrato > {TOPE_MINIMA_CUANTIA}))",
        order="id_contrato",
        refrescar=contexto.refrescar,
    )


def descargar_1(contexto: Contexto, hoy: date) -> list[dict[str, Any]]:
    """Contratos de las alcaldías en SECOP I, uno por fila y sin repetir.

    Se traen sin agrupar: la API no alcanza a quitar repetidos, y SECOP I repite un contrato en
    varias filas (en 2025, el 8 % de ellas, que inflaban el valor un 21 %).
    """
    estados = ", ".join(f"'{e}'" for e in ESTADOS_FIRMADOS)
    contratos: dict[str, dict[str, Any]] = {}
    for anio in range(hoy.year - ANIOS + 1, hoy.year + 1):
        filas = contexto.cliente.consultar(
            CONJUNTO_1,
            select="uid, nit_de_la_entidad, nombre_entidad, departamento_entidad,"
            " municipio_entidad, anno_firma_contrato, modalidad_de_contratacion,"
            " valor_contrato_con_adiciones AS valor",
            where=f"anno_firma_contrato = '{anio}' AND estado_del_proceso IN ({estados})"
            " AND nombre_entidad like '%ALCALD%'",
            order=":id",
            refrescar=contexto.refrescar,
        )
        contratos.update(sin_repetir(filas))
    return [_como_secop2(fila) for fila in contratos.values()]


def sin_repetir(filas: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Una fila por contrato de SECOP I (las repetidas son idénticas en valor y modalidad)."""
    return {fila["uid"]: fila for fila in filas}


def _como_secop2(fila: dict[str, Any]) -> dict[str, Any]:
    """Una fila de SECOP I con los nombres de columna de SECOP II."""
    return {
        "nit_entidad": fila.get("nit_de_la_entidad", ""),
        "nombre_entidad": fila.get("nombre_entidad", ""),
        "departamento": fila.get("departamento_entidad", ""),
        "ciudad": fila.get("municipio_entidad", ""),
        "anio": fila["anno_firma_contrato"],
        "modalidad": fila.get("modalidad_de_contratacion"),
        "contratos": 1,
        "valor": fila.get("valor"),
    }


def alcaldia(entidad: dict[str, Any], cruce: Cruce) -> str | None:
    """DIVIPOLA de la entidad si es una alcaldía, o None.

    Se identifica la alcaldía por el nombre y el municipio por la ciudad declarada; si la ciudad
    no está definida, por el nombre sin el prefijo («ALCALDIA MUNICIPAL DE …»).
    """
    if not es_alcaldia(entidad.get("nombre_entidad", "")):
        return None
    departamento, ciudad = entidad.get("departamento", ""), entidad.get("ciudad", "")
    codigo = None
    if ciudad and clave(ciudad) != "NO DEFINIDO":
        codigo = cruce.municipio(departamento, ciudad)
    if codigo is None:
        nombre = PREFIJO_ALCALDIA.sub("", clave(entidad["nombre_entidad"]))
        codigo = cruce.municipio(departamento, nombre)
    return codigo


def alcaldias_por_nombre(entidades: list[dict[str, Any]], cruce: Cruce) -> dict[str, str]:
    """NIT → DIVIPOLA de las entidades de SECOP II que son alcaldías."""
    return {
        ita.nit(entidad["nit_entidad"]): codigo
        for entidad in entidades
        if (codigo := alcaldia(entidad, cruce)) is not None
    }


def es_alcaldia(nombre: str) -> bool:
    nombre = clave(nombre)
    return bool(ES_ALCALDIA.search(nombre)) and not NO_ES_ALCALDIA.search(nombre)


def valor_imposible(valor: float, modalidad: str | None, gasto: float | None) -> bool:
    """¿El valor es un error de digitación? Ver la regla en la descripción del módulo."""
    if "MINIMA CUANTIA" in clave(modalidad or "") and valor > TOPE_MINIMA_CUANTIA:
        return True
    return gasto is not None and valor > VALOR_GRANDE and valor > gasto


def normalizar(
    filas: list[dict[str, Any]],
    codigo_de: Callable[[dict[str, Any]], str | None],
    hoy: date,
    *,
    grandes: list[dict[str, Any]] = (),
    gastos: dict[tuple[str, int], float] | None = None,
    prefijo: str = "",
    fuente: str = FUENTE,
) -> Resultado:
    """Totales por alcaldía y año; el año en curso va como acumulado parcial hasta `hoy`.

    `codigo_de` da el DIVIPOLA de una fila, o None si no es de una alcaldía.
    """
    valores: dict[tuple[str, str, str], float] = defaultdict(float)

    def periodo(anio: int) -> str:
        return periodos.en_curso(anio, hoy.month) if anio == hoy.year else periodos.anual(anio)

    for fila in filas:
        codigo = codigo_de(fila)
        if codigo is None:
            continue  # otra entidad territorial (gobernación, hospital, instituto…)
        per = periodo(int(fila["anio"]))
        numero, valor = float(fila["contratos"]), float(fila.get("valor") or 0)
        valores[(codigo, "contratos_numero", per)] += numero
        valores[(codigo, "contratos_valor", per)] += valor
        if fila.get("modalidad") in MODALIDADES_DIRECTAS:
            valores[(codigo, "contratos_directa_numero", per)] += numero
            valores[(codigo, "contratos_directa_valor", per)] += valor

    for fila in grandes:
        codigo = codigo_de(fila)
        if codigo is None:
            continue
        anio, valor = int(fila["anio"]), float(fila.get("valor") or 0)
        # Sin cuentas de ese año todavía, se compara con las del anterior.
        gasto = (gastos or {}).get((codigo, anio)) or (gastos or {}).get((codigo, anio - 1))
        if not valor_imposible(valor, fila.get("modalidad"), gasto):
            continue
        per = periodo(anio)
        valores[(codigo, "contratos_valor", per)] -= valor
        valores[(codigo, "contratos_descartados", per)] += 1
        if fila.get("modalidad") in MODALIDADES_DIRECTAS:
            valores[(codigo, "contratos_directa_valor", per)] -= valor

    observaciones = [
        Observacion(codigo, prefijo + indicador, round(valor), per, fuente)
        for (codigo, indicador, per), valor in sorted(valores.items())
    ]
    return Resultado(observaciones, notas={"alcaldias": len({c for c, _, _ in valores})})


def gastos_anuales(ruta: Path) -> dict[tuple[str, int], float]:
    """(municipio, año) → gasto comprometido, de la fuente `finanzas` ya descargada."""
    if not ruta.exists():
        log.warning("Sin %s no se revisan los contratos de valor imposible", ruta.name)
        return {}
    return {
        (o["divipola"], int(o["periodo"])): float(o["valor"])
        for o in leer_json(ruta)["observaciones"]
        if o["indicador"] == "gasto_compromisos" and str(o["periodo"]).isdigit()
    }


def ejecutar(contexto: Contexto) -> Resultado:
    hoy = date.today()
    por_nombre = alcaldias_por_nombre(descargar_entidades(contexto, hoy), contexto.cruce)
    # Lo que identifica SECOP manda: el ITA a veces trae NIT mal digitados.
    nits = {**ita.mapa_nits(contexto), **por_nombre}
    gastos = gastos_anuales(DIR_INTERMEDIOS / "finanzas.json")
    dos = normalizar(
        descargar(contexto, hoy),
        lambda fila: nits.get(ita.nit(fila["nit_entidad"])),
        hoy,
        grandes=descargar_grandes(contexto, hoy),
        gastos=gastos,
    )
    filas_1 = descargar_1(contexto, hoy)
    uno = normalizar(
        filas_1,
        lambda fila: alcaldia(fila, contexto.cruce),
        hoy,
        grandes=filas_1,
        gastos=gastos,
        prefijo=PREFIJO_1,
        fuente=FUENTE_1,
    )
    observaciones = dos.observaciones + uno.observaciones
    return Resultado(
        observaciones,
        notas={
            "alcaldias_secop2": dos.notas["alcaldias"],
            "alcaldias_secop1": uno.notas["alcaldias"],
            "alcaldias_total": len({o.divipola for o in observaciones}),
            "valores_descartados": sum(
                o.valor for o in observaciones if o.indicador.endswith("contratos_descartados")
            ),
            "nits_por_secop": len(por_nombre),
            "nits_total": len(nits),
        },
    )
