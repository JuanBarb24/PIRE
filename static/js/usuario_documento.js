// Restringe en tiempo real qué se puede escribir en "Document Number"
// según el "Document Type" elegido: solo dígitos para CC, TI, RC, MS y AS;
// letras y/o números para CE y PA. Mismo criterio que
// static/js/identificacion_paciente.js (formulario de pacientes).
const CONFIG_DOCUMENTO_USUARIO = {
    CC: { maxlength: 10, inputmode: 'numeric', ayuda: 'Solo números, hasta 10 dígitos.' },
    TI: { maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    CE: { maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
    PA: { maxlength: 15, inputmode: 'text', ayuda: 'Letras y/o números, hasta 15 caracteres.' },
    RC: { maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    MS: { maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
    AS: { maxlength: 11, inputmode: 'numeric', ayuda: 'Solo números, hasta 11 dígitos.' },
};

function actualizarRestriccionDocumentoUsuario() {
    const tipo = document.getElementById('tipo_documento');
    const numero = document.getElementById('documento');
    const ayuda = document.getElementById('documento_ayuda');
    if (!tipo || !numero) return;

    const config = CONFIG_DOCUMENTO_USUARIO[tipo.value];
    if (config) {
        numero.setAttribute('maxlength', config.maxlength);
        numero.setAttribute('inputmode', config.inputmode);
        if (ayuda) ayuda.textContent = config.ayuda;
    } else {
        numero.removeAttribute('maxlength');
        if (ayuda) ayuda.textContent = '';
    }
    filtrarCaracteresDocumentoUsuario();
}

function filtrarCaracteresDocumentoUsuario() {
    const tipo = document.getElementById('tipo_documento');
    const numero = document.getElementById('documento');
    if (!tipo || !numero) return;

    const config = CONFIG_DOCUMENTO_USUARIO[tipo.value];
    if (!config) return;

    const filtro = config.inputmode === 'numeric' ? /[^0-9]/g : /[^A-Za-z0-9]/g;
    const limpio = numero.value.replace(filtro, '');
    if (limpio !== numero.value) {
        numero.value = limpio;
    }
}

document.addEventListener('DOMContentLoaded', function () {
    const tipoDocumento = document.getElementById('tipo_documento');
    const documento = document.getElementById('documento');

    if (tipoDocumento) {
        tipoDocumento.addEventListener('change', actualizarRestriccionDocumentoUsuario);
        // Estado inicial: por si el formulario se recarga con datos ya
        // diligenciados (ej. tras un error de validación en otro campo).
        actualizarRestriccionDocumentoUsuario();
    }
    if (documento) {
        documento.addEventListener('input', filtrarCaracteresDocumentoUsuario);
    }
});
