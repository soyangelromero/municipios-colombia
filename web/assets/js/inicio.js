// Portada: mapa de todos los municipios, panel de lectura, capas y acercamiento al departamento.
import { cargarJSON, formatoNumero, municipios, raiz, tramo, version } from './comun.js';

const quieto = matchMedia('(prefers-reduced-motion: reduce)');
const portada = document.querySelector('[data-portada]');

/** Pone los municipios debajo de los departamentos, que quedan transparentes y reciben el cursor. */
async function capaMunicipal(svg) {
  const respuesta = await fetch(`${raiz}data/mapas/colombia-municipios.svg${version}`);
  if (!respuesta.ok) throw new Error('Mapa municipal no disponible');
  const nuevo = new DOMParser().parseFromString(await respuesta.text(), 'image/svg+xml').documentElement;
  const grupo = nuevo.querySelector('g.municipios');
  grupo.setAttribute('aria-hidden', 'true');
  grupo.querySelectorAll('title').forEach((t) => t.remove());
  grupo.querySelectorAll('[id]').forEach((p) => p.removeAttribute('id'));
  const base = svg.querySelector('g');
  base.before(nuevo.querySelector('g.reticula'), grupo);
  return grupo;
}

function animarEncuadre(svg, destino, ms) {
  const desde = svg.getAttribute('viewBox').split(' ').map(Number);
  return new Promise((listo) => {
    const inicio = performance.now();
    const paso = (ahora) => {
      const t = Math.min(1, (ahora - inicio) / ms);
      const e = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
      svg.setAttribute('viewBox', desde.map((v, i) => v + (destino[i] - v) * e).join(' '));
      if (t < 1) requestAnimationFrame(paso);
      else listo();
    };
    requestAnimationFrame(paso);
  });
}

async function mapa() {
  const svg = portada?.querySelector('.mapa__svg');
  if (!svg) return;
  const completo = svg.getAttribute('viewBox');
  const departamentos = [...svg.querySelectorAll('path[data-codigo]')];
  const { departamentos: deps } = await cargarJSON('data/departamentos.json');

  const lectura = portada.querySelector('[data-lectura]');
  const pieza = (s) => lectura.querySelector(s);
  const pais = { nombre: 'Colombia' };
  for (const campo of ['indice', 'T', 'S', 'G', 'C']) {
    pais[campo] = null;
    pais.tramos ??= {};
    pais.tramos[campo] = Object.values(deps).reduce((a, d) => a.map((n, i) => n + d.tramos[campo][i]), [0, 0, 0, 0, 0]);
  }
  pais.indice = Number(pieza('[data-valor]').textContent.replace(',', '.'));
  let capa = 'indice';
  let fijo = null; // departamento elegido con el dedo

  const leer = (cod) => {
    const d = deps[cod] ?? pais;
    pieza('[data-lugar]').textContent = d.nombre;
    pieza('[data-valor]').textContent = d[capa] === null ? '—' : formatoNumero(d[capa], 1);
    const ver = pieza('[data-ver]');
    ver.hidden = !deps[cod];
    if (deps[cod]) ver.href = `${raiz}d/${d.slug}/`;
    const mayor = Math.max(1, ...d.tramos[capa]);
    lectura.querySelectorAll('.lec__hist li').forEach((li, i) => {
      li.querySelector('b').textContent = formatoNumero(d.tramos[capa][i], 0);
      li.querySelector('i').style.setProperty('--n', d.tramos[capa][i] / mayor);
    });
    departamentos.forEach((p) => p.classList.toggle('activo', p.dataset.codigo === cod));
  };

  const ir = async (cod, camino) => {
    if (!quieto.matches) {
      const c = camino.getBBox();
      const lado = Math.max(c.width, c.height * 0.73) * 1.15;
      portada.classList.add('acercando');
      await animarEncuadre(svg, [c.x + c.width / 2 - lado / 2, c.y + c.height / 2 - (lado * 1.373) / 2, lado, lado * 1.373], 620);
    }
    location.href = `${raiz}d/${deps[cod].slug}/`;
  };
  // Al volver con «Atrás», el navegador puede mostrar la página como quedó: acercada.
  addEventListener('pageshow', (e) => {
    if (!e.persisted) return;
    svg.setAttribute('viewBox', completo);
    portada.classList.remove('acercando');
  });

  for (const p of departamentos) {
    const cod = p.dataset.codigo;
    if (!deps[cod]) continue;
    p.setAttribute('tabindex', '0');
    p.setAttribute('role', 'link');
    p.setAttribute('aria-label', `${deps[cod].nombre}: índice promedio ${formatoNumero(deps[cod].indice, 1)}`);
    p.querySelector('title')?.remove();
    p.addEventListener('pointerenter', (e) => e.pointerType === 'mouse' && leer(cod));
    p.addEventListener('pointerleave', (e) => e.pointerType === 'mouse' && leer(fijo));
    p.addEventListener('focus', () => leer(cod));
    p.addEventListener('blur', () => leer(fijo));
    p.addEventListener('keydown', (e) => e.key === 'Enter' && ir(cod, p));
    // Con el dedo, el primer toque muestra el dato y el segundo entra.
    p.addEventListener('click', (e) => {
      if (e.pointerType === 'mouse' || fijo === cod) return void ir(cod, p);
      fijo = cod;
      leer(cod);
    });
  }

  const [grupo, lista] = await Promise.all([capaMunicipal(svg), municipios()]);
  const caminos = [...grupo.querySelectorAll('path[data-codigo]')];
  const porCodigo = new Map(lista.map((m) => [m.codigo, m]));
  const pintar = () => {
    for (const p of caminos) p.style.fill = `var(--escala-${tramo(porCodigo.get(p.dataset.codigo)?.[capa] ?? null)})`;
  };
  const promediar = (campo) => {
    const valores = lista.map((m) => m[campo]).filter((v) => v !== null && v !== undefined);
    return valores.reduce((a, b) => a + b, 0) / valores.length;
  };
  for (const campo of ['T', 'S', 'G', 'C']) pais[campo] = promediar(campo);
  pintar();
  portada.classList.add('con-municipios');

  portada.querySelectorAll('[data-capa]').forEach((boton, _, todos) =>
    boton.addEventListener('click', () => {
      capa = boton.dataset.capa;
      todos.forEach((b) => b.setAttribute('aria-pressed', String(b === boton)));
      pintar();
      leer(fijo);
    }),
  );
}

/** «Lo que más piden los vecinos» se descarga (JS, CSS y datos) solo al acercarse a esa sección. */
function vecinos() {
  const seccion = document.querySelector('[data-vecinos]');
  if (!seccion) return;
  const observador = new IntersectionObserver(
    (entradas) => {
      if (!entradas.some((e) => e.isIntersecting)) return;
      observador.disconnect();
      import('./vecinos.js').then((m) => m.iniciar(seccion));
    },
    { rootMargin: '600px 0px' },
  );
  observador.observe(seccion);
}

vecinos();
mapa().catch(() => {}); // sin datos queda el mapa por departamentos, que ya viene en el HTML
if (location.hash.length > 1) import('./historia.js').then((m) => m.abrirDesdeHash());
