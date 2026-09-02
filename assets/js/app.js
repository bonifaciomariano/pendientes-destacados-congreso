(function () {
  const expedientes = window.EXPEDIENTES || [];

  const grilla = document.getElementById('grilla');
  const contador = document.getElementById('contador');
  const buscador = document.getElementById('buscador');
  const tabs = document.querySelectorAll('.tabs button');
  const overlay = document.getElementById('overlay');
  const modal = document.getElementById('modal');

  let camaraActiva = 'todos';
  let query = '';

  function normalizar(str) {
    return (str || '')
      .toString()
      .normalize('NFD')
      .replace(/[̀-ͯ]/g, '')
      .toLowerCase();
  }

  function coincideBusqueda(exp, q) {
    if (!q) return true;
    const campos = [exp.nombre, exp.autor, ...(exp.giros || [])];
    const haystack = normalizar(campos.join(' '));
    return haystack.includes(normalizar(q));
  }

  function coincideCamara(exp, camara) {
    if (camara === 'todos') return true;
    if (camara === 'senado') return exp.camara_actual === 'Senado';
    if (camara === 'diputados') return exp.camara_actual === 'Diputados';
    return true;
  }

  function flujoCamaraTexto(exp) {
    if (exp.camara_origen && exp.camara_actual && exp.camara_origen !== exp.camara_actual) {
      return `${exp.camara_origen} → ${exp.camara_actual}`;
    }
    return exp.camara_actual || exp.camara_origen || '';
  }

  function crearTarjeta(exp) {
    const tarjeta = document.createElement('article');
    tarjeta.className = 'tarjeta';
    tarjeta.tabIndex = 0;
    tarjeta.setAttribute('role', 'button');
    tarjeta.setAttribute('aria-label', `Ver detalle de ${exp.nombre}`);

    const tieneDictamen = !!exp.dictamen;
    const tieneSancion = !!exp.resultado;

    tarjeta.innerHTML = `
      <div class="tarjeta-header">
        <div class="tarjeta-nombre">${escapeHtml(exp.nombre)}</div>
        ${exp.codigo_link
          ? `<a class="tarjeta-codigo" href="${exp.codigo_link}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${escapeHtml(exp.codigo)}</a>`
          : `<span class="tarjeta-codigo">${escapeHtml(exp.codigo)}</span>`
        }
      </div>
      <span class="flujo-camara">${escapeHtml(flujoCamaraTexto(exp))}</span>
      <div class="tarjeta-footer">
        <span class="tarjeta-autor">${escapeHtml(exp.autor || '')}</span>
        <div class="indicadores">
          <span class="pill ${tieneDictamen ? 'on' : 'off'}" title="Dictamen">Dictamen</span>
          <span class="pill ${tieneSancion ? 'on' : 'off'}" title="Media sanción">Sanción</span>
        </div>
      </div>
    `;

    tarjeta.addEventListener('click', () => abrirModal(exp));
    tarjeta.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        abrirModal(exp);
      }
    });

    return tarjeta;
  }

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str == null ? '' : str;
    return div.innerHTML;
  }

  function render() {
    const filtrados = expedientes.filter(
      (exp) => coincideCamara(exp, camaraActiva) && coincideBusqueda(exp, query)
    );

    grilla.innerHTML = '';
    if (filtrados.length === 0) {
      const vacio = document.createElement('div');
      vacio.className = 'vacio';
      vacio.textContent = 'No se encontraron expedientes con esos filtros.';
      grilla.appendChild(vacio);
    } else {
      filtrados.forEach((exp) => grilla.appendChild(crearTarjeta(exp)));
    }

    contador.textContent = `${filtrados.length} expediente${filtrados.length === 1 ? '' : 's'}`;
  }

  function seccionLista(titulo, items) {
    if (!items || items.length === 0) return '';
    return `
      <div class="modal-seccion">
        <h3>${escapeHtml(titulo)}</h3>
        <ul class="lista-simple">
          ${items.map((it) => `<li>${it}</li>`).join('')}
        </ul>
      </div>
    `;
  }

  function abrirModal(exp) {
    const giros = (exp.giros || [])
      .map((g) => `<span class="chip-giro">${escapeHtml(g)}</span>`)
      .join('');

    const reunionesItems = exp.reuniones
      ? exp.reuniones.map((r) => {
          const fecha = `<span>${escapeHtml(r.fecha)}</span>`;
          const link = r.link
            ? `<a href="${r.link}" target="_blank" rel="noopener">Ver →</a>`
            : '';
          return `${fecha}${link}`;
        })
      : [];

    const dictamenItems = exp.dictamen
      ? [
          `<span>${escapeHtml(exp.dictamen.texto)}</span>${
            exp.dictamen.link
              ? `<a href="${exp.dictamen.link}" target="_blank" rel="noopener">Ver →</a>`
              : ''
          }`,
        ]
      : [];

    const resultadoItems = exp.resultado
      ? [
          `<span>${escapeHtml(exp.resultado.texto)}</span>${
            exp.resultado.link
              ? `<a href="${exp.resultado.link}" target="_blank" rel="noopener">Ver acta →</a>`
              : ''
          }`,
        ]
      : [];

    modal.innerHTML = `
      <div class="modal-header">
        <button class="cerrar" aria-label="Cerrar">✕</button>
        <h2>${escapeHtml(exp.nombre)}</h2>
        <p class="modal-codigo">
          ${exp.codigo_link ? `<a href="${exp.codigo_link}" target="_blank" rel="noopener">${escapeHtml(exp.codigo)}</a>` : escapeHtml(exp.codigo)}
          &nbsp;·&nbsp; ${escapeHtml(flujoCamaraTexto(exp))}
        </p>
      </div>
      <div class="modal-body">
        ${exp.autor ? `<div class="modal-seccion"><h3>Autor</h3><p>${escapeHtml(exp.autor)}</p></div>` : ''}
        ${
          exp.otros_numeros && exp.otros_numeros.length
            ? `<div class="modal-seccion"><h3>Otros expedientes acumulados</h3><p>${exp.otros_numeros.map(escapeHtml).join(', ')}</p></div>`
            : ''
        }
        ${giros ? `<div class="modal-seccion"><h3>Comisiones del giro actual</h3>${giros}</div>` : ''}
        ${seccionLista('Reuniones de comisión', reunionesItems)}
        ${seccionLista('Dictamen', dictamenItems)}
        ${seccionLista('Resultado de la media sanción', resultadoItems)}
        ${exp.observaciones ? `<div class="modal-seccion"><h3>Observaciones</h3><p>${escapeHtml(exp.observaciones)}</p></div>` : ''}
      </div>
      <div class="modal-footer">
        ${
          exp.tiene_informe
            ? `<a class="btn-informe" href="informes/${exp.slug}.html">Ver informe completo →</a>`
            : `<span class="btn-informe disabled">Informe aún no cargado</span>`
        }
      </div>
    `;

    modal.querySelector('.cerrar').addEventListener('click', cerrarModal);
    overlay.classList.remove('oculto');
    document.body.style.overflow = 'hidden';
  }

  function cerrarModal() {
    overlay.classList.add('oculto');
    document.body.style.overflow = '';
  }

  overlay.addEventListener('click', (e) => {
    if (e.target === overlay) cerrarModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') cerrarModal();
  });

  tabs.forEach((btn) => {
    btn.addEventListener('click', () => {
      tabs.forEach((b) => b.classList.remove('activo'));
      btn.classList.add('activo');
      camaraActiva = btn.dataset.camara;
      render();
    });
  });

  buscador.addEventListener('input', (e) => {
    query = e.target.value;
    render();
  });

  render();
})();
