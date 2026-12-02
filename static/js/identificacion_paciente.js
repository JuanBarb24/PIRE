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

// Tipos de documento que pueden haberse expedido en el exterior (a
// diferencia de CC, TI, RC, MS y AS, que solo se expiden en Colombia) —
// para estos, además de los municipios de Colombia, el campo "Lugar de
// expedición del documento" también sugiere países.
const DOCUMENTOS_EXPEDIBLES_EN_EXTERIOR = ['CE', 'PA', 'PPT'];

function obtenerPaisesExpedicion() {
    const el = document.getElementById('datos-paises-expedicion');
    if (!el) return [];
    try {
        return JSON.parse(el.textContent);
    } catch (e) {
        return [];
    }
}

function actualizarLugarExpedicion() {
    const tipo = document.getElementById('tipo_documento');
    const datalist = document.getElementById('lista_expedicion_documento');
    const ayuda = document.getElementById('lugar_expedicion_documento_ayuda');
    if (!tipo || !datalist) return;

    // Quita las opciones de país agregadas en una llamada anterior, para
    // no ir acumulándolas cada vez que cambia el tipo de documento.
    datalist.querySelectorAll('option[data-pais]').forEach(function (opt) { opt.remove(); });

    if (DOCUMENTOS_EXPEDIBLES_EN_EXTERIOR.includes(tipo.value)) {
        obtenerPaisesExpedicion().forEach(function (pais) {
            const opt = document.createElement('option');
            opt.value = pais;
            opt.setAttribute('data-pais', '1');
            datalist.appendChild(opt);
        });
        if (ayuda) ayuda.textContent = 'Puede ser un municipio de Colombia o, si el documento se expidió en el exterior, un país.';
    } else if (ayuda) {
        ayuda.textContent = '';
    }
}

// Bloquea en el momento las letras y símbolos en los campos de teléfono
// (prefijo y número, tanto del paciente como del contacto de emergencia)
// — se pueden escribir letras hoy y no debería ser posible.
function filtrarPrefijoTelefonico(input) {
    if (!input) return;
    // Un '+' inicial opcional, seguido solo de dígitos.
    const tieneMas = input.value.startsWith('+');
    const soloDigitos = input.value.replace(/[^0-9]/g, '');
    const limpio = (tieneMas ? '+' : '') + soloDigitos;
    if (limpio !== input.value) {
        input.value = limpio;
    }
}

function filtrarNumeroTelefonico(input) {
    if (!input) return;
    const limpio = input.value.replace(/[^0-9]/g, '');
    if (limpio !== input.value) {
        input.value = limpio;
    }
}

// Colocar un formato para la dirección de residencia: solo permite los
// caracteres que forman parte de una dirección real (letras, números,
// #, -, y la puntuación típica de "Calle 10 # 5-33, Apto 201").
function filtrarCaracteresDireccion(input) {
    if (!input) return;
    const filtro = /[^A-Za-zÁÉÍÓÚÑáéíóúñ0-9°º#().,/\-\s]/g;
    const limpio = input.value.replace(filtro, '');
    if (limpio !== input.value) {
        input.value = limpio;
    }
}

// Nombres y apellidos (paciente, contacto de emergencia, y en el
// formato de menores, madre y padre): se podían escribir números y no
// debería ser posible — solo letras y espacios.
function filtrarSoloLetras(input) {
    if (!input) return;
    const filtro = /[^A-Za-zÁÉÍÓÚÑáéíóúñ\s]/g;
    const limpio = input.value.replace(filtro, '');
    if (limpio !== input.value) {
        input.value = limpio;
    }
}

// Aviso visual (no bloquea el envío, eso lo hace el servidor) de que el
// correo electrónico debe tener la forma usuario@dominio.
function actualizarValidacionEmail(input) {
    const ayuda = document.getElementById('correo_electronico_ayuda');
    if (!input || !ayuda) return;
    const valido = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(input.value);
    if (!input.value || valido) {
        input.classList.remove('is-invalid');
        ayuda.textContent = '';
    } else {
        input.classList.add('is-invalid');
        ayuda.textContent = 'Debe tener un @ y un dominio, por ejemplo: nombre@correo.com.';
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
        tipoDocumento.addEventListener('change', actualizarLugarExpedicion);
        // Estado inicial: por si el formulario se recarga con datos ya
        // diligenciados (ej. tras un error de validación en otro campo).
        actualizarLugarExpedicion();
    }
    if (numeroDocumento) {
        numeroDocumento.addEventListener('input', filtrarCaracteresNumeroDocumento);
    }
    if (fechaNacimiento) {
        fechaNacimiento.addEventListener('change', actualizarEdad);
    }

    // Teléfonos (paciente y contacto de emergencia): solo dígitos, con un
    // '+' inicial opcional en los prefijos.
    const telefonoPrefijo = document.getElementById('telefono_prefijo');
    const telefonoNumero = document.getElementById('telefono_numero');
    const emergenciaPrefijo = document.getElementById('contacto_emergencia_prefijo');
    const emergenciaTelefono = document.getElementById('contacto_emergencia_telefono');
    if (telefonoPrefijo) telefonoPrefijo.addEventListener('input', function () { filtrarPrefijoTelefonico(telefonoPrefijo); });
    if (telefonoNumero) telefonoNumero.addEventListener('input', function () { filtrarNumeroTelefonico(telefonoNumero); });
    if (emergenciaPrefijo) emergenciaPrefijo.addEventListener('input', function () { filtrarPrefijoTelefonico(emergenciaPrefijo); });
    if (emergenciaTelefono) emergenciaTelefono.addEventListener('input', function () { filtrarNumeroTelefonico(emergenciaTelefono); });

    // Dirección de residencia: solo caracteres propios de una dirección.
    const direccionResidencia = document.getElementById('direccion_residencia');
    if (direccionResidencia) direccionResidencia.addEventListener('input', function () { filtrarCaracteresDireccion(direccionResidencia); });

    // Nombres y apellidos: solo letras (paciente, contacto de emergencia
    // y, en el formato de menores, madre y padre — estos últimos no
    // existen en el formulario de adultos, de ahí el getElementById con
    // verificación de null en cada uno).
    ['nombres', 'apellido_paterno', 'apellido_materno', 'contacto_emergencia_nombre', 'nombre_madre', 'nombre_padre'].forEach(function (id) {
        const campo = document.getElementById(id);
        if (campo) campo.addEventListener('input', function () { filtrarSoloLetras(campo); });
    });

    // Correo electrónico: aviso visual de formato inválido (la validación
    // real, que protege aunque se salte el navegador, es del servidor).
    const correoElectronico = document.getElementById('correo_electronico');
    if (correoElectronico) correoElectronico.addEventListener('input', function () { actualizarValidacionEmail(correoElectronico); });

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
