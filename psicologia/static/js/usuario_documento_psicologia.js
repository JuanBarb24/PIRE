// Mismo catálogo y las mismas reglas de formato que
// static/js/identificacion_paciente.js (crear paciente), pero conectado a
// los ids del formulario de creación de usuarios de Psicología
// (tipo_documento / documento / documento_ayuda) en vez de
// (tipo_documento / numero_documento / numero_documento_ayuda).
const CONFIG_DOCUMENTO_USUARIO_PSICOLOGIA = {
    CC: { pattern: '[0-9]{6,10}', maxlength: 10, inputmode: 'numeric', ayuda: 'Solo números, entre 6 y 10 dígitos.' },
    TI: { pattern: '[0-9]{8,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, entre 8 y 11 dígitos.' },
    CE: { pattern: '[A-Za-z0-9]{1,15}', maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
    PA: { pattern: '[A-Za-z0-9]{1,15}', maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
    RC: { pattern: '[0-9]{1,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    MS: { pattern: '[0-9]{1,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    AS: { pattern: '[0-9]{1,11}', maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    PPT: { pattern: '[A-Za-z0-9]{1,15}', maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
};

function actualizarValidacionDocumentoUsuarioPsicologia() {
    const tipo = document.getElementById('tipo_documento');
    const numero = document.getElementById('documento');
    const ayuda = document.getElementById('documento_ayuda');
    if (!tipo || !numero) return;

    const config = CONFIG_DOCUMENTO_USUARIO_PSICOLOGIA[tipo.value];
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
}

function filtrarCaracteresDocumentoUsuarioPsicologia() {
    const tipo = document.getElementById('tipo_documento');
    const numero = document.getElementById('documento');
    if (!tipo || !numero) return;

    const config = CONFIG_DOCUMENTO_USUARIO_PSICOLOGIA[tipo.value];
    if (!config) return;

    const filtro = config.inputmode === 'numeric' ? /[^0-9]/g : /[^A-Za-z0-9]/g;
    const limpio = numero.value.replace(filtro, '');
    if (limpio !== numero.value) {
        numero.value = limpio;
    }
}

// Teléfono: se pueden escribir letras hoy y no debería ser posible — solo
// dígitos, igual que en el formulario de identificación de paciente
// (ver filtrarNumeroTelefonico en static/js/identificacion_paciente.js).
function filtrarTelefonoUsuarioPsicologia() {
    const telefono = document.getElementById('telefono');
    if (!telefono) return;
    const limpio = telefono.value.replace(/[^0-9]/g, '');
    if (limpio !== telefono.value) {
        telefono.value = limpio;
    }
}

// Nombres y apellidos: se podían escribir números y no debería ser
// posible — solo letras y espacios (mismo criterio que
// filtrarSoloLetras en static/js/identificacion_paciente.js).
function filtrarSoloLetrasUsuarioPsicologia(input) {
    if (!input) return;
    const filtro = /[^A-Za-zÁÉÍÓÚÑáéíóúñ\s]/g;
    const limpio = input.value.replace(filtro, '');
    if (limpio !== input.value) {
        input.value = limpio;
    }
}

document.addEventListener('DOMContentLoaded', function () {
    const tipoDocumento = document.getElementById('tipo_documento');
    const documento = document.getElementById('documento');
    const telefono = document.getElementById('telefono');

    if (tipoDocumento) {
        tipoDocumento.addEventListener('change', actualizarValidacionDocumentoUsuarioPsicologia);
        // Estado inicial: por si el formulario se recarga con datos ya
        // diligenciados (ej. tras un error de validación en otro campo).
        actualizarValidacionDocumentoUsuarioPsicologia();
    }
    if (documento) {
        documento.addEventListener('input', filtrarCaracteresDocumentoUsuarioPsicologia);
    }
    if (telefono) {
        telefono.addEventListener('input', filtrarTelefonoUsuarioPsicologia);
    }

    ['nombre', 'segundo_nombre', 'apellido', 'segundo_apellido'].forEach(function (id) {
        const campo = document.getElementById(id);
        if (campo) campo.addEventListener('input', function () { filtrarSoloLetrasUsuarioPsicologia(campo); });
    });
});
