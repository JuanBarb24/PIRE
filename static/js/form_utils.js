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

    btn.addEventListener('click', function () {
        const resuelto = resolverDesdeDatalist(input);
        if (!resuelto) {
            input.classList.add('is-invalid');
            setTimeout(() => input.classList.remove('is-invalid'), 1500);
            return;
        }
        if (items.some((it) => it.codigo === resuelto.codigo)) {
            input.value = '';
            return;
        }
        items.push({ codigo: resuelto.codigo, display: resuelto.display, parentesco: [], linea: null });
        serializar();
        render();
        input.value = '';
    });

    render();
}
