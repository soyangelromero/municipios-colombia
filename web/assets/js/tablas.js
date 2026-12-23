// Tablas ordenables ([data-ordenable]).
import { normalizar } from './comun.js';

function ordenable(tabla) {
  const cuerpo = tabla.tBodies[0];
  const encabezados = [...tabla.tHead.rows[0].cells];
  encabezados.forEach((th, columna) => {
    th.tabIndex = 0;
    th.setAttribute('role', 'button');
    th.dataset.orden ??= 'texto';
    const ordenar = () => {
      const asc = th.getAttribute('aria-sort') !== 'ascending';
      encabezados.forEach((otro) => otro.removeAttribute('aria-sort'));
      th.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
      const valor = (fila) => {
        const celda = fila.cells[columna];
        if (th.dataset.orden === 'num') {
          const v = parseFloat(celda.dataset.v);
          return Number.isNaN(v) ? -Infinity : v;
        }
        return normalizar(celda.textContent);
      };
      const filas = [...cuerpo.rows].sort((a, b) => {
        const va = valor(a);
        const vb = valor(b);
        const cmp = typeof va === 'number' ? va - vb : va.localeCompare(vb, 'es');
        return asc ? cmp : -cmp;
      });
      cuerpo.append(...filas);
    };
    th.addEventListener('click', ordenar);
    th.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        ordenar();
      }
    });
  });
}

document.querySelectorAll('table[data-ordenable]').forEach(ordenable);
