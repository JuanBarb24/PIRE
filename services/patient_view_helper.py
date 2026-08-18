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


def build_patient_view(patient, related_persons, datos_locales, catalogos):
    """Arma el diccionario de visualización a partir del Patient FHIR crudo,
    la lista de RelatedPerson vinculados, la fila de datos locales (o None),
    y los catálogos ya cargados."""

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
    discapacidad_labels = [
        _catalogo_por_codigo(catalogos['discapacidad'], 'codigo', 'discapacidad', c)
        for c in discapacidad_codigos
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

    paises_por_codigo = {p['codigo_iso']: p['pais'] for p in catalogos['paises'] if p.get('codigo_iso')}

    contacto_emergencia = None
    if related_persons:
        rp = related_persons[0]
        contacto_emergencia = {
            'nombre': ((rp.get('name') or [{}])[0]).get('text'),
            'telefono': ((rp.get('telecom') or [{}])[0]).get('value'),
            'relacion': ((rp.get('relationship') or [{}])[0]).get('text'),
        }

    return {
        'id': patient.get('id'),
        'tipo_documento': ((((patient.get('identifier') or [{}])[0]).get('type') or {}).get('coding') or [{}])[0].get('code'),
        'numero_documento': (patient.get('identifier') or [{}])[0].get('value'),
        'nombres': (name.get('given') or [None])[0],
        'apellido_paterno': name.get('family'),
        'apellido_materno': apellido_materno,
        'fecha_nacimiento': patient.get('birthDate'),
        'identidad_genero': IDENTIDAD_GENERO_LABEL.get(identidad_genero_codigo),
        'sexo_biologico': SEXO_BIOLOGICO_LABEL.get(sexo_codigo),
        'grupo_etnico': _catalogo_por_codigo(catalogos['grupo_etnico'], 'codigo', 'grupo_etnico', grupo_etnico_codigo),
        'discapacidad': discapacidad_labels,
        'nacionalidad': paises_por_codigo.get(nacionalidad_codigo),
        'lugar_nacimiento': paises_por_codigo.get(lugar_nacimiento_codigo),
        'direccion': (address.get('line') or [None])[0],
        'municipio_residencia': municipio_label,
        'zona_residencia': ZONA_RESIDENCIA_LABEL.get(zona_codigo),
        'es_perfil_completo': bool(extensions),  # False = paciente creado con el formulario viejo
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
    }
