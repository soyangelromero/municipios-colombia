# Licencia de los datos

## Datos propios: CC BY-SA 4.0

Los datos producidos por este proyecto se publican bajo la licencia [Creative Commons Atribución-CompartirIgual 4.0 Internacional (CC BY-SA 4.0)](https://creativecommons.org/licenses/by-sa/4.0/deed.es). Incluyen:
- los relevamientos de transparencia,
- los indicadores calculados,
- el índice municipal,
- los archivos curados a mano en `datos/manual/`.

Puedes copiarlos, adaptarlos y usarlos con cualquier fin, también comercial, siempre que cites la fuente, indiques si hiciste cambios y publiques lo que adaptes con la misma licencia o una compatible:

> Municipios Colombia (año). *Nombre del conjunto de datos*. https://github.com/soyangelromero/municipios-colombia

Se usa esta licencia porque los conjuntos de datos.gov.co con los que se calcula el índice también son CC BY-SA 4.0. Hasta el 22 de diciembre de 2026 los datos propios se publicaron bajo CC BY 4.0; quien los obtuvo entonces conserva ese permiso.

## Datos de terceros

Los datos que vienen de organismos públicos (DANE, DNP, Contraloría, Procuraduría, Ministerio de Defensa, Colombia Compra Eficiente y otros) **conservan la licencia y las condiciones de uso de su fuente**. Cada valor publicado indica:
- el organismo,
- el conjunto de datos,
- la URL,
- la fecha de consulta.

El registro completo está en [`pipeline/config/fuentes.toml`](pipeline/config/fuentes.toml) y en [docs/fuentes.md](docs/fuentes.md).

Antes de incorporar una fuente nueva, revisa sus términos de uso y anótalos en el registro, en el campo `licencia`.

## Imágenes

Solo se usan imágenes con licencia libre (por ejemplo, de Wikimedia Commons), y siempre con su crédito y licencia visibles junto a la imagen.
