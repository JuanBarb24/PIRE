# =============================================================================
# EXTRACCIÓN Y VALIDACIÓN DEL FORMULARIO DE IDENTIFICACIÓN DE PACIENTE
# -----------------------------------------------------------------------------
# Lógica compartida entre el formulario de Psicología y el formulario
# general de PIRE — ambos usan exactamente los mismos 25 campos y las
# mismas reglas de validación.
# =============================================================================

import re
import unicodedata

from utils.validators import PatientValidator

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

# Tipos de documento que puede tener un paciente menor de edad — excluye
# 'CC' (Cédula de ciudadanía, solo 18+) y 'AS' (Adulto sin identificación,
# por definición no aplica a un menor). Usado por
# extraer_datos_formulario_menor() para validar del lado del servidor lo
# mismo que identificacion_menor.html ya restringe en el <select>.
TIPOS_DOCUMENTO_MENOR = {'TI', 'RC', 'MS', 'CE', 'PA', 'PPT'}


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


def resolver_pais(paises_catalogo, texto_pais):
    """Igual que resolver_municipio() pero contra el catálogo de países —
    se usa para el lugar de expedición del documento cuando no coincide
    con ningún municipio de Colombia (documentos expedidos en el
    extranjero, típicamente Cédula de extranjería, Pasaporte o PPT).
    Devuelve el nombre canónico del país tal como está en el catálogo, o
    None si no hay coincidencia."""
    paises_por_texto = {
        normalizar_texto(p['pais']): p['pais']
        for p in paises_catalogo
    }
    return paises_por_texto.get(normalizar_texto(texto_pais))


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

    nombres = (form.get('nombres', '') or '').strip()
    apellido_paterno = (form.get('apellido_paterno', '') or '').strip()
    apellido_materno = (form.get('apellido_materno', '') or '').strip()
    contacto_emergencia_nombre = (form.get('contacto_emergencia_nombre', '') or '').strip()

    # Lugar de expedición del documento: mismo mecanismo que Municipio de
    # residencia (datalist + resolver_municipio) — se elige de la lista de
    # municipios DIVIPOLA, no se escribe libremente. Es opcional. Además de
    # los municipios de Colombia, también se acepta un país del catálogo
    # (resolver_pais): documentos como Cédula de extranjería, Pasaporte o
    # PPT a veces se expidieron en el exterior, y antes ese caso siempre
    # quedaba rechazado porque solo se comparaba contra municipios.
    lugar_expedicion_texto = (form.get('lugar_expedicion_documento', '') or '').strip()
    codigo_lugar_expedicion = (
        resolver_municipio(catalogos['municipios'], lugar_expedicion_texto)
        if lugar_expedicion_texto else None
    )
    pais_lugar_expedicion = (
        resolver_pais(catalogos['paises'], lugar_expedicion_texto)
        if lugar_expedicion_texto and not codigo_lugar_expedicion else None
    )

    telefono_prefijo = (form.get('telefono_prefijo', '') or '').strip()
    telefono_numero = (form.get('telefono_numero', '') or '').strip()
    correo_electronico = (form.get('correo_electronico', '') or '').strip()
    direccion_residencia = (form.get('direccion_residencia', '') or '').strip()
    contacto_emergencia_prefijo = (form.get('contacto_emergencia_prefijo', '') or '').strip()
    contacto_emergencia_telefono = (form.get('contacto_emergencia_telefono', '') or '').strip()

    errores = []
    # El municipio DIVIPOLA solo existe para Colombia — si el paciente no
    # es de nacionalidad colombiana, el campo queda deshabilitado en el
    # formulario (ver static/js/identificacion_paciente.js) y no se exige
    # aquí tampoco.
    if nacionalidad == 'CO' and not codigo_divipola:
        errores.append('Seleccione un municipio válido de la lista (escriba y elija una opción).')
    if lugar_expedicion_texto and not codigo_lugar_expedicion and not pais_lugar_expedicion:
        errores.append('Seleccione un lugar de expedición válido de la lista (un municipio de Colombia o un país), o déjelo en blanco.')
    if not discapacidades:
        errores.append('Seleccione al menos una opción en Discapacidad (puede ser "Sin discapacidad").')

    patron_documento = PATRONES_NUMERO_DOCUMENTO.get(tipo_documento)
    if patron_documento and not re.match(patron_documento, numero_documento):
        errores.append('El número de documento no tiene un formato válido para el tipo de documento seleccionado.')

    # Dirección, teléfono y correo del paciente — mismas reglas de formato
    # que ya venían definidas (y sin usar) en utils/validators.py, ahora
    # conectadas aquí. Contacto de emergencia es opcional: solo se valida
    # el formato si el usuario diligenció algo.
    if not PatientValidator.validate_address(direccion_residencia):
        errores.append('La dirección de residencia no tiene un formato válido (debe incluir letras y números, por ejemplo: Calle 10 # 5-33).')
    if not PatientValidator.validate_phone_prefix(telefono_prefijo):
        errores.append('El prefijo telefónico no es válido (ej. +57).')
    if not PatientValidator.validate_phone_digits(telefono_numero):
        errores.append('El teléfono no tiene un formato válido (solo números, entre 7 y 15 dígitos).')
    if not PatientValidator.validate_email(correo_electronico):
        errores.append('El correo electrónico no tiene un formato válido (debe incluir @ y un dominio, ej. nombre@correo.com).')
    if contacto_emergencia_prefijo and not PatientValidator.validate_phone_prefix(contacto_emergencia_prefijo):
        errores.append('El prefijo telefónico del contacto de emergencia no es válido (ej. +57).')
    if contacto_emergencia_telefono and not PatientValidator.validate_phone_digits(contacto_emergencia_telefono):
        errores.append('El teléfono del contacto de emergencia no tiene un formato válido (solo números, entre 7 y 15 dígitos).')

    # Nombres y apellidos: solo letras y espacios, sin números — antes el
    # formulario los dejaba pasar (el pattern del HTML es decorativo, el
    # formulario tiene novalidate). Contacto de emergencia es opcional:
    # solo se valida si se diligenció.
    if not PatientValidator.validate_letters_only(nombres):
        errores.append('Los nombres solo deben contener letras (sin números).')
    if not PatientValidator.validate_letters_only(apellido_paterno):
        errores.append('El primer apellido solo debe contener letras (sin números).')
    if not PatientValidator.validate_letters_only(apellido_materno):
        errores.append('El segundo apellido solo debe contener letras (sin números).')
    if contacto_emergencia_nombre and not PatientValidator.validate_letters_only(contacto_emergencia_nombre):
        errores.append('El nombre del contacto de emergencia solo debe contener letras (sin números).')

    if errores:
        return None, errores

    data = {
        'nombres': nombres,
        'apellido_paterno': apellido_paterno,
        'apellido_materno': apellido_materno,
        'tipo_documento': tipo_documento,
        'numero_documento': numero_documento,
        'lugar_expedicion_documento': lugar_expedicion_texto,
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
        'direccion_residencia': direccion_residencia,
        'telefono_prefijo': telefono_prefijo,
        'telefono_numero': telefono_numero,
        'correo_electronico': correo_electronico,
        'contacto_emergencia_nombre': contacto_emergencia_nombre,
        'contacto_emergencia_prefijo': contacto_emergencia_prefijo,
        'contacto_emergencia_telefono': contacto_emergencia_telefono,
        'contacto_emergencia_relacion': form.get('contacto_emergencia_relacion', ''),
        'eps': form.get('eps', ''),
        'tipo_afiliado': form.get('tipo_afiliado', ''),
        'regimen': form.get('regimen', ''),
        'prepagada': bool(form.get('prepagada')),
        'prepagada_cual': (form.get('prepagada_cual', '') or '').strip() if form.get('prepagada') else '',
    }

    return data, []


def extraer_datos_formulario_menor(form, catalogos):
    """Variante de extraer_datos_formulario() para el formato de Historia
    Clínica Niños (Colegio de Psicología): mismos 25 campos y las mismas
    reglas de validación (se apoya en la función de arriba, no la
    duplica), más 4 campos propios del formato de menores — nombre y
    ocupación de la madre y del padre — que no existen en el formulario
    de adultos y por eso no viven en extraer_datos_formulario()."""
    data, errores = extraer_datos_formulario(form, catalogos)
    if errores:
        return None, errores

    if data['tipo_documento'] not in TIPOS_DOCUMENTO_MENOR:
        return None, ['Tipo de documento no válido para un paciente menor de edad.']

    nombre_madre = (form.get('nombre_madre', '') or '').strip()
    nombre_padre = (form.get('nombre_padre', '') or '').strip()
    apellidos_madre = (form.get('apellidos_madre', '') or '').strip()
    apellidos_padre = (form.get('apellidos_padre', '') or '').strip()
    edad_madre = (form.get('edad_madre', '') or '').strip()
    edad_padre = (form.get('edad_padre', '') or '').strip()

    # Igual que los demás nombres: solo letras y espacios, sin números.
    # Nombre, apellidos y edad son todos opcionales — solo se valida el
    # formato si se diligenciaron.
    errores_padres = []
    if nombre_madre and not PatientValidator.validate_letters_only(nombre_madre):
        errores_padres.append('El nombre de la madre solo debe contener letras (sin números).')
    if nombre_padre and not PatientValidator.validate_letters_only(nombre_padre):
        errores_padres.append('El nombre del padre solo debe contener letras (sin números).')
    if apellidos_madre and not PatientValidator.validate_letters_only(apellidos_madre):
        errores_padres.append('Los apellidos de la madre solo deben contener letras (sin números).')
    if apellidos_padre and not PatientValidator.validate_letters_only(apellidos_padre):
        errores_padres.append('Los apellidos del padre solo deben contener letras (sin números).')
    if edad_madre and not edad_madre.isdigit():
        errores_padres.append('La edad de la madre debe ser un número.')
    if edad_padre and not edad_padre.isdigit():
        errores_padres.append('La edad del padre debe ser un número.')
    if errores_padres:
        return None, errores_padres

    data['nombre_madre'] = nombre_madre
    data['apellidos_madre'] = apellidos_madre
    data['edad_madre'] = edad_madre
    data['ocupacion_madre'] = form.get('ocupacion_madre', '')
    data['nombre_padre'] = nombre_padre
    data['apellidos_padre'] = apellidos_padre
    data['edad_padre'] = edad_padre
    data['ocupacion_padre'] = form.get('ocupacion_padre', '')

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
