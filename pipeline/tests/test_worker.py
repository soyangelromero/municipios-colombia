"""Pruebas del Worker de Cloudflare (node:test con SQLite en memoria); se omiten sin Node 22.13+."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from municipios.comun.salida import leer_json

RAIZ = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")


def _node_con_sqlite() -> bool:
    if NODE is None:
        return False
    sonda = subprocess.run(
        [NODE, "--no-warnings", "-e", "require('node:sqlite')"], capture_output=True, check=False
    )
    return sonda.returncode == 0


@pytest.mark.skipif(not _node_con_sqlite(), reason="hace falta Node con node:sqlite (22.13+)")
def test_worker_de_pedidos():
    resultado = subprocess.run(
        [NODE, "--no-warnings", "--test"],
        cwd=RAIZ / "worker",
        capture_output=True,
        text=True,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr


def test_worker_acepta_justo_los_municipios_y_datos_del_sitio():
    validos = (RAIZ / "worker/src/validos.js").read_text("utf-8")
    pedidos = (RAIZ / "web/assets/js/pedidos.js").read_text("utf-8")
    territorio = leer_json(RAIZ / "datos/mapas/territorio.json")["observaciones"]
    assert set(re.findall(r"\b\d{5}\b", validos)) == {o["divipola"] for o in territorio}
    criterios = re.search(r"CRITERIOS = \{(.*?)\};", pedidos, re.S).group(1)
    datos = re.search(r"DATOS = new Set\(\[(.*?)\]", validos, re.S).group(1)
    assert re.findall(r"'(\w+)'", datos) == re.findall(r"^\s*(\w+):", criterios, re.M)
