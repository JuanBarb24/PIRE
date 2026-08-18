# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE ANTECEDENTES (Psicología)
# -----------------------------------------------------------------------------
# 4 secciones: Personales, Familiares, SPA, Riesgo Suicida (Farmacológicos
# vive dentro de Personales). Ver services/fhir_antecedentes_builder.py para
# cómo se traduce cada sección a recursos FHIR.
#
# Personales y Familiares siguen las subsecciones oficiales del "Formato
# Historia Clínica Adultos - Colegio de Psicología": dentro de cada una se
# pueden agregar varios códigos CIE-10 y/o CIE-11 (listas independientes,
# no acopladas 1 a 1) más una observación compartida por subsección. En
# Familiares, cada código agregado lleva además su propio grupo de
# checkboxes de parentesco (quién de la familia lo padece) — por eso un
# mismo código puede terminar repartido entre varios familiares.
# =============================================================================

import json

from services.patient_form_helper import cargar_catalogo

SUBSECCIONES_FISICA = [
    ('neurologicos', 'Neurológicos'),
    ('cardiovasculares', 'Cardiovasculares'),
    ('sensoriales', 'Sensoriales'),
    ('cancer_tumores', 'Cáncer/Tumores'),
    ('desarrollo', 'Del desarrollo'),
    ('diabetes', 'Diabetes'),
    ('toxico_alergicos', 'Tóxico/Alérgicos'),
    ('otros', 'Otros'),
]
SUBSECCIONES_MENTAL = [
    ('psicologicos', 'Psicológicos'),
    ('psiquiatricos', 'Psiquiátricos'),
    ('adicciones', 'Adicciones'),
    ('riesgo_suicida', 'Riesgo Suicida'),
    ('discapacidad_intelectual', 'Discapacidad Intelectual'),
    ('otros', 'Otros'),
]
AREAS_ANTECEDENTE = [
    ('fisica', 'Física'),
    ('mental', 'Mental'),
]
SUBSECCIONES_POR_AREA = {
    'fisica': SUBSECCIONES_FISICA,
    'mental': SUBSECCIONES_MENTAL,
}

PARENTESCO_OPCIONES = [
    ('01', 'Padres'),
    ('02', 'Hermanos'),
    ('03', 'Tíos'),
    ('04', 'Abuelos'),
]

SPA_SUSTANCIAS = [
    ('tabaco', 'Tabaco/cigarrillo'),
    ('alcohol', 'Alcohol'),
    ('marihuana', 'Marihuana'),
    ('cocaina', 'Cocaína'),
    ('basuco', 'Basuco'),
    ('extasis', 'Éxtasis'),
    ('heroina', 'Heroína'),
    ('metanfetaminas', 'Metanfetaminas'),
    ('inhalables', 'Inhalables (popper, pegante, etc.)'),
    ('alucinogenos', 'LSD y otros alucinógenos'),
    ('ketamina', 'Ketamina'),
    ('ghb', 'GHB'),
    ('tranquilizantes', 'Medicamentos tranquilizantes (uso sin prescripción)'),
    ('estimulantes_opioides', 'Medicamentos estimulantes/opioides (uso sin prescripción)'),
]

FRECUENCIAS_SPA = [
    ('diario', 'Diario'),
    ('semanal', 'Semanal'),
    ('quincenal', 'Quincenal'),
    ('mensual', 'Mensual'),
    ('ocasional', 'Ocasional'),
]
FRECUENCIAS_SPA_VALIDAS = {codigo for codigo, _ in FRECUENCIAS_SPA}

RIESGO_SUICIDA_TIPOS = [
    ('ideacion_suicida', 'Ideación suicida'),
    ('autolesion', 'Autolesión'),
    ('tentativa_intento', 'Tentativa/intento de suicidio'),
    ('tristeza_profunda', 'Periodos de tristeza profunda'),
]
RIESGO_SUICIDA_TIPOS_VALIDOS = {codigo for codigo, _ in RIESGO_SUICIDA_TIPOS}

# Solo aplica cuando se marca "Periodos de tristeza profunda": hace cuánto
# tiempo se viene manifestando.
DURACION_TRISTEZA_PROFUNDA = [
    ('menos_2_semanas', 'Menos de 2 semanas'),
    ('2_a_4_semanas', '2 a 4 semanas'),
    ('1_a_3_meses', '1 a 3 meses'),
    ('3_a_6_meses', '3 a 6 meses'),
    ('mas_6_meses', 'Más de 6 meses'),
]
DURACION_TRISTEZA_PROFUNDA_VALIDAS = {codigo for codigo, _ in DURACION_TRISTEZA_PROFUNDA}

HABITOS = [
    ('sueno', 'Hábitos de sueño'),
    ('alimentacion', 'Hábitos de alimentación'),
]


# CIE-10 capítulo V "Trastornos mentales y del comportamiento" = F00-F99.
# CIE-11 capítulo 06 "Mental, behavioural or neurodevelopmental disorders" —
# viene directo del campo "capitulo" (ChapterNo='06') que trae el listado
# oficial OMS (SimpleTabulation-ICD-11-MMS-es), más confiable que adivinar
# por prefijo de código. Con esto separamos cada catálogo en física/mental
# para que el selector de cada antecedente solo ofrezca los códigos de su
# propia área.
def _es_mental_cie10(entry):
    return entry['codigo'].startswith('F')


def _es_mental_cie11(entry):
    return entry.get('capitulo') == '06'


def _dividir_por_area(catalogo, es_mental):
    fisica = [c for c in catalogo if c['codigo'] == 'OTRO' or not es_mental(c)]
    mental = [c for c in catalogo if c['codigo'] == 'OTRO' or es_mental(c)]
    return fisica, mental


# Filtro "suave" por subsección: solo para las que tienen un rango CIE-10/11
# oficial limpio y sin ambigüedad clínica. El resto (Psicológicos,
# Psiquiátricos, Riesgo Suicida, Tóxico/Alérgicos, Del desarrollo, Otros) no
# tiene un bloque oficial que las distinga entre sí, así que se quedan con
# la lista completa física/mental hasta que el Colegio de Psicología defina
# su propio rango. La lista completa de la subsección siempre sigue
# disponible desde la plantilla (botón "buscar en todos los códigos").
FILTROS_SUBSECCION = {
    'diabetes': {
        'area': 'fisica',
        'cie10': lambda c: c.get('categoria_codigo') and 'E10' <= c['categoria_codigo'] <= 'E14',
        'cie11': lambda c: c['codigo'].startswith('5A1'),
    },
    'cancer_tumores': {
        'area': 'fisica',
        'cie10': lambda c: c.get('categoria_codigo') and 'C00' <= c['categoria_codigo'] <= 'D48',
        'cie11': lambda c: c.get('capitulo') == '02',
    },
    'cardiovasculares': {
        'area': 'fisica',
        'cie10': lambda c: c.get('categoria_codigo') and 'I00' <= c['categoria_codigo'] <= 'I99',
        'cie11': lambda c: c.get('capitulo') == '11',
    },
    'sensoriales': {
        'area': 'fisica',
        'cie10': lambda c: c.get('categoria_codigo') and 'H00' <= c['categoria_codigo'] <= 'H95',
        'cie11': lambda c: c.get('capitulo') in ('09', '10'),
    },
    'neurologicos': {
        'area': 'fisica',
        'cie10': lambda c: c.get('categoria_codigo') and 'G00' <= c['categoria_codigo'] <= 'G99',
        'cie11': lambda c: c.get('capitulo') == '08',
    },
    'adicciones': {
        'area': 'mental',
        'cie10': lambda c: c.get('categoria_codigo') and 'F10' <= c['categoria_codigo'] <= 'F19',
        'cie11': lambda c: c['codigo'][:3] in ('6C4', '6C5', '6C6'),
    },
    'discapacidad_intelectual': {
        'area': 'mental',
        'cie10': lambda c: c.get('categoria_codigo') and 'F70' <= c['categoria_codigo'] <= 'F79',
        'cie11': lambda c: c['codigo'].startswith('6A00'),
    },
}


def cargar_catalogos_clinicos(catalogos_dir):
    cie10 = cargar_catalogo(catalogos_dir, 'cie10')
    cie11 = cargar_catalogo(catalogos_dir, 'cie11')
    cie10_fisica, cie10_mental = _dividir_por_area(cie10, _es_mental_cie10)
    cie11_fisica, cie11_mental = _dividir_por_area(cie11, _es_mental_cie11)

    catalogos = {
        'cie10': cie10,
        'cie11': cie11,
        'cie10_fisica': cie10_fisica,
        'cie10_mental': cie10_mental,
        'cie11_fisica': cie11_fisica,
        'cie11_mental': cie11_mental,
        'mipresinn': cargar_catalogo(catalogos_dir, 'mipresinn'),
    }

    base_por_area = {
        'fisica': {'cie10': cie10_fisica, 'cie11': cie11_fisica},
        'mental': {'cie10': cie10_mental, 'cie11': cie11_mental},
    }
    for subseccion, filtro in FILTROS_SUBSECCION.items():
        base = base_por_area[filtro['area']]
        catalogos[f'cie10_prioritaria_{subseccion}'] = [
            c for c in base['cie10'] if c['codigo'] == 'OTRO' or filtro['cie10'](c)
        ]
        catalogos[f'cie11_prioritaria_{subseccion}'] = [
            c for c in base['cie11'] if c['codigo'] == 'OTRO' or filtro['cie11'](c)
        ]

    return catalogos


def _resolver_por_codigo(catalogo, codigo):
    for c in catalogo:
        if c['codigo'] == codigo:
            return c['descripcion']
    return None


PARENTESCOS_VALIDOS = {codigo for codigo, _ in PARENTESCO_OPCIONES}
LINEAS_FAMILIARES_VALIDAS = {'materna', 'paterna'}


def _extraer_chips_cie(form, campo_json, catalogo):
    """Parsea el JSON de códigos agregados a una subsección (uno por chip:
    código + parentescos marcados + línea materna/paterna) desde un campo
    oculto, revalidando cada código contra el catálogo real en vez de
    confiar en lo que mandó el navegador. Devuelve una lista de {codigo,
    display, parentesco, linea}."""
    bruto = (form.get(campo_json, '') or '').strip()
    if not bruto:
        return []
    try:
        items = json.loads(bruto)
    except (ValueError, TypeError):
        return []

    resultado = []
    for item in items:
        if not isinstance(item, dict):
            continue
        codigo = (item.get('codigo') or '').strip()
        if not codigo:
            continue
        display = _resolver_por_codigo(catalogo, codigo)
        if display is None:
            continue  # código no reconocido en el catálogo actual: se ignora
        parentesco = [p for p in item.get('parentesco', []) if p in PARENTESCOS_VALIDOS]
        linea = item.get('linea') if item.get('linea') in LINEAS_FAMILIARES_VALIDAS else None
        resultado.append({'codigo': codigo, 'display': display, 'parentesco': parentesco, 'linea': linea})
    return resultado


def _extraer_subseccion(form, prefijo, area, catalogos_clinicos):
    """Lee una subsección completa (checkbox + observación compartida +
    chips CIE-10/CIE-11 agregados). Devuelve None si el checkbox no está
    marcado, o si está marcado pero no se diligenció nada útil.

    Devuelve {'texto_libre': str, 'diagnosticos': [...]}, donde cada
    diagnóstico trae como máximo uno de codigo_cie10/codigo_cie11 (las
    listas son independientes, no se acoplan 1 a 1) y su propio parentesco
    (solo relevante para familiares; queda vacío para personales)."""
    if not form.get(f'{prefijo}_check'):
        return None

    texto_libre = (form.get(f'{prefijo}_texto', '') or '').strip()
    chips10 = _extraer_chips_cie(form, f'{prefijo}_cie10_json', catalogos_clinicos[f'cie10_{area}'])
    chips11 = _extraer_chips_cie(form, f'{prefijo}_cie11_json', catalogos_clinicos[f'cie11_{area}'])

    diagnosticos = [
        {'codigo_cie10': c['codigo'], 'cie10_display': c['display'], 'codigo_cie11': None, 'cie11_display': None, 'parentesco': c['parentesco'], 'linea': c['linea']}
        for c in chips10
    ] + [
        {'codigo_cie10': None, 'cie10_display': None, 'codigo_cie11': c['codigo'], 'cie11_display': c['display'], 'parentesco': c['parentesco'], 'linea': c['linea']}
        for c in chips11
    ]

    if not diagnosticos and not texto_libre:
        return None

    if not diagnosticos:
        # Solo hay observación, sin ningún código CIE agregado. Para
        # Familiares esto no se podrá guardar (FamilyMemberHistory exige un
        # parentesco, y aquí no hay ninguno marcado porque los checkboxes de
        # parentesco solo aparecen junto a un código agregado) — se descarta
        # más adelante al repartir por parentesco, sin generar error.
        diagnosticos = [{'codigo_cie10': None, 'cie10_display': None, 'codigo_cie11': None, 'cie11_display': None, 'parentesco': [], 'linea': None}]

    return {'texto_libre': texto_libre, 'diagnosticos': diagnosticos}


def _recorrer_subsecciones(seccion):
    for area, subsecciones in SUBSECCIONES_POR_AREA.items():
        for subseccion, _ in subsecciones:
            yield area, subseccion, f'{seccion}_{area}_{subseccion}'


def extraer_datos_antecedentes(form, catalogos_clinicos):
    """Extrae y estructura los datos del formulario de Antecedentes, listos
    para AntecedentesService.guardar_antecedentes(patient_id, data)."""

    # --- Personales: una entrada por cada código CIE agregado ---
    personales = []
    for area, subseccion, prefijo in _recorrer_subsecciones('personales'):
        resultado = _extraer_subseccion(form, prefijo, area, catalogos_clinicos)
        if not resultado:
            continue
        for dx in resultado['diagnosticos']:
            personales.append({
                'subseccion': subseccion, 'area': area, 'texto_libre': resultado['texto_libre'],
                'codigo_cie10': dx['codigo_cie10'], 'cie10_display': dx['cie10_display'],
                'codigo_cie11': dx['codigo_cie11'], 'cie11_display': dx['cie11_display'],
            })

    # --- Familiares: iguales subsecciones, repartidas por parentesco ---
    familiares = {codigo: [] for codigo, _ in PARENTESCO_OPCIONES}
    for area, subseccion, prefijo in _recorrer_subsecciones('familiares'):
        resultado = _extraer_subseccion(form, prefijo, area, catalogos_clinicos)
        if not resultado:
            continue
        for dx in resultado['diagnosticos']:
            entrada = {
                'subseccion': subseccion, 'area': area, 'texto_libre': resultado['texto_libre'],
                'codigo_cie10': dx['codigo_cie10'], 'cie10_display': dx['cie10_display'],
                'codigo_cie11': dx['codigo_cie11'], 'cie11_display': dx['cie11_display'],
                'linea': dx['linea'],
            }
            for parentesco in dx['parentesco']:
                familiares[parentesco].append(entrada)

    # --- Hábitos: "Con dificultades"/"Sin dificultades" + texto opcional ---
    habitos = []
    for tipo, _ in HABITOS:
        con = bool(form.get(f'habito_{tipo}_con'))
        sin = bool(form.get(f'habito_{tipo}_sin'))
        if not con and not sin:
            continue
        estado = 'con_dificultades' if con else 'sin_dificultades'
        texto = (form.get(f'habito_{tipo}_texto', '') or '').strip()
        habitos.append({'tipo': tipo, 'estado': estado, 'texto_libre': texto or None})

    # --- Farmacológicos: obligatorio marcar Sí/No; si es Sí, principios
    # activos elegidos (chips) + detalle ---
    farmacologicos = []
    if form.get('farmacologicos_si'):
        codigos_farm = form.getlist('farmacologico_codigo[]')
        displays_farm = form.getlist('farmacologico_display[]')
        detalle_farm = (form.get('farmacologicos_detalle', '') or '').strip()
        farmacologicos = [
            {'codigo_mipresinn': cod, 'principio_activo': disp, 'detalle': detalle_farm}
            for cod, disp in zip(codigos_farm, displays_farm) if cod and disp
        ]

    # --- SPA: checkbox por sustancia + checklist de frecuencia + detalle ---
    spa = []
    for clave, display in SPA_SUSTANCIAS:
        if form.get(f'spa_{clave}_check'):
            detalle = (form.get(f'spa_{clave}_detalle', '') or '').strip()
            frecuencias = [f for f in form.getlist(f'spa_{clave}_frecuencia') if f in FRECUENCIAS_SPA_VALIDAS]
            spa.append({'sustancia_codigo': clave, 'sustancia_display': display, 'detalle': detalle, 'frecuencias': frecuencias})

    # --- Riesgo suicida: checklist + texto libre + duración (solo si se
    # marcó "Periodos de tristeza profunda") ---
    riesgo_suicida_tipos = []
    riesgo_suicida_texto = None
    riesgo_suicida_tristeza_duracion = None
    if form.get('riesgo_suicida_check'):
        riesgo_suicida_tipos = [t for t in form.getlist('riesgo_suicida_tipo') if t in RIESGO_SUICIDA_TIPOS_VALIDOS]
        riesgo_suicida_texto = (form.get('riesgo_suicida_texto', '') or '').strip()
        if 'tristeza_profunda' in riesgo_suicida_tipos:
            duracion = form.get('riesgo_suicida_tristeza_duracion', '')
            riesgo_suicida_tristeza_duracion = duracion if duracion in DURACION_TRISTEZA_PROFUNDA_VALIDAS else None

    return {
        'personales': personales,
        'familiares': familiares,
        'habitos': habitos,
        'farmacologicos': farmacologicos,
        'spa': spa,
        'riesgo_suicida_tipos': riesgo_suicida_tipos,
        'riesgo_suicida_texto': riesgo_suicida_texto,
        'riesgo_suicida_tristeza_duracion': riesgo_suicida_tristeza_duracion,
    }
