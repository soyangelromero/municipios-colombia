"""Tipos de datos del pipeline. Ver docs/modelo-de-datos.md."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Fuente:
    clave: str
    organismo: str
    titulo: str
    url: str
    conjunto: str | None
    licencia: str
    oficial: bool


@dataclass(frozen=True, slots=True)
class Indicador:
    clave: str
    etiqueta: str
    unidad: str
    sentido: str  # mayor_mejor | menor_mejor | contexto
    fuente: str
    descripcion: str = ""


@dataclass(frozen=True, slots=True)
class Municipio:
    divipola: str
    nombre: str
    nombre_oficial: str
    departamento_codigo: str
    departamento: str
    departamento_slug: str
    tipo: str
    slug: str
    lat: float | None
    lon: float | None

    @property
    def tiene_alcaldia(self) -> bool:
        """Falso en las áreas no municipalizadas y en San Andrés (lo administra el departamento)."""
        return self.tipo == "municipio"


@dataclass(frozen=True, slots=True)
class Observacion:
    divipola: str
    indicador: str
    valor: float | int | str
    periodo: str
    fuente: str
