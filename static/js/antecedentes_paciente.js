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
    { si: 'spa_gate_si', no: 'spa_gate_no', etiqueta: '¿Ha consumido alguna sustancia psicoactiva?' },
    { si: 'riesgo_suicida_check', no: 'riesgo_suicida_no', etiqueta: '¿Presenta riesgo suicida?' },
    { si: 'farmacologicos_si', no: 'farmacologicos_no', etiqueta: 'Tratamientos farmacológicos' },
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

    btnAgregar.addEventListener('click', function () {
        const resuelto = resolverDesdeDatalist(buscador);
        if (!resuelto) {
            buscador.classList.add('is-invalid');
            setTimeout(() => buscador.classList.remove('is-invalid'), 1500);
            return;
        }
        agregarChip(resuelto.codigo, resuelto.display);
        buscador.value = '';
    });

    (window.FARMACOLOGICOS_PRECARGADOS || []).forEach(function (f) {
        agregarChip(f.codigo, f.principio_activo);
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
    inicializarAlertaRiesgoSuicidaBoton();
    (window.CHIP_LIST_CONFIGS || []).forEach(inicializarListaChips);
});
