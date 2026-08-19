# =============================================================================
# EXTRACCIÓN Y VALIDACIÓN DEL FORMULARIO DE IDENTIFICACIÓN DE PACIENTE
# -----------------------------------------------------------------------------
# Lógica compartida entre el formulario de Psicología y el formulario
# general de PIRE — ambos usan exactamente los mismos 25 campos y las
# mismas reglas de validación.
# =============================================================================

import re
import unicodedata

# Formato esperado del número de documento según el tipo — debe coincidir
# con CONFIG_DOCUMENTO en static/js/identificacion_paciente.js. La validación
# en el navegador es solo para comodidad del usuario; esta es la que de
# verdad protege los datos (el JS se puede evitar enviando el POST directo).
PATRONES_NUMERO_DOCUMENTO = {
    'CC': r'^[0-9]{6,10}$',
    'TI': r'^[0-9]{8,11}$',
    'CE': r'^[A-Za-z0-9]{1,15}$',
    'PA': r'^[A-Za-z0-9]{1,15}$',
    'RC': r'^[0-9]{1,11}$',
    'MS': r'^[0-9]{1,11}$',
    'AS': r'^[0-9]{1,11}$',
    'PPT': r'^[A-Za-z0-9]{1,15}$',
}


def normalizar_texto(texto):
    """Quita tildes/diéresis y pasa a minúsculas para comparar texto libre
    sin que 'Bogota' (sin tilde) o 'BOGOTÁ' (mayúsculas) queden tratados
    como distintos de 'Bogotá' — la falta de esta homogeneización fue
    señalada explícitamente por uno de los ingenieros entrevistados como
    una limitación real de integración entre sistemas. No se usa para
    decidir qué se GUARDA (el catálogo conserva su forma canónica con
    tildes), solo para decidir si dos textos se refieren a lo mismo."""
    sin_tildes = unicodedata.normalize('NFKD', texto or '')
    sin_tildes = ''.join(c for c in sin_tildes if not unicodedata.combining(c))
    return ' '.join(sin_tildes.strip().lower().split())


def resolver_municipio(municipios_catalogo, texto_municipio):
    """El municipio viaja como texto libre ("Municipio, Departamento")
    elegido de la lista con autocompletar — hay que resolverlo al código
    DIVIPOLA real antes de construir el recurso FHIR. Devuelve None si el
    texto no coincide con ninguna entrada del catálogo.

    La comparación es insensible a tildes/mayúsculas (normalizar_texto):
    alguien que escriba "Bogota, Bogota D.C." sin tildes debe resolver al
    mismo código DIVIPOLA que "Bogotá, Bogotá D.C." — antes se exigía una
    coincidencia exacta caracter por caracter, y un dato tan común como
    una ciudad sin tildes quedaba rechazado."""
    municipios_por_texto = {
        normalizar_texto(f"{m['municipio']}, {m['departamento']}"): m['codigo_divipola']
        for m in municipios_catalogo
    }
    return municipios_por_texto.get(normalizar_texto(texto_municipio))


def extraer_datos_formulario(form, catalogos):
    """Valida y extrae los datos del formulario de identificación.

    Devuelve (data, errores). Si `errores` no está vacío, `data` es None y
    el formulario debe volver a mostrarse con esos mensajes.
    """
    municipio_texto = (form.get('municipio_residencia', '') or '').strip()
    nacionalidad = form.get('nacionalidad', '')
    tipo_documento = form.get('tipo_documento', '')
    numero_documento = (form.get('numero_documento', '') or '').strip()
    codigo_divipola = resolver_municipio(catalogos['municipios'], municipio_texto)
    discapacidades = form.getlist('discapacidad')

    errores = []
    # El municipio DIVIPOLA solo existe para Colombia — si el paciente no
    # es de nacionalidad colombiana, el campo queda deshabilitado en el
    # formulario (ver static/js/identificacion_paciente.js) y no se exige
    # aquí tampoco.
    if nacionalidad == 'CO' and not codigo_divipola:
        errores.append('Seleccione un municipio válido de la lista (escriba y elija una opción).')
    if not discapacidades:
        errores.append('Seleccione al menos una opción en Discapacidad (puede ser "Sin discapacidad").')

    patron_documento = PATRONES_NUMERO_DOCUMENTO.get(tipo_documento)
    if patron_documento and not re.match(patron_documento, numero_documento):
        errores.append('El número de documento no tiene un formato válido para el tipo de documento seleccionado.')

    if errores:
        return None, errores

    data = {
        'nombres': form.get('nombres', ''),
        'apellido_paterno': form.get('apellido_paterno', ''),
        'apellido_materno': form.get('apellido_materno', ''),
        'tipo_documento': tipo_documento,
        'numero_documento': numero_documento,
        'fecha_nacimiento': form.get('fecha_nacimiento', ''),
        'lugar_nacimiento': form.get('lugar_nacimiento', ''),
        'nacionalidad': form.get('nacionalidad', ''),
        'identidad_genero': form.get('identidad_genero', ''),
        'sexo_biologico': form.get('sexo_biologico', ''),
        'grupo_etnico': form.get('grupo_etnico', ''),
        'discapacidad': discapacidades,
        'escolaridad': form.get('escolaridad', ''),
        'estado_civil': form.get('estado_civil', ''),
        'ocupacion': form.get('ocupacion', ''),
        'empresa_institucion': form.get('empresa_institucion', ''),
        'municipio_residencia': municipio_texto,
        'municipio_codigo_divipola': codigo_divipola,
        'zona_residencia': form.get('zona_residencia', ''),
        'direccion_residencia': form.get('direccion_residencia', ''),
        'telefono_prefijo': form.get('telefono_prefijo', ''),
        'telefono_numero': form.get('telefono_numero', ''),
        'correo_electronico': form.get('correo_electronico', ''),
        'contacto_emergencia_nombre': form.get('contacto_emergencia_nombre', ''),
        'contacto_emergencia_prefijo': form.get('contacto_emergencia_prefijo', ''),
        'contacto_emergencia_telefono': form.get('contacto_emergencia_telefono', ''),
        'contacto_emergencia_relacion': form.get('contacto_emergencia_relacion', ''),
        'eps': form.get('eps', ''),
        'tipo_afiliado': form.get('tipo_afiliado', ''),
        'regimen': form.get('regimen', ''),
    }

    return data, []


def cargar_catalogo(catalogos_dir, nombre):
    import json
    import os
    ruta = os.path.join(catalogos_dir, f'{nombre}.json')
    with open(ruta, encoding='utf-8') as f:
        return json.load(f)


def cargar_todos_los_catalogos(catalogos_dir):
    return {
        'municipios': cargar_catalogo(catalogos_dir, 'municipios'),
        'paises': cargar_catalogo(catalogos_dir, 'paises'),
        'ocupaciones': cargar_catalogo(catalogos_dir, 'ocupaciones_rips'),
        'escolaridad': cargar_catalogo(catalogos_dir, 'escolaridad'),
        'eps': cargar_catalogo(catalogos_dir, 'eps'),
        'tipo_afiliado': cargar_catalogo(catalogos_dir, 'tipo_afiliado'),
        'grupo_etnico': cargar_catalogo(catalogos_dir, 'grupo_etnico'),
        'discapacidad': cargar_catalogo(catalogos_dir, 'discapacidad'),
    }
