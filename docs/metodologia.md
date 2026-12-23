# Metodología del índice municipal (v0.1)

La configuración exacta (pesos, componentes y reglas) está en [`pipeline/config/indice.toml`](../pipeline/config/indice.toml). La página de metodología del sitio se genera desde ese mismo archivo, así que nunca se contradicen. El código está en [`pipeline/municipios/indice/`](../pipeline/municipios/indice/).

## Qué mide

Un número de 0 a 100 que resume cuatro preguntas sobre cada municipio:

| Pilar | Peso | Pregunta | Cómo se puntúa |
|---|---|---|---|
| **Transparencia** | 40 % | ¿La alcaldía muestra sus cuentas y cumple sus obligaciones de información? | Escala absoluta: la obligación es la misma para todos |
| **Servicios y seguridad** | 30 % | ¿Qué recibe su población? | Entre pares (grupo DNP) |
| **Gestión fiscal y contratación** | 15 % | ¿Cómo ejecuta su presupuesto y cómo contrata? | Entre pares |
| **Control e institucionalidad** | 15 % | ¿Qué capacidad institucional y control interno tiene? | Escala absoluta (FURAG) |

## Con quién se compara cada municipio

Con su **grupo de capacidades iniciales** del DNP (Medición de Desempeño Municipal): Ciudades, G1 (alto) a G5 (bajo). Es la agrupación oficial para comparar municipios con condiciones de partida parecidas. Un municipio pequeño del grupo G5 no se mide contra Medellín.

En los componentes «entre pares», el puntaje es el **percentil dentro del grupo**: 0 es el peor del grupo y 100 el mejor; los empates comparten percentil.

## Reglas

1. **Obligaciones no reportadas cuentan como 0.** Si una alcaldía no diligencia el ITA o el FURAG, ese componente vale 0 y su peso no se reparte entre los demás.
2. **Datos que no dependen del municipio sí se reparten.** La auditoría del ITA depende del muestreo de la Procuraduría: si no hay auditoría, su peso se reparte dentro del pilar.
3. **Un pilar vale** si tiene datos para al menos el 60 % de su peso.
4. **El índice exige** el pilar de transparencia y al menos 3 de los 4 pilares.
5. **Tope sin cuentas:** si la alcaldía no reportó su ejecución presupuestal (CUIPO) del último año completo, su índice no pasa de 39,9 (rojo).
6. **Antigüedad:** no entran datos de más de 3 años atrás.
7. **Un mismo año para todos:** cada indicador anual se compara en su año de referencia (el último año completo con datos de al menos la mitad de los municipios).
8. **Tasas de delitos suavizadas:** promedio de 3 años y suavizado hacia la tasa del grupo, para que en un municipio de 2.000 habitantes un hecho aislado no lo convierta en el peor del país:

   tasa suavizada = (hechos + tasa del grupo × P0 × 3 / 100.000) / ((población de los 3 años + P0 × 3) / 100.000)

   con P0 = 20.000. La ficha muestra la tasa sin suavizar.

## Niveles

- **Bajo:** menos de 40.
- **Medio:** de 40 a 69,9.
- **Alto:** 70 o más.

En los datos (`semaforo`) las claves siguen siendo `rojo`, `amarillo` y `verde`.

## Qué tan estable es el puesto

Se recalcula el índice moviendo ±10 puntos el peso de cada pilar (y re-escalando los demás). Cada ficha muestra el **rango de puestos** resultante. Un rango amplio significa que el puesto depende mucho de cómo se ponderen los pilares.

## Qué no puntúa

Se muestran como contexto, pero no definen el índice:
- población, superficie y densidad;
- gasto e ingresos tributarios por habitante;
- dependencia de transferencias;
- número y valor de contratos;
- el puntaje MDM del DNP.

## Limitaciones conocidas (v0.1)

- **ITA:** el autodiagnóstico lo reporta la propia alcaldía y la mayoría declara 99-100. Por eso pesa poco (0,5) frente a la auditoría de la Procuraduría (2).
- **Servicios faltantes:** todavía no hay datos de acueducto, alcantarillado ni calidad del agua (CNPV 2018, SUI, IRCA).
- **SECOP:** suma SECOP I y SECOP II. El valor de un contrato no se suma si supera todo el gasto del municipio en ese año o si es de mínima cuantía y pasa de $1.000 millones (el máximo legal ronda los 100 salarios mínimos). El contrato sí se cuenta y la ficha lo avisa. Los errores de digitación más pequeños no se detectan.
- **Publicar en SECOP distingue poco:** casi todas las alcaldías publican algo. El dato no dice si publican todos sus contratos ni si lo hacen a tiempo.
- **Relevamiento propio:** un robot revisa la sección de transparencia de cada alcaldía (los 1.104 municipios) y busca 10 criterios de la Ley 1712 y la Resolución MinTIC 1519 por el texto y la dirección de cada enlace. Primero lee el menú de transparencia; si faltan criterios, abre hasta dos niveles de las secciones que podrían tenerlos (información de la entidad, planeación, presupuesto, contratación, control, participación, datos abiertos), sin salir del sitio, con un tope de 6 páginas por municipio. Respeta `robots.txt` (incluido su `Crawl-delay`), espera al menos 2 s entre páginas del mismo sitio y 3 s entre sitios, y se identifica con un agente propio. No usa buscadores (Google, Bing…). Dice si hay un enlace con ese nombre, no revisa el contenido de los documentos.
  - **Cruce con fuentes oficiales.** Un criterio que el sitio no muestra pero una fuente nacional sí pasa a `fuente_oficial`, con la URL y un detalle (por ejemplo, «SECOP II: 312 contratos firmados en 2026»), en lugar de quedar «no hallado» sin más. Las fuentes son: SECOP II (contratación, desde `contratacion.json`), SIGEP II de Función Pública (directorio y salarios, cruzado por NIT) y el catálogo de datos.gov.co (conjuntos que la propia alcaldía publica: datos abiertos y los criterios que aparezcan en el título de un conjunto). Que una fuente nacional tenga el dato no prueba que la alcaldía lo publique en su sitio; solo que existe.
  - **Kit de Planeación Territorial (DNP).** No se cruza: no ofrece API ni datos abiertos por municipio que se puedan leer sin raspar su portal, y el conjunto abierto de indicadores de planes de desarrollo (`9nht-tmxs`) trae una sola entidad. El criterio «plan de desarrollo» se apoya en el sitio de la alcaldía y en el catálogo de datos.gov.co.
  - **«No hallado» nunca significa «no publica».** Las fuentes de cruce no cubren a todos los municipios (p. ej., SIGEP no tiene a todas las alcaldías) y el rastreo es limitado: el sitio puede tener el dato en un documento, un iframe o una página que el robot no abrió. Si el menú no se puede leer (se arma con iframes o scripts) el resultado es «menú no legible», nunca «no publica». Cada fila guarda la evidencia, la fecha y un `detalle` (dónde se halló, o cuántas páginas se leyeron sin éxito). Se muestra en la ficha como «Revisión automática del sitio web — sin verificación humana, no puntúa». Solo una revisión humana (`datos/manual/transparencia.csv`) podrá puntuar, y aún no la hay.
- **Alcaldes:** el nombre sale de SIGEP II (personas expuestas políticamente) y solo se muestra si hay una única persona vigente posesionada desde 2024. SIGEP no lo reporta todo (alcaldías que no registran, encargados sin cerrar): cerca del 42 % de los municipios no muestra alcalde, lo que no significa que no lo tengan. No hay partido ni foto.
- **Grupos DNP:** son de la medición 2020, la última en datos abiertos. Dos municipios creados después tienen grupo asignado por el proyecto: Nuevo Belén de Bajirá toma el de Riosucio, del que se segregó, y Barrancominas el G5.
