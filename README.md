# Municipios Colombia

Observatorio cívico, abierto y neutral sobre los **1.104 municipios de Colombia**. Para cada municipio muestra:
- si **publica sus cuentas**;
- **qué servicios y seguridad recibe su población**;
- **cómo gasta y contrata**;
- **qué dicen los órganos de control**.

Cada cifra lleva su fuente oficial.

> Estado: **fase 7, despliegue y revisión final** (fases 0 a 6 terminadas). El pipeline descarga y cruza con DIVIPOLA 12 fuentes oficiales, calcula el índice municipal (ver [docs/metodologia.md](docs/metodologia.md)) y genera el sitio completo, con un rediseño editorial (modo oscuro por defecto, héroe con foto, carrusel y tarjetas para compartir):
> - portada con mapa, carrusel e introducción;
> - una ficha por municipio, con mapa, fotos y modo historia;
> - una página por departamento;
> - ranking con filtros, comparador, metodología y fuentes.

**Sitio (en construcción):** https://soyangelromero.github.io/municipios-colombia/ · Mapas generados: https://soyangelromero.github.io/municipios-colombia/data/mapas/

Los formularios para reportar un error, pedir un dato o escribir al proyecto son **opcionales**: sin servidor caen al issue de GitHub o al correo; en un hosting con PHP envían a la API (ver [docs/despliegue.md](docs/despliegue.md)).

## Capturas

| Portada | Historia del municipio | Ranking |
|---|---|---|
| ![Portada en escritorio](docs/capturas/portada-escritorio.jpg) | ![Historia en escritorio](docs/capturas/historia-portada-escritorio.jpg) | ![Ranking en escritorio](docs/capturas/ranking-escritorio.jpg) |
| ![Portada en móvil](docs/capturas/portada-movil.jpg) | ![Historia en móvil](docs/capturas/historia-transparencia-movil.jpg) | ![Ranking en móvil](docs/capturas/ranking-movil.jpg) |

También hay un [comparador](docs/capturas/comparador-escritorio.jpg) de dos municipios. Las fotos de los municipios vienen de Wikimedia Commons con licencia libre; en el sitio cada una lleva su autor y su licencia.

## Cómo está hecho

```
fuentes oficiales ──► pipeline/ (Python, corre en tu PC o en GitHub Actions)
                          │  descarga, normaliza, calcula el índice y genera las páginas
                          ▼
   web/ (CSS, JS, PHP: escrito a mano) ──► dist/ (sitio completo: HTML + datos JSON)
                                              │  se sube tal cual a cualquier hosting
```

- **El sitio publicado no usa frameworks ni compilación.** Son HTML, CSS y JavaScript nativos. PHP solo hace falta para los formularios (reportar un error, contacto). Sin PHP, el sitio funciona igual, pero sin formularios.
- **Los datos se preparan antes**, con Python y [Scrapling](https://github.com/D4Vinci/Scrapling), y se publican como archivos estáticos.
- **Cada valor es una observación** `[valor, periodo, fuente]`. Ver [docs/modelo-de-datos.md](docs/modelo-de-datos.md).

Más detalle en [docs/arquitectura.md](docs/arquitectura.md) y en las [decisiones de diseño](docs/decisiones/).

## Empezar en 5 minutos

Requisitos: Python 3.12 o superior y git.

```bash
git clone https://github.com/soyangelromero/municipios-colombia.git
cd municipios-colombia
python -m venv .venv
# Windows: .venv\Scripts\activate    ·    macOS/Linux: source .venv/bin/activate
pip install -e "pipeline[dev]"
python -m municipios fuentes          # lista las fuentes registradas
python -m municipios todo             # corre todas las fuentes (la primera vez tarda unos minutos)
pytest pipeline                       # corre las pruebas
```

También se puede correr cada paso por separado (`python -m municipios --help` los lista): `divipola`, `poblacion`, `seguridad`, `transparencia`, `gobierno_digital`, `desempeno_institucional`, `finanzas`, `contratacion`, `educacion`, `salud`, `grupos`, `indice`, `mapas` (no está en `todo`), `relevamiento` (necesita `scrapling install`; no está en `todo`) y `sitio`.

- Los resultados quedan en `datos/intermedios/` y el sitio armado en `dist/`. Ninguna de las dos carpetas se versiona.
- Las descargas se guardan en caché en `datos/crudos/`; para forzar una descarga nueva, usa `--refrescar`.
- Los mapas vienen listos en `datos/mapas/`. Solo `python -m municipios mapas` descarga el MGN del DANE (unos 240 MB).

Para ver el sitio, sirve la carpeta `dist/` y abre http://localhost:8000:

```bash
python -m http.server 8000 --directory dist
```

### Token de datos.gov.co (opcional)

Sin token, la API de datos.gov.co funciona, pero con un límite de peticiones más bajo. Si tienes uno, copia `.env.example` a `.env` y completa `SOCRATA_APP_TOKEN`. **Nunca subas `.env` al repositorio.**

## Estructura

```
├── pipeline/          # Python: descarga, normalización, índice y exportación
│   ├── config/        # fuentes.toml (registro de fuentes)
│   ├── municipios/    # paquete: comun/, fuentes/, cli.py
│   └── tests/
├── datos/
│   ├── manual/        # CSV curados a mano (versionados)
│   ├── crudos/        # caché de descargas (ignorado por git)
│   └── intermedios/   # resultados del pipeline (ignorado por git)
├── web/               # lo que se sube al hosting
└── docs/              # arquitectura, modelo de datos, fuentes y decisiones
```

## Contribuir

¿Encontraste un dato equivocado, una fuente mejor o un error? Lee [CONTRIBUTING.md](CONTRIBUTING.md). Todas las personas que participan se comprometen con el [código de conducta](CODE_OF_CONDUCT.md).

## Contacto

- Errores en datos, propuestas y preguntas: abre un [*issue*](https://github.com/soyangelromero/municipios-colombia/issues).
- Asuntos privados o vulnerabilidades de seguridad: [iangelromero@outlook.com](mailto:iangelromero@outlook.com) (ver [SECURITY.md](SECURITY.md)).

## Licencias

- Código: [MIT](LICENSE).
- Datos propios (relevamientos, cálculos e índice): [CC BY 4.0](LICENSE-DATA.md).
- Los datos de terceros conservan la licencia de su fuente, citada en cada valor.
