// Configuración de validación del número de documento según el tipo
// seleccionado (cada tipo tiene su propio formato esperado).
const CONFIG_DOCUMENTO = {
    CC: { pattern: '[0-9]{6,10}', maxlength: 10, inputmode: 'numeric', ayuda: 'Solo números, entre 6 y 10 dígitos.' },
    TI: { pattern: '[0-9]{8,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, entre 8 y 11 dígitos.' },
    CE: { pattern: '[A-Za-z0-9]{1,15}', maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
    PA: { pattern: '[A-Za-z0-9]{1,15}', maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
    RC: { pattern: '[0-9]{1,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    MS: { pattern: '[0-9]{1,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    AS: { pattern: '[0-9]{1,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    PPT: { pattern: '[A-Za-z0-9]{1,15}', maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
};

function actualizarValidacionDocumento() {
    const tipo = document.getElementById('tipo_documento');
    const numero = document.getElementById('numero_documento');
    const ayuda = document.getElementById('numero_documento_ayuda');
    if (!tipo || !numero) return;

    const config = CONFIG_DOCUMENTO[tipo.value];
    if (config) {
        numero.setAttribute('pattern', config.pattern);
        numero.setAttribute('maxlength', config.maxlength);
        numero.setAttribute('inputmode', config.inputmode);
        if (ayuda) ayuda.textContent = config.ayuda;
    } else {
        numero.removeAttribute('pattern');
        numero.removeAttribute('maxlength');
        if (ayuda) ayuda.textContent = '';
    }
    numero.value = '';
}

// Bloquea en el momento (no solo al enviar) los caracteres que no
// correspondan al tipo de documento seleccionado: solo dígitos para CC,
// TI, RC, MS y AS; letras y/o números para CE, PA y PPT.
function filtrarCaracteresNumeroDocumento() {
    const tipo = document.getElementById('tipo_documento');
    const numero = document.getElementById('numero_documento');
    if (!tipo || !numero) return;

    const config = CONFIG_DOCUMENTO[tipo.value];
    if (!config) return;

    const filtro = config.inputmode === 'numeric' ? /[^0-9]/g : /[^A-Za-z0-9]/g;
    const limpio = numero.value.replace(filtro, '');
    if (limpio !== numero.value) {
        numero.value = limpio;
    }
}

function actualizarEdad() {
    const fecha = document.getElementById('fecha_nacimiento');
    const edad = document.getElementById('edad_calculada');
    if (!fecha || !edad || !fecha.value) {
        if (edad) edad.value = '';
        return;
    }

    const nacimiento = new Date(fecha.value);
    const hoy = new Date();
    let años = hoy.getFullYear() - nacimiento.getFullYear();
    const aunNoHaCumplido =
        hoy.getMonth() < nacimiento.getMonth() ||
        (hoy.getMonth() === nacimiento.getMonth() && hoy.getDate() < nacimiento.getDate());
    if (aunNoHaCumplido) años -= 1;

    edad.value = (años >= 0 && años <= 120) ? `${años} años` : 'Fecha inválida';
}

// Lugar de nacimiento y Nacionalidad casi siempre son el mismo país —
// al elegir uno, si el otro todavía está vacío, se autocompleta con el
// mismo valor (sin pisar una elección distinta que ya se haya hecho a
// propósito).
const CODIGO_COLOMBIA = 'CO';

function sincronizarPaisResidencia(origenId, destinoId) {
    const origen = document.getElementById(origenId);
    const destino = document.getElementById(destinoId);
    if (!origen || !destino) return;
    if (!destino.value && origen.value) {
        destino.value = origen.value;
    }
}

// El municipio/localidad de residencia usa el catálogo DIVIPOLA, que solo
// existe para Colombia. Si la nacionalidad no es Colombia, el campo se
// deshabilita y se limpia — Zona y Dirección de residencia siguen
// disponibles igual, no dependen del país.
function actualizarBloqueoMunicipio() {
    const nacionalidad = document.getElementById('nacionalidad');
    const municipio = document.getElementById('municipio_residencia');
    const ayuda = document.getElementById('municipio_residencia_ayuda');
    if (!nacionalidad || !municipio) return;

    const esColombia = nacionalidad.value === CODIGO_COLOMBIA;
    municipio.disabled = !esColombia;
    municipio.required = esColombia;
    if (!esColombia) {
        municipio.value = '';
    }
    if (ayuda) {
        ayuda.textContent = esColombia
            ? ''
            : 'No aplica: el paciente no tiene nacionalidad colombiana.';
    }
}

document.addEventListener('DOMContentLoaded', function () {
    const tipoDocumento = document.getElementById('tipo_documento');
    const fechaNacimiento = document.getElementById('fecha_nacimiento');
    const lugarNacimiento = document.getElementById('lugar_nacimiento');
    const nacionalidad = document.getElementById('nacionalidad');

    const numeroDocumento = document.getElementById('numero_documento');
    if (tipoDocumento) {
        tipoDocumento.addEventListener('change', actualizarValidacionDocumento);
    }
    if (numeroDocumento) {
        numeroDocumento.addEventListener('input', filtrarCaracteresNumeroDocumento);
    }
    if (fechaNacimiento) {
        fechaNacimiento.addEventListener('change', actualizarEdad);
    }

    if (lugarNacimiento) {
        lugarNacimiento.addEventListener('change', function () {
            sincronizarPaisResidencia('lugar_nacimiento', 'nacionalidad');
            actualizarBloqueoMunicipio();
        });
    }
    if (nacionalidad) {
        nacionalidad.addEventListener('change', function () {
            sincronizarPaisResidencia('nacionalidad', 'lugar_nacimiento');
            actualizarBloqueoMunicipio();
        });
        // Estado inicial: por si el formulario se recarga con datos ya
        // diligenciados (ej. tras un error de validación en otro campo).
        actualizarBloqueoMunicipio();
    }
});
