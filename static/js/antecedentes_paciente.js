// Antecedentes: revelar campos al marcar checkboxes, y manejo de listas de
// chips (CIE-10, CIE-11, farmacológicos) con agregar/quitar.
// inicializarToggles(), inicializarChecksExclusivos(), resolverDesdeDatalist()
// e inicializarListaChips() viven en form_utils.js (cargar ese archivo antes
// que este).

// "Buscar en todos los códigos": cada checkbox intercambia el atributo
// list del input de búsqueda vecino entre la lista prioritaria de la
// subsección y la lista completa física/mental.
function inicializarTogglesListaCompleta() {
    document.querySelectorAll('.toggle-lista-completa').forEach(function (chk) {
        const contenedor = chk.closest('.mb-2');
        const input = contenedor ? contenedor.querySelector('input[type="text"]') : null;
        if (!input) return;
        chk.addEventListener('change', function () {
            input.value = '';
            input.setAttribute('list', chk.checked ? input.dataset.listaCompleta : input.dataset.listaPriori);
        });
    });
}

// Preguntas que exigen marcar Sí o No explícitamente (no basta con
// dejarlas sin marcar): antes de enviar el formulario se valida que todas
// tengan una respuesta, deteniendo el envío en la primera que falte.
const GRUPOS_SI_NO_OBLIGATORIOS = [
    { si: 'personales_fisica_gate_si', no: 'personales_fisica_gate_no', etiqueta: '¿Tiene antecedentes físicos?' },
    { si: 'personales_mental_gate_si', no: 'personales_mental_gate_no', etiqueta: '¿Tiene antecedentes mentales?' },
    { si: 'familiares_fisica_gate_si', no: 'familiares_fisica_gate_no', etiqueta: 'Antecedentes familiares — ¿Tiene antecedentes físicos?' },
    { si: 'familiares_mental_gate_si', no: 'familiares_mental_gate_no', etiqueta: 'Antecedentes familiares — ¿Tiene antecedentes mentales?' },
    { si: 'habito_sueno_con', no: 'habito_sueno_sin', etiqueta: 'Hábitos de sueño' },
    { si: 'habito_alimentacion_con', no: 'habito_alimentacion_sin', etiqueta: 'Hábitos de alimentación' },
    { si: 'spa_gate_si', no: 'spa_gate_no', etiqueta: '¿Ha consumido alguna sustancia psicoactiva?' },
    { si: 'riesgo_suicida_check', no: 'riesgo_suicida_no', etiqueta: '¿Presenta riesgo suicida?' },
    { si: 'farmacologicos_si', no: 'farmacologicos_no', etiqueta: 'Tratamientos farmacológicos' },
    { si: 'alergicos_si', no: 'alergicos_no', etiqueta: 'Alergias, intolerancias o reacciones adversas' },
];

// Si se marca "Sí" en alguno de estos 4 gates (antecedentes físicos/
// mentales, personales o familiares), no basta con el Sí: hay que decir
// de qué tipo se trata marcando al menos una subsección (Neurológicos,
// Cardiovasculares, Psicológicos, etc.). El prefijo identifica esas
// subsecciones por id (p. ej. "personales_fisica_neurologicos_check",
// "personales_fisica_cardiovasculares_check", ...) sin necesidad de
// conocer aquí la lista completa de subsecciones.
const GRUPOS_TIPO_OBLIGATORIO = [
    { gateSi: 'personales_fisica_gate_si', prefijo: 'personales_fisica_', etiqueta: 'Antecedentes personales — antecedentes físicos' },
    { gateSi: 'personales_mental_gate_si', prefijo: 'personales_mental_', etiqueta: 'Antecedentes personales — antecedentes mentales' },
    { gateSi: 'familiares_fisica_gate_si', prefijo: 'familiares_fisica_', etiqueta: 'Antecedentes familiares — antecedentes físicos' },
    { gateSi: 'familiares_mental_gate_si', prefijo: 'familiares_mental_', etiqueta: 'Antecedentes familiares — antecedentes mentales' },
];

function inicializarValidacionEnvio() {
    const form = document.getElementById('formAntecedentes');
    if (!form) return;
    form.addEventListener('submit', function (e) {
        for (const grupo of GRUPOS_SI_NO_OBLIGATORIOS) {
            const si = document.getElementById(grupo.si);
            const no = document.getElementById(grupo.no);
            if (si && no && !si.checked && !no.checked) {
                e.preventDefault();
                alert('Debe marcar Sí o No en: "' + grupo.etiqueta + '".');
                si.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }

        // ¿Tiene antecedentes físicos/mentales? = Sí exige marcar al menos
        // un tipo (subsección) concreto — antes se podía dejar en "Sí" sin
        // ninguna subsección marcada.
        for (const grupo of GRUPOS_TIPO_OBLIGATORIO) {
            const gateSi = document.getElementById(grupo.gateSi);
            if (!gateSi || !gateSi.checked) continue;
            const marcados = form.querySelectorAll('input[type="checkbox"][id^="' + grupo.prefijo + '"][id$="_check"]:checked');
            if (marcados.length === 0) {
                e.preventDefault();
                alert('En "' + grupo.etiqueta + '" marcó que sí tiene antecedentes: debe seleccionar al menos un tipo (o marque "No" si no aplica).');
                gateSi.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }

        // Tratamientos farmacológicos = Sí exige al menos un principio
        // activo agregado — antes se podía marcar "Sí" sin agregar ninguno.
        const farmacologicosSi = document.getElementById('farmacologicos_si');
        if (farmacologicosSi && farmacologicosSi.checked) {
            const hiddenContenedor = document.getElementById('farmacologicosHidden');
            if (!hiddenContenedor || hiddenContenedor.children.length === 0) {
                e.preventDefault();
                alert('Marcó que sí tiene tratamiento farmacológico: debe agregar al menos un principio activo (o marque "No" si no aplica).');
                const buscador = document.getElementById('buscador_farmacologico');
                if (buscador) buscador.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }

        // Cada sustancia psicoactiva marcada exige al menos una frecuencia
        // — antes se podía marcar la sustancia y dejar la frecuencia vacía.
        const sustanciasMarcadas = form.querySelectorAll('input[type="checkbox"][id^="spa_"][id$="_check"]:checked');
        for (const sustancia of sustanciasMarcadas) {
            const clave = sustancia.id.slice('spa_'.length, -'_check'.length);
            const frecuencias = form.querySelectorAll('input[name="spa_' + clave + '_frecuencia"]:checked');
            if (frecuencias.length === 0) {
                e.preventDefault();
                const etiqueta = sustancia.closest('.form-check').querySelector('label').textContent.trim();
                alert('Marcó "' + etiqueta + '" en Consumo de sustancias psicoactivas: debe indicar al menos una frecuencia.');
                sustancia.scrollIntoView({ behavior: 'smooth', block: 'center' });
                return;
            }
        }
    });
}

function inicializarFarmacologicos() {
    const buscador = document.getElementById('buscador_farmacologico');
    const btnAgregar = document.getElementById('btnAgregarFarmacologico');
    const chipsContenedor = document.getElementById('chipsFarmacologicos');
    const hiddenContenedor = document.getElementById('farmacologicosHidden');
    if (!buscador || !btnAgregar || !chipsContenedor || !hiddenContenedor) return;

    const agregados = new Set();

    function agregarChip(codigo, display) {
        if (agregados.has(codigo)) return;
        agregados.add(codigo);

        const chip = document.createElement('span');
        chip.className = 'badge rounded-pill text-bg-light border d-inline-flex align-items-center gap-2 py-2 px-3';
        chip.innerHTML = `${display} <button type="button" class="btn-close btn-close-sm" aria-label="Quitar"></button>`;
        chip.querySelector('button').addEventListener('click', function () {
            agregados.delete(codigo);
            chip.remove();
            hiddenInputCodigo.remove();
            hiddenInputDisplay.remove();
        });

        const hiddenInputCodigo = document.createElement('input');
        hiddenInputCodigo.type = 'hidden';
        hiddenInputCodigo.name = 'farmacologico_codigo[]';
        hiddenInputCodigo.value = codigo;

        const hiddenInputDisplay = document.createElement('input');
        hiddenInputDisplay.type = 'hidden';
        hiddenInputDisplay.name = 'farmacologico_display[]';
        hiddenInputDisplay.value = display;

        chipsContenedor.appendChild(chip);
        hiddenContenedor.appendChild(hiddenInputCodigo);
        hiddenContenedor.appendChild(hiddenInputDisplay);
    }

    // Igual que seleccionar una opción del datalist: se agrega de una vez,
    // sin esperar a que se haga click en "Agregar" — ese botón queda
    // disponible para cuando se quiera agregar un principio activo
    // adicional (antes siempre había que hacer click, incluso para el
    // primero).
    function intentarAgregar(mostrarError) {
        const resuelto = resolverDesdeDatalist(buscador);
        if (!resuelto) {
            if (mostrarError) {
                buscador.classList.add('is-invalid');
                setTimeout(() => buscador.classList.remove('is-invalid'), 1500);
            }
            return;
        }
        agregarChip(resuelto.codigo, resuelto.display);
        buscador.value = '';
    }
    buscador.addEventListener('input', function () { intentarAgregar(false); });
    btnAgregar.addEventListener('click', function () { intentarAgregar(true); });

    (window.FARMACOLOGICOS_PRECARGADOS || []).forEach(function (f) {
        agregarChip(f.codigo, f.principio_activo);
    });
}

// Alergias, intolerancias o reacciones adversas: mismo patrón de
// agregar/quitar "chips" que los tratamientos farmacológicos, pero el tipo
// se elige de un desplegable fijo (catálogo oficial TipoAlergia de la guía
// RDA, 6 categorías) en vez de buscarse en un datalist, y el nombre del
// alérgeno es texto libre.
function inicializarAlergias() {
    const selectTipo = document.getElementById('alergia_tipo_select');
    const inputNombre = document.getElementById('alergia_nombre_input');
    const btnAgregar = document.getElementById('btnAgregarAlergia');
    const chipsContenedor = document.getElementById('chipsAlergias');
    const hiddenContenedor = document.getElementById('alergiasHidden');
    if (!selectTipo || !inputNombre || !btnAgregar || !chipsContenedor || !hiddenContenedor) return;

    function agregarChip(tipoCodigo, tipoTexto, nombre) {
        const chip = document.createElement('span');
        chip.className = 'badge rounded-pill text-bg-light border d-inline-flex align-items-center gap-2 py-2 px-3';
        chip.innerHTML = `${tipoTexto}: ${nombre} <button type="button" class="btn-close btn-close-sm" aria-label="Quitar"></button>`;
        chip.querySelector('button').addEventListener('click', function () {
            chip.remove();
            hiddenTipo.remove();
            hiddenNombre.remove();
        });

        const hiddenTipo = document.createElement('input');
        hiddenTipo.type = 'hidden';
        hiddenTipo.name = 'alergia_tipo[]';
        hiddenTipo.value = tipoCodigo;

        const hiddenNombre = document.createElement('input');
        hiddenNombre.type = 'hidden';
        hiddenNombre.name = 'alergia_nombre[]';
        hiddenNombre.value = nombre;

        chipsContenedor.appendChild(chip);
        hiddenContenedor.appendChild(hiddenTipo);
        hiddenContenedor.appendChild(hiddenNombre);
    }

    btnAgregar.addEventListener('click', function () {
        const tipoCodigo = selectTipo.value;
        const nombre = inputNombre.value.trim();
        if (!tipoCodigo || !nombre) {
            if (!tipoCodigo) selectTipo.classList.add('is-invalid');
            if (!nombre) inputNombre.classList.add('is-invalid');
            setTimeout(function () {
                selectTipo.classList.remove('is-invalid');
                inputNombre.classList.remove('is-invalid');
            }, 1500);
            return;
        }
        agregarChip(tipoCodigo, selectTipo.options[selectTipo.selectedIndex].text, nombre);
        selectTipo.value = '';
        inputNombre.value = '';
    });

    (window.ALERGIAS_PRECARGADAS || []).forEach(function (a) {
        agregarChip(a.tipo_codigo, a.tipo_display, a.nombre_alergeno);
    });
}

// Si se marca "Sí" en riesgo suicida, el botón de guardar cambia de color
// y de texto para avisar de una vez que al guardar se va a crear una
// consulta y remitir directamente al Formato de remisión (ver
// psicologia.antecedentes_paciente en routes.py, que hace ese redireccionamiento
// del lado del servidor cuando llega riesgo_suicida_check marcado).
function inicializarAlertaRiesgoSuicidaBoton() {
    const check = document.getElementById('riesgo_suicida_check');
    const no = document.getElementById('riesgo_suicida_no');
    const boton = document.getElementById('btnGuardarAntecedentes');
    const texto = document.getElementById('btnGuardarAntecedentesTexto');
    if (!check || !boton || !texto) return;

    function actualizar() {
        if (check.checked) {
            boton.classList.remove('btn-primary');
            boton.classList.add('btn-danger');
            texto.innerHTML = '<i class="bi bi-exclamation-triangle-fill"></i> Guardar y remitir por riesgo suicida';
        } else {
            boton.classList.remove('btn-danger');
            boton.classList.add('btn-primary');
            texto.innerHTML = '<i class="bi bi-check-circle"></i> Guardar antecedentes';
        }
    }

    check.addEventListener('change', actualizar);
    if (no) no.addEventListener('change', actualizar);
    actualizar();
}

document.addEventListener('DOMContentLoaded', function () {
    inicializarToggles();
    inicializarChecksExclusivos();
    inicializarTogglesListaCompleta();
    inicializarValidacionEnvio();
    inicializarFarmacologicos();
    inicializarAlergias();
    inicializarAlertaRiesgoSuicidaBoton();
    (window.CHIP_LIST_CONFIGS || []).forEach(inicializarListaChips);
});
