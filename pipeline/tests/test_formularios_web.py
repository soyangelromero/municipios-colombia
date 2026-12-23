from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def test_el_correo_de_quien_reporta_no_llega_a_github():
    """Los reportes de GitHub son públicos: el correo no puede viajar en el enlace."""
    js = (RAIZ / "web/assets/js/formularios.js").read_text(encoding="utf-8")
    alterno = js[js.index("function alterno") : js.index("mailto:")]
    assert "contacto" not in alterno
    assert "detalle: datos.mensaje" in alterno  # el campo existe en error-en-dato.yml
