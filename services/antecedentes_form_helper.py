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
    ('otros', 'Otra sustancia'),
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

# Hábitos de actividad física: a diferencia de sueño/alimentación, no usa
# el patrón "con dificultades/sin dificultades" — solo pide la frecuencia
# como texto libre, y es opcional (pedido explícito de Psicología).
HABITO_ACTIVIDAD_FISICA = ('actividad_fisica', 'Hábitos de actividad física')

# Catálogo oficial de la Guía RDA de MinSalud — CodeSystem "TipoAlergia"
# (https://fhir.minsalud.gov.co/rda/CodeSystem/TipoAlergia), 6 categorías
# fijas. No es un catálogo de alérgenos específicos (a diferencia de CIE-10/
# CIE-11): cada entrada agregada lleva esta categoría + el nombre concreto
# del alérgeno como texto libre (ver AllergyIntoleranceStatementRDA en
# services/fhir_antecedentes_builder.py).
TIPOS_ALERGIA = [
    ('01', 'Medicamento'),
    ('02', 'Alimento'),
    ('03', 'Sustancia del ambiente'),
    ('04', 'Sustancia que entra en contacto con la piel'),
    ('05', 'Picadura de insectos'),
    ('06', 'Otra'),
]
TIPOS_ALERGIA_VALIDOS = {codigo for codigo, _ in TIPOS_ALERGIA}
TIPOS_ALERGIA_DISPLAY = dict(TIPOS_ALERGIA)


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


# CIE-10 capítulo XXI "Factores que influyen en el estado de salud y
# contacto con los servicios de salud" = Z00-Z99. CIE-11 capítulo 24
# (equivalente) = QA00-QF4Z, identificado igual que el resto por
# "capitulo" (ChapterNo='24'). No son trastornos mentales en sí, pero
# cubren muchos factores psicosociales (relación de pareja, entorno
# laboral, antecedentes familiares de trastornos mentales, duelo, etc.)
# muy relevantes para los antecedentes mentales — pedido explícito de
# Psicología de ampliar ahí la lista desplegable, sin tocar el Eje V de
# Impresión Diagnóstica (que sigue restringido solo a F00-F99/6A00-6E8Z).
def _es_factor_salud_cie10(entry):
    return entry['codigo'].startswith('Z')


def _es_factor_salud_cie11(entry):
    return entry.get('capitulo') == '24'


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

    # Ampliado = mental + factores que influyen en el estado de salud
    # (Z00-Z99 / QA00-QF4Z) — solo para los selectores de Antecedentes
    # (personales/familiares mentales). cie10_mental/cie11_mental se
    # dejan intactos para quien los use con el alcance original
    # (Impresión Diagnóstica, Eje V de OPD-2).
    cie10_factores_salud = [c for c in cie10 if _es_factor_salud_cie10(c)]
    cie11_factores_salud = [c for c in cie11 if _es_factor_salud_cie11(c)]
    cie10_mental_ampliado = cie10_mental + cie10_factores_salud
    cie11_mental_ampliado = cie11_mental + cie11_factores_salud

    catalogos = {
        'cie10': cie10,
        'cie11': cie11,
        'cie10_fisica': cie10_fisica,
        'cie10_mental': cie10_mental,
        'cie11_fisica': cie11_fisica,
        'cie11_mental': cie11_mental,
        'cie10_mental_ampliado': cie10_mental_ampliado,
        'cie11_mental_ampliado': cie11_mental_ampliado,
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
    # El área mental valida contra la lista "ampliada" (mental + factores
    # que influyen en el estado de salud, Z00-Z99/QA00-QF4Z) — el usuario
    # puede haber elegido un código de cualquiera de las dos con el
    # toggle "buscar en todos los códigos" de la plantilla.
    catalogo_cie10_area = catalogos_clinicos['cie10_mental_ampliado'] if area == 'mental' else catalogos_clinicos['cie10_fisica']
    catalogo_cie11_area = catalogos_clinicos['cie11_mental_ampliado'] if area == 'mental' else catalogos_clinicos['cie11_fisica']
    chips10 = _extraer_chips_cie(form, f'{prefijo}_cie10_json', catalogo_cie10_area)
    chips11 = _extraer_chips_cie(form, f'{prefijo}_cie11_json', catalogo_cie11_area)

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


SECCION_ETIQUETAS = {'personales': 'Antecedentes personales', 'familiares': 'Antecedentes familiares'}
AREA_ETIQUETAS = {'fisica': 'físicos', 'mental': 'mentales'}

# Todas las preguntas de Sí/No (o equivalente) de Antecedentes — sin
# excepción, cada una exige una respuesta marcada; no se puede dejar sin
# contestar ninguna. (campo_si, campo_no, etiqueta para el mensaje de error).
GRUPOS_SI_NO_OBLIGATORIOS = [
    ('personales_fisica_gate_si', 'personales_fisica_gate_no', 'Antecedentes personales — ¿Tiene antecedentes físicos?'),
    ('personales_mental_gate_si', 'personales_mental_gate_no', 'Antecedentes personales — ¿Tiene antecedentes mentales?'),
    ('familiares_fisica_gate_si', 'familiares_fisica_gate_no', 'Antecedentes familiares — ¿Tiene antecedentes físicos?'),
    ('familiares_mental_gate_si', 'familiares_mental_gate_no', 'Antecedentes familiares — ¿Tiene antecedentes mentales?'),
    ('habito_sueno_con', 'habito_sueno_sin', 'Hábitos de sueño'),
    ('habito_alimentacion_con', 'habito_alimentacion_sin', 'Hábitos de alimentación'),
    ('farmacologicos_si', 'farmacologicos_no', 'Tratamientos farmacológicos'),
    ('alergicos_si', 'alergicos_no', 'Alergias, intolerancias o reacciones adversas'),
    ('spa_gate_si', 'spa_gate_no', '¿Ha consumido alguna sustancia psicoactiva?'),
    ('riesgo_suicida_check', 'riesgo_suicida_no', '¿Presenta riesgo suicida?'),
]


def _validar_gate_area(form, seccion, area):
    """El gate '¿Tiene antecedentes físicos/mentales?' (Sí/No) por sí solo
    no basta: si se marca 'Sí' hay que decir de qué tipo se trata, marcando
    al menos una subsección (Neurológicos, Cardiovasculares, etc.) — antes
    se podía dejar 'Sí' sin ninguna subsección marcada y el formulario lo
    guardaba igual, sin ningún antecedente concreto registrado."""
    if not form.get(f'{seccion}_{area}_gate_si'):
        return None
    subsecciones = SUBSECCIONES_POR_AREA[area]
    if any(form.get(f'{seccion}_{area}_{subseccion}_check') for subseccion, _ in subsecciones):
        return None
    return (
        f'En "{SECCION_ETIQUETAS[seccion]}", marcó que sí tiene antecedentes {AREA_ETIQUETAS[area]}: '
        f'debe seleccionar al menos un tipo (o marcar "No" si no aplica).'
    )


def extraer_datos_antecedentes(form, catalogos_clinicos):
    """Valida y extrae los datos del formulario de Antecedentes.

    Devuelve (data, errores). Si `errores` no está vacío, `data` es None y
    el formulario debe volver a mostrarse con esos mensajes — mismo
    contrato que extraer_datos_formulario() en patient_form_helper.py.
    """
    errores = []

    # Sin excepción: cada pregunta de Sí/No de esta sección exige una
    # respuesta marcada — antes se podían dejar todas sin contestar y el
    # formulario se guardaba igual, vacío.
    for campo_si, campo_no, etiqueta in GRUPOS_SI_NO_OBLIGATORIOS:
        if not form.get(campo_si) and not form.get(campo_no):
            errores.append(f'Debe seleccionar Sí o No en: "{etiqueta}".')

    for seccion in ('personales', 'familiares'):
        for area in ('fisica', 'mental'):
            error = _validar_gate_area(form, seccion, area)
            if error:
                errores.append(error)

    # Farmacológicos: si se marca "Sí", hay que agregar al menos un
    # principio activo — antes se podía marcar "Sí" y guardar la sección
    # sin ningún medicamento.
    if form.get('farmacologicos_si') and not form.getlist('farmacologico_codigo[]'):
        errores.append('Marcó que sí tiene tratamiento farmacológico: debe agregar al menos un principio activo (o marque "No" si no aplica).')

    # Alérgicos: si se marca "Sí", hay que agregar al menos un alérgeno —
    # mismo patrón que farmacológicos.
    if form.get('alergicos_si') and not form.getlist('alergia_tipo[]'):
        errores.append('Marcó que sí tiene alergias, intolerancias o reacciones adversas: debe agregar al menos una (o marque "No" si no aplica).')

    # SPA: cada sustancia marcada exige al menos una frecuencia — antes se
    # podía marcar una sustancia y dejar la frecuencia sin diligenciar.
    for clave, display in SPA_SUSTANCIAS:
        if form.get(f'spa_{clave}_check'):
            frecuencias = [f for f in form.getlist(f'spa_{clave}_frecuencia') if f in FRECUENCIAS_SPA_VALIDAS]
            if not frecuencias:
                errores.append(f'Marcó "{display}" en Consumo de sustancias psicoactivas: debe indicar al menos una frecuencia.')

    if errores:
        return None, errores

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

    # --- Hábitos de actividad física: sin estado, solo frecuencia libre ---
    frecuencia_actividad_fisica = (form.get('habito_actividad_fisica_frecuencia', '') or '').strip()
    if frecuencia_actividad_fisica:
        habitos.append({'tipo': HABITO_ACTIVIDAD_FISICA[0], 'estado': None, 'texto_libre': frecuencia_actividad_fisica})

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

    # --- Alérgicos: obligatorio marcar Sí/No; si es Sí, alérgenos agregados
    # (tipo del catálogo oficial TipoAlergia + nombre libre del alérgeno) ---
    alergias = []
    if form.get('alergicos_si'):
        tipos_alergia = form.getlist('alergia_tipo[]')
        nombres_alergia = form.getlist('alergia_nombre[]')
        alergias = [
            {'tipo_codigo': tipo, 'tipo_display': TIPOS_ALERGIA_DISPLAY[tipo], 'nombre_alergeno': nombre.strip()}
            for tipo, nombre in zip(tipos_alergia, nombres_alergia)
            if tipo in TIPOS_ALERGIA_VALIDOS and nombre.strip()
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
    riesgo_suicida_acciones_tomadas = None
    riesgo_suicida_ruta_activada = None
    if form.get('riesgo_suicida_check'):
        riesgo_suicida_tipos = [t for t in form.getlist('riesgo_suicida_tipo') if t in RIESGO_SUICIDA_TIPOS_VALIDOS]
        riesgo_suicida_texto = (form.get('riesgo_suicida_texto', '') or '').strip()
        if 'tristeza_profunda' in riesgo_suicida_tipos:
            duracion = form.get('riesgo_suicida_tristeza_duracion', '')
            riesgo_suicida_tristeza_duracion = duracion if duracion in DURACION_TRISTEZA_PROFUNDA_VALIDAS else None
        riesgo_suicida_acciones_tomadas = (form.get('riesgo_suicida_acciones_tomadas', '') or '').strip() or None
        riesgo_suicida_ruta_activada = (form.get('riesgo_suicida_ruta_activada', '') or '').strip() or None

    data = {
        'personales': personales,
        'familiares': familiares,
        'habitos': habitos,
        'farmacologicos': farmacologicos,
        'alergias': alergias,
        'spa': spa,
        'riesgo_suicida_tipos': riesgo_suicida_tipos,
        'riesgo_suicida_texto': riesgo_suicida_texto,
        'riesgo_suicida_tristeza_duracion': riesgo_suicida_tristeza_duracion,
        'riesgo_suicida_acciones_tomadas': riesgo_suicida_acciones_tomadas,
        'riesgo_suicida_ruta_activada': riesgo_suicida_ruta_activada,
    }
    return data, []
