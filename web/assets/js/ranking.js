// Ranking completo: orden por indicador, filtros y «Ver más». Los datos ya vienen en el HTML.
import { formatoNumero, normalizar, tramo } from './comun.js';

const lista = document.querySelector('[data-rk]');
const controles = document.querySelector('[data-rk-controles]');
const TANDA = 100;
const CAMPOS = ['indice', 't', 's', 'g', 'c'];

const filas = [...(lista?.children ?? [])].map((li) => ({
  li,
  nombre: normalizar(li.querySelector('b').textContent),
  valores: Object.fromEntries(CAMPOS.map((c) => [c, li.dataset[c] === undefined ? null : Number(li.dataset[c])])),
}));
const estado = { campo: 'indice', texto: '', dep: '', grupo: '', nivel: '', visibles: TANDA };

const pasa = ({ li, nombre }) =>
  (!estado.texto || nombre.includes(estado.texto)) &&
  (!estado.dep || li.dataset.dep === estado.dep) &&
  (!estado.grupo || li.dataset.grupo === estado.grupo) &&
  (!estado.nivel || li.dataset.semaforo === estado.nivel);

function pintar() {
  const { campo } = estado;
  const coinciden = filas.filter(pasa).sort((a, b) => (b.valores[campo] ?? -1) - (a.valores[campo] ?? -1));
  const mostrar = coinciden.slice(0, estado.visibles);
  filas.forEach(({ li }) => (li.hidden = true));
  mostrar.forEach(({ li, valores }, i) => {
    const v = valores[campo];
    li.hidden = false;
    li.querySelector('.rq__n').textContent = formatoNumero(i + 1, 0);
    li.querySelector('strong').textContent = v === null ? '—' : v.toLocaleString('es-CO', { minimumFractionDigits: 1 });
    const barra = li.querySelector('.rq__b');
    barra.style.setProperty('--v', `${v ?? 0}%`);
    barra.style.setProperty('--c', `var(--escala-${tramo(v)})`);
  });
  lista.append(...mostrar.map(({ li }) => li));
  const n = coinciden.length;
  document.querySelector('[data-rk-conteo]').textContent =
    `${formatoNumero(n, 0)} ${n === 1 ? 'municipio' : 'municipios'}` +
    (n > mostrar.length ? `, se muestran ${formatoNumero(mostrar.length, 0)}` : '');
  document.querySelector('[data-rk-vacio]').hidden = n > 0;
  const mas = document.querySelector('[data-rk-mas]');
  mas.hidden = n <= mostrar.length;
  mas.textContent = `Ver ${formatoNumero(Math.min(TANDA, n - mostrar.length), 0)} más`;
}

function cambiar(parcial) {
  Object.assign(estado, parcial, { visibles: TANDA });
  pintar();
}

function iniciar() {
  if (!lista || !controles) return;
  controles.hidden = false;
  const texto = controles.querySelector('[data-rk-texto]');
  const selectores = { dep: '[data-rk-dep]', grupo: '[data-rk-grupo]', nivel: '[data-rk-nivel]' };
  for (const [clave, selector] of Object.entries(selectores)) {
    controles.querySelector(selector).addEventListener('change', (e) => cambiar({ [clave]: e.target.value }));
  }
  texto.addEventListener('input', () => cambiar({ texto: normalizar(texto.value) }));
  controles.querySelectorAll('[data-campo]').forEach((b, _, todos) =>
    b.addEventListener('click', () => {
      todos.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      cambiar({ campo: b.dataset.campo.toLowerCase() });
    }),
  );
  document.querySelector('[data-rk-mas]').addEventListener('click', () => {
    estado.visibles += TANDA;
    pintar();
  });
  document.querySelector('[data-rk-limpiar]').addEventListener('click', () => {
    texto.value = '';
    Object.values(selectores).forEach((s) => (controles.querySelector(s).value = ''));
    cambiar({ texto: '', dep: '', grupo: '', nivel: '' });
    texto.focus();
  });
  texto.value = new URLSearchParams(location.search).get('q') ?? '';
  estado.texto = normalizar(texto.value);
  pintar();
}

iniciar();
