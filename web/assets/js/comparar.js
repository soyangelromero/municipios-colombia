// Comparador: dos municipios sobre la misma regla de 0 a 100, pilar por pilar.
// Los códigos viajan en la URL (?a=05001&b=11001) para que la comparación se comparta.
import { cargarJSON, dibujarSilueta, escapar as esc, formatoNumero, formatoSegunUnidad, municipios, raiz } from './comun.js';

const seccion = document.querySelector('[data-comparador]');
const resultado = document.querySelector('[data-cmp-resultado]');
const elegidos = { a: null, b: null };
const vacio = resultado?.innerHTML;
let pais;
let porCodigo;
let turno = 0;

const valor = (v) => (v === null || v === undefined ? '—' : v.toLocaleString('es-CO', { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
const enlaceFicha = (m) => `<a href="${raiz}m/${m.slug}/">${esc(m.nombre)}</a>`;

function pintarLado(campo) {
  const m = elegidos[campo];
  const quien = seccion.querySelector(`[data-quien="${campo}"]`);
  if (!m) return void (quien.innerHTML = '');
  const dep = pais.departamentos[m.dep];
  quien.innerHTML = `<div class="vs__foto"><img src="${raiz}assets/fotos/${m.codigo}-1080.webp" alt=""></div>
    <h2>${enlaceFicha(m)}</h2>
    <p>${esc(dep?.nombre ?? '')} · ${esc(pais.grupos[m.grupo] ?? 'Sin grupo')}</p>`;
  const foto = quien.querySelector('.vs__foto');
  foto.firstChild.addEventListener('error', () => {
    foto.replaceChildren();
    foto.classList.add('vs__foto--silueta');
    if (dep) dibujarSilueta(dep.slug, m.codigo, foto, 'vs__silueta');
  });
}

/** Una fila: los dos municipios como puntos de la misma regla, unidos por su diferencia. */
function fila(nombre, va, vb, { principal = false, comparable = true } = {}) {
  const hay = va !== null && vb !== null;
  const diferencia = hay ? Math.abs(va - vb) : null;
  const punto = (v, campo) => (v === null ? '' : `<i class="vs__marca vs__marca--${campo}" style="left:${v}%"></i>`);
  const texto = !comparable ? 'Cada uno frente a su grupo' : !hay ? 'Falta el dato de uno' : diferencia < 0.05 ? 'Iguales' : `${formatoNumero(diferencia, 1)} de diferencia`;
  return `<li class="vs__fila${principal ? ' vs__fila--principal' : ''}">
    <h3>${esc(nombre)}<small>${texto}</small></h3>
    <b class="${hay && comparable && va > vb ? 'gana' : ''}">${valor(va)}</b>
    <span class="vs__pista" aria-hidden="true">${hay && comparable ? `<i class="vs__tramo" style="left:${Math.min(va, vb)}%;width:${diferencia}%"></i>` : ''}${punto(va, 'a')}${punto(vb, 'b')}</span>
    <b class="${hay && comparable && vb > va ? 'gana' : ''}">${valor(vb)}</b></li>`;
}

function contexto(indice, a, b) {
  const celda = (m, id, unidad) => {
    const d = m.datos?.[id];
    return d ? `${esc(formatoSegunUnidad(d.valor, unidad))}<small>${esc(d.periodo ?? '')}</small>` : '—';
  };
  const filas = (indice.contexto ?? [])
    .filter((id) => a.datos?.[id] || b.datos?.[id])
    .map((id) => {
      const { etiqueta = id, unidad } = indice.indicadores?.[id] ?? {};
      const claves = [...(a.datos?.[id]?.fuentes ?? []), ...(b.datos?.[id]?.fuentes ?? [])];
      const fuentes = [...new Set(claves.map((c) => indice.fuentes?.[c]?.organismo).filter(Boolean))].join(', ');
      return `<tr><th scope="row">${esc(etiqueta)}<small>${esc(fuentes)}</small></th><td>${celda(a, id, unidad)}</td><td>${celda(b, id, unidad)}</td></tr>`;
    });
  return filas.length
    ? `<h2>Datos de contexto</h2><p class="nota">No puntúan: tener más o menos no es bueno ni malo por sí solo.</p>
      <table class="vs__tabla"><thead><tr><th scope="col">Dato</th><th scope="col">${esc(a.nombre)}</th><th scope="col">${esc(b.nombre)}</th></tr></thead><tbody>${filas.join('')}</tbody></table>`
    : '';
}

function frase(a, b, pilares) {
  if (a.indice === null || b.indice === null) {
    const sin = [a, b].filter((m) => m.indice === null).map((m) => esc(m.nombre));
    return `${sin.join(' y ')} no ${sin.length > 1 ? 'tienen' : 'tiene'} índice, así que solo se comparan los datos de contexto.`;
  }
  const [alto, bajo] = a.indice >= b.indice ? [a, b] : [b, a];
  const comparables = pilares.filter((p) => p.comparable && p.a !== null && p.b !== null);
  const campo = alto === a ? ['a', 'b'] : ['b', 'a'];
  const gana = comparables.filter((p) => p[campo[0]] > p[campo[1]]).length;
  const distancia = alto.indice - bajo.indice;
  const inicio =
    distancia < 0.05
      ? 'Los dos tienen el mismo índice.'
      : `${esc(alto.nombre)} tiene ${formatoNumero(distancia, 1)} puntos más que ${esc(bajo.nombre)}.`;
  const sujeto = distancia < 0.05 ? `${esc(alto.nombre)} está` : 'Está';
  return `${inicio} ${sujeto} por encima en ${gana} de ${comparables.length} pilares${comparables.length < pilares.length ? ' comparables' : ''}.`;
}

/** Con un solo municipio elegido, propone otros de su mismo grupo y de población parecida. */
function sugerir(campo) {
  const m = elegidos[campo];
  const otro = campo === 'a' ? 'b' : 'a';
  const cerca = [...porCodigo.values()]
    .filter((x) => x !== m && x.grupo === m.grupo && x.indice !== null && x.poblacion)
    .sort((x, y) => Math.abs(x.poblacion - (m.poblacion ?? 0)) - Math.abs(y.poblacion - (m.poblacion ?? 0)))
    .slice(0, 6);
  const lista = cerca
    .map((x) => `<li><a href="?${campo}=${m.codigo}&${otro}=${x.codigo}">${esc(x.nombre)}</a> <small>${esc(pais.departamentos[x.dep]?.nombre ?? '')}</small></li>`)
    .join('');
  resultado.innerHTML = `<div class="vs__vacio"><h2>Falta elegir con quién</h2><p>Estos son de su mismo grupo y tienen una población parecida:</p><ul>${lista}</ul></div>`;
}

async function pintar() {
  const mio = ++turno;
  const { a, b } = elegidos;
  if (!a || !b) return void (a || b ? sugerir(a ? 'a' : 'b') : (resultado.innerHTML = vacio));
  const [fa, fb, indice] = await Promise.all([
    cargarJSON(`data/m/${a.codigo}.json`),
    cargarJSON(`data/m/${b.codigo}.json`),
    cargarJSON('data/indice.json'),
  ]);
  if (mio !== turno) return;
  const puntaje = (m, id) => (m.pilares?.[id]?.valido ? m.pilares[id].puntaje : null);
  const pilares = indice.pilares.map((p) => ({
    nombre: p.nombre,
    a: puntaje(fa, p.id),
    b: puntaje(fb, p.id),
    // Un pilar con componentes «entre pares» solo se compara dentro del mismo grupo.
    comparable: a.grupo === b.grupo || !p.componentes.some((c) => c.puntaje === 'pares'),
  }));
  const hayDos = fa.indice !== null && fb.indice !== null;
  const aviso =
    hayDos && a.grupo !== b.grupo
      ? `<p class="vs__aviso"><b>Ojo:</b> son de grupos distintos. Servicios y Gestión se puntúan contra los pares de cada uno, así que esos dos pilares no se pueden comparar directamente. <a href="${raiz}metodologia/#pares">Por qué</a></p>`
      : '';
  resultado.innerHTML = `<p class="vs__frase">${frase(fa, fb, pilares)}</p>${aviso}
    ${hayDos ? `<ul class="vs__filas">${fila('Índice municipal', fa.indice, fb.indice, { principal: true })}${pilares.map((p) => fila(p.nombre, p.a, p.b, p)).join('')}</ul>` : ''}
    ${contexto(indice, fa, fb)}`;
}

async function iniciar() {
  if (!seccion) return;
  const [lista, datos] = await Promise.all([municipios(), cargarJSON('data/pais.json')]);
  pais = datos;
  porCodigo = new Map(lista.map((m) => [m.codigo, m]));
  const elegir = (campo, codigo) => {
    elegidos[campo] = porCodigo.get(codigo) ?? null;
    pintarLado(campo);
  };
  const parametros = new URLSearchParams(location.search);
  for (const campo of ['a', 'b']) {
    elegir(campo, parametros.get(campo));
    if (elegidos[campo]) seccion.querySelector(`#cmp-${campo}`).value = elegidos[campo].nombre;
  }
  seccion.addEventListener('municipio-elegido', (evento) => {
    const campo = evento.target.dataset.busquedaCampo;
    elegir(campo, evento.detail.codigo);
    const url = new URL(location.href);
    url.searchParams.set(campo, evento.detail.codigo);
    history.replaceState(null, '', url);
    pintar().catch(fallo);
  });
  await pintar();
}

function fallo() {
  resultado.innerHTML = '<p class="nota">No se pudieron cargar los datos. Revisa tu conexión y recarga la página.</p>';
}

iniciar().catch(fallo);
