"""`todo` con fuentes de mentira: qué se conserva, qué se publica y cuándo se detiene."""

from types import SimpleNamespace

import pytest

from municipios import cli, control
from municipios.comun.contexto import Contexto, Resultado
from municipios.comun.modelos import Observacion
from municipios.comun.salida import escribir_json, leer_json


def _obs(indicador: str, cuantos: int) -> list[Observacion]:
    return [Observacion(f"{i:05d}", indicador, 1, "2025", "prueba") for i in range(cuantos)]


def _indice(valor: float, semaforo: str = "amarillo", n: int = 100, version: str = "0.1") -> dict:
    filas = {f"{i:05d}": {"indice": valor, "semaforo": semaforo} for i in range(n)}
    return {"version": version, "municipios": filas}


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    """Una sola fuente («salud») cuyo resultado decide cada prueba."""
    estado = SimpleNamespace(dir=tmp_path, resultado=_obs("cobertura_salud", 100), pasos=[])

    def ejecutar(_):
        if isinstance(estado.resultado, Exception):
            raise estado.resultado
        return Resultado(estado.resultado)

    monkeypatch.setattr(cli, "DIR_INTERMEDIOS", tmp_path)
    monkeypatch.setattr(cli, "RUTA_MUNICIPIOS", tmp_path / "municipios.json")
    monkeypatch.setattr(cli, "RUTA_ALCALDES", tmp_path / "alcaldes.json")
    monkeypatch.setattr(cli, "FUENTES", {"salud": (SimpleNamespace(ejecutar=ejecutar), "")})
    for nombre in ("divipola", "alcaldes", "mapas", "indice", "sitio"):
        monkeypatch.setattr(
            cli, f"comando_{nombre}", lambda _, n=nombre, **k: estado.pasos.append(n)
        )
    estado.contexto = Contexto(None, {}, tmp_path, tolerante=True)
    return estado


def test_todo_no_descarga_los_mapas(entorno):
    cli.comando_todo(entorno.contexto)
    assert entorno.pasos == ["divipola", "alcaldes", "indice", "sitio"]
    assert leer_json(entorno.dir / "estado.json")["fallidas"] == {}


@pytest.mark.parametrize(
    "resultado",
    [RuntimeError("caída"), [], _obs("cobertura_salud", 50)],
    ids=["error", "vacía", "a medias"],
)
def test_fuente_mala_conserva_la_ultima_descarga_buena(entorno, resultado):
    cli.comando_todo(entorno.contexto)
    buena = (entorno.dir / "salud.json").read_bytes()
    entorno.resultado = resultado
    cli.comando_todo(entorno.contexto)
    assert (entorno.dir / "salud.json").read_bytes() == buena
    estado = leer_json(entorno.dir / "estado.json")
    assert set(estado["fallidas"]) == set(estado["conservadas"]) == {"salud"}
    assert entorno.pasos.count("sitio") == 2


def test_sin_datos_anteriores_no_arma_el_sitio(entorno):
    entorno.resultado = RuntimeError("caída")
    with pytest.raises(SystemExit, match="sin datos de salud"):
        cli.comando_todo(entorno.contexto)
    assert "sitio" not in entorno.pasos
    entorno.contexto.aceptar_cambios = True
    cli.comando_todo(entorno.contexto)
    assert "sitio" in entorno.pasos


def test_indice_que_salta_no_arma_el_sitio(entorno, monkeypatch):
    def falla(_, controlar):
        assert controlar
        raise control.ControlFallido("salto")

    monkeypatch.setattr(cli, "comando_indice", falla)
    with pytest.raises(SystemExit, match="aceptar-cambios"):
        cli.comando_todo(entorno.contexto)
    assert "sitio" not in entorno.pasos


def test_fecha_de_los_datos_es_la_de_la_fuente_mas_vieja(entorno, monkeypatch):
    monkeypatch.setattr(cli, "FUENTES", {"salud": None, "ita": None, "sin_archivo": None})
    escribir_json(entorno.dir / "salud.json", {"generado": "2026-12-01T00:00:00+00:00"})
    escribir_json(entorno.dir / "ita.json", {"generado": "2026-10-15T00:00:00+00:00"})
    assert cli._fecha_datos() == "2026-10-15"


@pytest.mark.parametrize(
    "nuevo",
    [_indice(56), _indice(60, "rojo"), _indice(60, n=90)],
    ids=["media", "color", "municipios"],
)
def test_control_del_indice_detecta_saltos(nuevo):
    with pytest.raises(control.ControlFallido):
        control.revisar_indice(_indice(60), nuevo)


def test_control_del_indice_deja_pasar_lo_normal():
    control.revisar_indice(_indice(60), _indice(61, n=98))
    control.revisar_indice(_indice(60), _indice(30, "rojo", version="0.2"))
