# =============================================================================
# VISTA DE PACIENTE PARA LA PANTALLA DE CONSULTA
# -----------------------------------------------------------------------------
# Convierte el recurso Patient (PatientRDA) + RelatedPerson + datos locales
# de Postgres en un diccionario plano y legible para la plantilla, resolviendo
# cada código contra su catálogo correspondiente.
#
# Todo es defensivo a propósito: un paciente creado con el formulario viejo
# (perfil PacienteCo) no tiene ninguna de estas extensiones — en ese caso el
# campo queda como None y la plantilla lo muestra como "No disponible", en
# vez de fallar.
# =============================================================================

from services.fhir_rda_builder import EXT, GENERO_IDENTIDAD_CODIGO

IDENTIDAD_GENERO_LABEL = {v: k.replace('_', ' ').capitalize() for k, v in GENERO_IDENTIDAD_CODIGO.items()}
IDENTIDAD_GENERO_CLAVE = {v: k for k, v in GENERO_IDENTIDAD_CODIGO.items()}  # '01' -> 'masculino'
SEXO_BIOLOGICO_LABEL = {'01': 'Hombre', '02': 'Mujer', '03': 'Indeterminado o Intersexual'}
ZONA_RESIDENCIA_LABEL = {'01': 'Urbana', '02': 'Rural'}
ESTADO_CIVIL_LABEL = {
    'soltero': 'Soltero(a)', 'casado': 'Casado(a)', 'union_libre': 'Unión libre',
    'separado': 'Separado(a)', 'divorciado': 'Divorciado(a)', 'viudo': 'Viudo(a)',
}
REGIMEN_LABEL = {
    'contributivo': 'Contributivo', 'subsidiado': 'Subsidiado',
    'especial': 'Especial', 'exceptuado': 'Exceptuado',
}


def _find_extension(extensions, url):
    for ext in (extensions or []):
        if ext.get('url') == url:
            return ext
    return None


def _find_all_extensions(extensions, url):
    return [ext for ext in (extensions or []) if ext.get('url') == url]


def _coding_code(ext):
    if not ext:
        return None
    return (ext.get('valueCoding') or {}).get('code')


def _catalogo_por_codigo(catalogo, campo_codigo, campo_label, codigo):
    if codigo is None:
        return None
    for item in catalogo:
        if str(item.get(campo_codigo)) == str(codigo):
            return item.get(campo_label)
    return codigo  # si no está en el catálogo, mostramos el código crudo


def _extraer_campos_comunes(patient, related_persons, catalogos):
    """Descompone el recurso Patient crudo en sus valores atómicos —
    compartido entre build_patient_view (que además resuelve catálogos
    para mostrar etiquetas legibles) y build_patient_form_data (que deja
    los códigos crudos, porque asi es como los espera el formulario de
    edición para marcar la opción correcta como seleccionada)."""
    name = (patient.get('name') or [{}])[0]
    extensions = patient.get('extension') or []
    address = (patient.get('address') or [{}])[0]
    address_ext = address.get('extension') or []

    apellido_materno = None
    family_ext = (name.get('_family') or {}).get('extension') or []
    ext_madre = _find_extension(family_ext, EXT['mothers_family_name'])
    if ext_madre:
        apellido_materno = ext_madre.get('valueString')

    nacionalidad_codigo = _coding_code(_find_extension(extensions, EXT['nationality']))
    lugar_nacimiento_codigo = ((_find_extension(extensions, EXT['birth_place']) or {}).get('valueAddress') or {}).get('country')
    grupo_etnico_codigo = _coding_code(_find_extension(extensions, EXT['ethnicity']))
    identidad_genero_codigo = _coding_code(_find_extension(extensions, EXT['gender_identity']))
    sexo_codigo = _coding_code(_find_extension(extensions, EXT['biological_gender']))
    discapacidad_codigos = [
        _coding_code(ext) for ext in _find_all_extensions(extensions, EXT['disability'])
    ]
    municipio_codigo = _coding_code(_find_extension(address_ext, EXT['divipola_municipality']))
    zona_codigo = _coding_code(_find_extension(address_ext, EXT['residence_zone']))

    municipio_label = None
    if municipio_codigo:
        match = next(
            (m for m in catalogos['municipios'] if m.get('codigo_divipola') == municipio_codigo),
            None
        )
        if match:
            municipio_label = f"{match['municipio']}, {match['departamento']}"

    contacto_emergencia_raw = None
    if related_persons:
        contacto_emergencia_raw = related_persons[0]

    return {
        'name': name, 'address': address, 'apellido_materno': apellido_materno,
        'nacionalidad_codigo': nacionalidad_codigo, 'lugar_nacimiento_codigo': lugar_nacimiento_codigo,
        'grupo_etnico_codigo': grupo_etnico_codigo, 'identidad_genero_codigo': identidad_genero_codigo,
        'sexo_codigo': sexo_codigo, 'discapacidad_codigos': discapacidad_codigos,
        'municipio_codigo': municipio_codigo, 'municipio_label': municipio_label,
        'zona_codigo': zona_codigo, 'contacto_emergencia_raw': contacto_emergencia_raw,
        'extensions': extensions,
    }


def build_patient_view(patient, related_persons, datos_locales, catalogos):
    """Arma el diccionario de visualización a partir del Patient FHIR crudo,
    la lista de RelatedPerson vinculados, la fila de datos locales (o None),
    y los catálogos ya cargados."""
    c = _extraer_campos_comunes(patient, related_persons, catalogos)
    paises_por_codigo = {p['codigo_iso']: p['pais'] for p in catalogos['paises'] if p.get('codigo_iso')}

    discapacidad_labels = [
        _catalogo_por_codigo(catalogos['discapacidad'], 'codigo', 'discapacidad', cod)
        for cod in c['discapacidad_codigos']
    ]

    contacto_emergencia = None
    if c['contacto_emergencia_raw']:
        rp = c['contacto_emergencia_raw']
        contacto_emergencia = {
            'nombre': ((rp.get('name') or [{}])[0]).get('text'),
            'telefono': ((rp.get('telecom') or [{}])[0]).get('value'),
            'relacion': ((rp.get('relationship') or [{}])[0]).get('text'),
        }

    return {
        'id': patient.get('id'),
        'tipo_documento': ((((patient.get('identifier') or [{}])[0]).get('type') or {}).get('coding') or [{}])[0].get('code'),
        'numero_documento': (patient.get('identifier') or [{}])[0].get('value'),
        'lugar_expedicion_documento': datos_locales.get('lugar_expedicion_documento') if datos_locales else None,
        'nombres': (c['name'].get('given') or [None])[0],
        'apellido_paterno': c['name'].get('family'),
        'apellido_materno': c['apellido_materno'],
        'fecha_nacimiento': patient.get('birthDate'),
        'identidad_genero': IDENTIDAD_GENERO_LABEL.get(c['identidad_genero_codigo']),
        'sexo_biologico': SEXO_BIOLOGICO_LABEL.get(c['sexo_codigo']),
        'grupo_etnico': _catalogo_por_codigo(catalogos['grupo_etnico'], 'codigo', 'grupo_etnico', c['grupo_etnico_codigo']),
        'discapacidad': discapacidad_labels,
        'nacionalidad': paises_por_codigo.get(c['nacionalidad_codigo']),
        'lugar_nacimiento': paises_por_codigo.get(c['lugar_nacimiento_codigo']),
        'direccion': (c['address'].get('line') or [None])[0],
        'municipio_residencia': c['municipio_label'],
        'zona_residencia': ZONA_RESIDENCIA_LABEL.get(c['zona_codigo']),
        'es_perfil_completo': bool(c['extensions']),  # False = paciente creado con el formulario viejo
        'contacto_emergencia': contacto_emergencia,
        # -- datos locales de PIRE (pueden no existir para pacientes viejos) --
        'telefono': (
            f"{datos_locales['telefono_prefijo']} {datos_locales['telefono_numero']}"
            if datos_locales and datos_locales.get('telefono_numero') else None
        ),
        'correo_electronico': datos_locales.get('correo_electronico') if datos_locales else None,
        'escolaridad': datos_locales.get('escolaridad') if datos_locales else None,
        'estado_civil': ESTADO_CIVIL_LABEL.get(datos_locales.get('estado_civil')) if datos_locales else None,
        'ocupacion': datos_locales.get('ocupacion') if datos_locales else None,
        'empresa_institucion': datos_locales.get('empresa_institucion') if datos_locales else None,
        'eps': (
            _catalogo_por_codigo(catalogos['eps'], 'codigo', 'nombre', datos_locales.get('eps'))
            if datos_locales else None
        ),
        'tipo_afiliado': (
            _catalogo_por_codigo(catalogos['tipo_afiliado'], 'codigo', 'tipo_afiliado', datos_locales.get('tipo_afiliado'))
            if datos_locales else None
        ),
        'regimen': REGIMEN_LABEL.get(datos_locales.get('regimen')) if datos_locales else None,
        # -- propios del formato de Historia Clínica Niños (pacientes menores) --
        'nombre_madre': datos_locales.get('nombre_madre') if datos_locales else None,
        'apellidos_madre': datos_locales.get('apellidos_madre') if datos_locales else None,
        'edad_madre': datos_locales.get('edad_madre') if datos_locales else None,
        'ocupacion_madre': datos_locales.get('ocupacion_madre') if datos_locales else None,
        'nombre_padre': datos_locales.get('nombre_padre') if datos_locales else None,
        'apellidos_padre': datos_locales.get('apellidos_padre') if datos_locales else None,
        'edad_padre': datos_locales.get('edad_padre') if datos_locales else None,
        'ocupacion_padre': datos_locales.get('ocupacion_padre') if datos_locales else None,
        'prepagada': bool(datos_locales.get('prepagada')) if datos_locales else False,
        'prepagada_cual': datos_locales.get('prepagada_cual') if datos_locales else None,
    }


def build_patient_form_data(patient, related_persons, datos_locales, catalogos):
    """Arma el mismo tipo de diccionario que build_patient_view, pero
    dejando los CODIGOS crudos (no las etiquetas legibles) — es lo que
    necesita el formulario de identificación (templates/pacientes/
    identificacion.html) para marcar la opción correcta de cada <select>
    como seleccionada al editar un paciente ya existente. El formulario
    de creación y el de edición son literalmente la misma plantilla; solo
    cambia si 'data' llega vacío (crear) o con estos valores (editar)."""
    c = _extraer_campos_comunes(patient, related_persons, catalogos)

    contacto = c['contacto_emergencia_raw'] or {}
    contacto_nombre = ((contacto.get('name') or [{}])[0]).get('text', '')
    contacto_telefono = ((contacto.get('telecom') or [{}])[0]).get('value', '')
    contacto_relacion = ((contacto.get('relationship') or [{}])[0]).get('text', '')

    return {
        'tipo_documento': ((((patient.get('identifier') or [{}])[0]).get('type') or {}).get('coding') or [{}])[0].get('code', ''),
        'numero_documento': (patient.get('identifier') or [{}])[0].get('value', ''),
        'lugar_expedicion_documento': datos_locales.get('lugar_expedicion_documento', '') if datos_locales else '',
        'nombres': (c['name'].get('given') or [''])[0],
        'apellido_paterno': c['name'].get('family', ''),
        'apellido_materno': c['apellido_materno'] or '',
        'fecha_nacimiento': patient.get('birthDate', ''),
        'identidad_genero': IDENTIDAD_GENERO_CLAVE.get(c['identidad_genero_codigo'], ''),
        'sexo_biologico': c['sexo_codigo'] or '',
        'grupo_etnico': c['grupo_etnico_codigo'] or '',
        'discapacidad': c['discapacidad_codigos'],
        'nacionalidad': c['nacionalidad_codigo'] or '',
        'lugar_nacimiento': c['lugar_nacimiento_codigo'] or '',
        'direccion_residencia': (c['address'].get('line') or [''])[0],
        'municipio_residencia': c['municipio_label'] or '',
        'zona_residencia': c['zona_codigo'] or '',
        # -- datos locales de PIRE (pueden no existir para pacientes viejos) --
        'telefono_prefijo': (datos_locales.get('telefono_prefijo') or '+57') if datos_locales else '+57',
        'telefono_numero': datos_locales.get('telefono_numero', '') if datos_locales else '',
        'correo_electronico': datos_locales.get('correo_electronico', '') if datos_locales else '',
        'escolaridad': datos_locales.get('escolaridad', '') if datos_locales else '',
        'estado_civil': datos_locales.get('estado_civil', '') if datos_locales else '',
        'ocupacion': datos_locales.get('ocupacion', '') if datos_locales else '',
        'empresa_institucion': datos_locales.get('empresa_institucion', '') if datos_locales else '',
        'eps': datos_locales.get('eps', '') if datos_locales else '',
        'tipo_afiliado': datos_locales.get('tipo_afiliado', '') if datos_locales else '',
        'regimen': datos_locales.get('regimen', '') if datos_locales else '',
        # -- propios del formato de Historia Clínica Niños (pacientes menores) --
        'nombre_madre': datos_locales.get('nombre_madre', '') if datos_locales else '',
        'apellidos_madre': datos_locales.get('apellidos_madre', '') if datos_locales else '',
        'edad_madre': datos_locales.get('edad_madre', '') if datos_locales else '',
        'ocupacion_madre': datos_locales.get('ocupacion_madre', '') if datos_locales else '',
        'nombre_padre': datos_locales.get('nombre_padre', '') if datos_locales else '',
        'apellidos_padre': datos_locales.get('apellidos_padre', '') if datos_locales else '',
        'edad_padre': datos_locales.get('edad_padre', '') if datos_locales else '',
        'ocupacion_padre': datos_locales.get('ocupacion_padre', '') if datos_locales else '',
        # -- contacto de emergencia: el telefono queda tal cual se guardo
        # (prefijo+numero concatenados sin separador, ver
        # build_related_person_resource) — no es perfectamente reversible
        # a "prefijo" + "numero" por separado, asi que se deja completo en
        # el campo de numero y el prefijo por defecto, editable a mano si
        # hace falta corregirlo.
        'contacto_emergencia_nombre': contacto_nombre,
        'contacto_emergencia_prefijo': '+57',
        'contacto_emergencia_telefono': contacto_telefono,
        'contacto_emergencia_relacion': contacto_relacion,
    }
