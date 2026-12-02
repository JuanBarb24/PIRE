// Utilidades genéricas de formularios, compartidas por Antecedentes, Acude a
// Servicio y cualquier otra pantalla que necesite el mismo patrón de
// "checkbox que revela un bloque" o "grupo de checkboxes mutuamente
// excluyentes". Cargar este archivo ANTES del script específico de cada
// pantalla.

// Cualquier checkbox con clase "toggle-check" y data-target="idDelBloque"
// muestra/oculta ese bloque según su propio estado, de forma independiente.
function inicializarToggles() {
    document.querySelectorAll('.toggle-check').forEach(function (checkbox) {
        const target = document.getElementById(checkbox.dataset.target);
        if (!target) return;

        const actualizar = () => { target.style.display = checkbox.checked ? '' : 'none'; };
        actualizar();
        checkbox.addEventListener('change', actualizar);
    });
}

// Igual idea que inicializarTogglesListaCompleta() de
// antecedentes_paciente.js, pero sin depender de la estructura del
// contenedor (ahí el input se busca como vecino del checkbox dentro de
// un ".mb-2"): aquí el checkbox señala directamente el id del input de
// búsqueda con data-target-input, así que sirve para cualquier buscador
// de códigos con una lista "prioritaria" (ej. psicología en CUPS, o
// salud mental en los catálogos de Impresión Diagnóstica) y una
// "completa" a la que se cambia marcando la casilla "ver todos".
function inicializarTogglesListaCompletaGenerico() {
    document.querySelectorAll('.toggle-lista-completa[data-target-input]').forEach(function (chk) {
        const input = document.getElementById(chk.dataset.targetInput);
        if (!input) return;
        chk.addEventListener('change', function () {
            input.value = '';
            input.setAttribute('list', chk.checked ? input.dataset.listaCompleta : input.dataset.listaPriori);
        });
    });
}

// Grupos de checkboxes mutuamente excluyentes (ej. "Con dificultades" / "Sin
// dificultades", "Sí" / "No", "Particular" / "Remisión" / "Convenio" /
// "Otro"): marcar uno desmarca todos los demás del mismo data-grupo. Si
// además algún checkbox del grupo también tiene clase "toggle-check" (para
// revelar su propio bloque individual), se dispara un evento "change" real
// al desmarcarlo por exclusión mutua, para que ese bloque se oculte
// correctamente.
//
// Aparte de eso, si el grupo tiene un contenedor "{grupo}_detalle", se
// muestra en cuanto quede marcado un checkbox con data-revela="true" (p.ej.
// "Con dificultades" o "Sí") — útil cuando todo el grupo comparte un único
// bloque revelado en vez de uno por opción.
function inicializarChecksExclusivos() {
    const grupos = {};
    document.querySelectorAll('.check-exclusivo').forEach(function (chk) {
        const grupo = chk.dataset.grupo;
        if (!grupos[grupo]) grupos[grupo] = [];
        grupos[grupo].push(chk);
    });

    Object.keys(grupos).forEach(function (grupo) {
        const checks = grupos[grupo];
        const detalle = document.getElementById(grupo + '_detalle');

        function actualizar() {
            if (detalle) {
                const revelaMarcado = checks.some((c) => c.checked && c.dataset.revela === 'true');
                detalle.style.display = revelaMarcado ? '' : 'none';
            }
        }

        checks.forEach(function (chk) {
            chk.addEventListener('change', function () {
                if (chk.checked) {
                    checks.forEach(function (otro) {
                        if (otro !== chk && otro.checked) {
                            otro.checked = false;
                            otro.dispatchEvent(new Event('change'));
                        }
                    });
                }
                actualizar();
            });
        });
        actualizar();
    });
}

// Exige que todos los campos de texto libre (textarea o input type=text)
// que coincidan con `selector` dentro del formulario tengan contenido
// antes de enviarlo — usado por las secciones donde CADA campo es
// obligatorio, aunque sea con un solo carácter (Anamnesis, Indicadores
// clínicos, Análisis y observaciones, y algunos campos puntuales de otras
// secciones). Ignora campos ocultos (p. ej. el detalle de una opción de
// checkbox que no está marcada) para no bloquear el envío por un campo
// que ni siquiera se ve en pantalla.
function inicializarValidacionCamposTextoObligatorios(formId, selector) {
    const form = document.getElementById(formId);
    if (!form) return;
    form.addEventListener('submit', function (e) {
        const campos = form.querySelectorAll(selector || 'textarea, input[type="text"]');
        for (const campo of campos) {
            if (campo.offsetParent === null) continue;
            if (!campo.value.trim()) {
                e.preventDefault();
                const label = campo.id ? form.querySelector('label[for="' + campo.id + '"]') : null;
                const etiqueta = label ? label.textContent.trim() : (campo.name || 'un campo');
                alert('Debe diligenciar: "' + etiqueta + '" (puede ser un solo carácter, ej. un punto, si no aplica).');
                campo.scrollIntoView({ behavior: 'smooth', block: 'center' });
                campo.focus();
                return;
            }
        }
    });
}

// Exige que, para cada grupo de checkboxes indicado (identificados por
// data-grupo), haya al menos uno marcado antes de enviar el formulario —
// sirve tanto para grupos mutuamente excluyentes (check-exclusivo, ej.
// las 13 subsecciones del Examen Mental) como para checklists de
// selección múltiple (ej. Tipo de tratamiento en Evaluación y plan): en
// ambos casos "al menos uno marcado" es la misma condición.
function inicializarValidacionGruposObligatorios(formId, grupos) {
    const form = document.getElementById(formId);
    if (!form) return;
    form.addEventListener('submit', function (e) {
        for (const grupo of grupos) {
            const marcado = form.querySelector('[data-grupo="' + grupo.nombre + '"]:checked');
            if (!marcado) {
                e.preventDefault();
                alert('Debe seleccionar una opción en: "' + grupo.etiqueta + '".');
                const primero = form.querySelector('[data-grupo="' + grupo.nombre + '"]');
                if (primero) primero.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }
    });
}

// Exige que cada campo oculto de una lista de chips (CIE-10, CIE-11,
// DSM-5...) tenga al menos un elemento agregado antes de enviar el
// formulario — el campo oculto guarda un array JSON (ver
// inicializarListaChips), así que "vacío" es "[]", "", o JSON inválido.
function inicializarValidacionChipsObligatorios(formId, campos) {
    const form = document.getElementById(formId);
    if (!form) return;
    form.addEventListener('submit', function (e) {
        for (const campo of campos) {
            const hidden = document.getElementById(campo.hiddenFieldId);
            if (!hidden) continue;
            let items = [];
            try {
                items = JSON.parse(hidden.value || '[]');
            } catch (err) {
                items = [];
            }
            if (!Array.isArray(items) || items.length === 0) {
                e.preventDefault();
                alert('Debe seleccionar al menos un código en: "' + campo.etiqueta + '".');
                hidden.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }
    });
}

// Resuelve el valor escrito en un <input list="..."> contra las <option>
// del propio <datalist> del DOM (sin duplicar el catálogo como objeto JS,
// que ya es pesado de por sí como HTML). Devuelve {codigo, display} o null
// si el texto no coincide con ninguna opción real de la lista.
function resolverDesdeDatalist(input) {
    const datalist = input.list;
    if (!datalist) return null;
    const valor = input.value.trim();
    for (const opt of datalist.options) {
        if (opt.value === valor) {
            const idx = valor.indexOf(' - ');
            if (idx === -1) return null;
            return { codigo: valor.slice(0, idx), display: valor.slice(idx + 3) };
        }
    }
    return null;
}

// Lista de códigos agregados a un selector (CIE-10, CIE-11, MipresINN...),
// cada uno opcionalmente con checkboxes de parentesco (solo Antecedentes
// familiares). El estado completo se serializa a JSON en un input oculto,
// que es lo que realmente se envía al backend.
function inicializarListaChips(config) {
    const input = document.getElementById(config.inputId);
    const btn = document.getElementById(config.btnId);
    const chipsContainer = document.getElementById(config.chipsContainerId);
    const hiddenField = document.getElementById(config.hiddenFieldId);
    if (!input || !btn || !chipsContainer || !hiddenField) return;

    let items = [];
    try {
        items = JSON.parse(hiddenField.value || '[]');
    } catch (e) {
        items = [];
    }

    function serializar() {
        hiddenField.value = JSON.stringify(items);
    }

    function render() {
        chipsContainer.innerHTML = '';
        items.forEach(function (item, idx) {
            const chip = document.createElement('div');
            chip.className = 'border rounded p-2 mb-2 bg-light';

            const cabecera = document.createElement('div');
            cabecera.className = 'd-flex justify-content-between align-items-start gap-2';

            const texto = document.createElement('span');
            texto.className = 'small';
            texto.textContent = `${item.codigo} - ${item.display}`;

            const btnQuitar = document.createElement('button');
            btnQuitar.type = 'button';
            btnQuitar.className = 'btn-close flex-shrink-0';
            btnQuitar.setAttribute('aria-label', 'Quitar');
            btnQuitar.addEventListener('click', function () {
                items.splice(idx, 1);
                serializar();
                render();
            });

            cabecera.appendChild(texto);
            cabecera.appendChild(btnQuitar);
            chip.appendChild(cabecera);

            if (config.conParentesco) {
                const grupo = document.createElement('div');
                grupo.className = 'mt-1 d-flex flex-wrap gap-3';
                (window.PARENTESCO_OPCIONES || []).forEach(function (par) {
                    const cod = par[0];
                    const etiqueta = par[1];
                    const wrap = document.createElement('div');
                    wrap.className = 'form-check form-check-inline m-0';

                    const chk = document.createElement('input');
                    chk.type = 'checkbox';
                    chk.className = 'form-check-input';
                    chk.id = `${config.hiddenFieldId}_${idx}_${cod}`;
                    chk.checked = (item.parentesco || []).includes(cod);
                    chk.addEventListener('change', function () {
                        item.parentesco = item.parentesco || [];
                        if (chk.checked) {
                            if (!item.parentesco.includes(cod)) item.parentesco.push(cod);
                        } else {
                            item.parentesco = item.parentesco.filter((p) => p !== cod);
                        }
                        serializar();
                    });

                    const lbl = document.createElement('label');
                    lbl.className = 'form-check-label small';
                    lbl.setAttribute('for', chk.id);
                    lbl.textContent = etiqueta;

                    wrap.appendChild(chk);
                    wrap.appendChild(lbl);
                    grupo.appendChild(wrap);
                });
                const ayuda = document.createElement('div');
                ayuda.className = 'small text-muted mt-1';
                ayuda.textContent = '¿Quién de la familia?';
                chip.appendChild(ayuda);
                chip.appendChild(grupo);

                const grupoLinea = document.createElement('div');
                grupoLinea.className = 'mt-1 d-flex flex-wrap gap-3';
                [['materna', 'Línea materna'], ['paterna', 'Línea paterna']].forEach(function (par) {
                    const valor = par[0];
                    const etiqueta = par[1];
                    const wrap = document.createElement('div');
                    wrap.className = 'form-check form-check-inline m-0';

                    const radio = document.createElement('input');
                    radio.type = 'radio';
                    radio.className = 'form-check-input';
                    radio.name = `${config.hiddenFieldId}_${idx}_linea`;
                    radio.id = `${config.hiddenFieldId}_${idx}_linea_${valor}`;
                    radio.checked = item.linea === valor;
                    radio.addEventListener('change', function () {
                        if (radio.checked) {
                            item.linea = valor;
                            serializar();
                        }
                    });

                    const lblLinea = document.createElement('label');
                    lblLinea.className = 'form-check-label small';
                    lblLinea.setAttribute('for', radio.id);
                    lblLinea.textContent = etiqueta;

                    wrap.appendChild(radio);
                    wrap.appendChild(lblLinea);
                    grupoLinea.appendChild(wrap);
                });
                const ayudaLinea = document.createElement('div');
                ayudaLinea.className = 'small text-muted mt-2';
                ayudaLinea.textContent = '¿Por línea materna o paterna?';
                chip.appendChild(ayudaLinea);
                chip.appendChild(grupoLinea);
            }

            chipsContainer.appendChild(chip);
        });
    }

    // Agrega el código resuelto del datalist como chip. `mostrarError`
    // controla si un valor que todavía no coincide con el datalist se
    // marca como inválido (sí al hacer click en "Agregar"; no mientras el
    // usuario sigue escribiendo/seleccionando, para no mostrar errores de
    // más en cada tecla).
    function intentarAgregar(mostrarError) {
        const resuelto = resolverDesdeDatalist(input);
        if (!resuelto) {
            if (mostrarError) {
                input.classList.add('is-invalid');
                setTimeout(() => input.classList.remove('is-invalid'), 1500);
            }
            return false;
        }
        if (items.some((it) => it.codigo === resuelto.codigo)) {
            input.value = '';
            return true;
        }
        items.push({ codigo: resuelto.codigo, display: resuelto.display, parentesco: [], linea: null });
        serializar();
        render();
        input.value = '';
        return true;
    }

    // Igual que seleccionar una opción del datalist: se agrega de una vez
    // como chip, sin esperar a que se haga click en "Agregar" — ese botón
    // queda disponible para cuando se quiera agregar un valor adicional
    // (pedido explícito de Psicología: antes siempre había que hacer
    // click, incluso para el primer código).
    input.addEventListener('input', function () { intentarAgregar(false); });
    btn.addEventListener('click', function () { intentarAgregar(true); });

    render();
}
