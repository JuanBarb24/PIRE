# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE EXAMEN MENTAL (Psicología)
# -----------------------------------------------------------------------------
# 13 subsecciones (la 8 trae dos checklists: tipo de curso y tipo de
# contenido del pensamiento). Cada subsección es un checklist de una sola
# opción (comportamiento tipo radio, implementado con checkboxes
# mutuamente excluyentes en el frontend); algunas opciones despliegan su
# propio cuadro de texto, y algunas subsecciones tienen además un cuadro de
# observaciones siempre visible.
# =============================================================================

SECCIONES = [
    {
        'codigo': 'aspecto_fisico', 'titulo': '1. Aspecto físico', 'display': 'Aspecto físico',
        'opciones': [('adecuado', 'Adecuado'), ('no_adecuado', 'No adecuado')],
        'opciones_con_texto': [], 'texto_siempre': True,
    },
    {
        'codigo': 'actitud_consultante', 'titulo': '2. Actitud del consultante', 'display': 'Actitud del consultante',
        'opciones': [('adecuado', 'Adecuado'), ('no_adecuado', 'No adecuado')],
        'opciones_con_texto': [], 'texto_siempre': True,
    },
    {
        'codigo': 'estado_consciencia', 'titulo': '3. Estado de consciencia', 'display': 'Estado de consciencia',
        'opciones': [
            ('alerta', 'Alerta'), ('hiperalerta', 'Hiperalerta'), ('obnubilado', 'Obnubilado'),
            ('somnoliento', 'Somnoliento'), ('letargia', 'Letargia'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['otro'], 'texto_siempre': False,
    },
    {
        'codigo': 'lenguaje_habla', 'titulo': '4. Lenguaje y habla', 'display': 'Lenguaje y habla',
        'opciones': [
            ('organizado_coherente', 'Organizado y coherente'), ('bradilalia', 'Bradilalia'),
            ('logorrea', 'Logorrea'), ('mutismo', 'Mutismo'), ('disartria', 'Disartria'),
            ('desorganizado', 'Desorganizado'), ('taquilalia', 'Taquilalia'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['otro'], 'texto_siempre': False,
    },
    {
        'codigo': 'orientacion', 'titulo': '5. Orientación', 'display': 'Orientación',
        'opciones': [('orientado', 'Orientado en tiempo y espacio'), ('desorientado', 'Desorientado en tiempo y espacio')],
        'opciones_con_texto': [], 'texto_siempre': True,
    },
    {
        'codigo': 'memoria', 'titulo': '6. Memoria', 'display': 'Memoria',
        'opciones': [
            ('adecuada', 'Adecuada'), ('hipomemoria', 'Hipomemoria'), ('amnesia', 'Amnesia'),
            ('confabulacion', 'Confabulación'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['otro'], 'texto_siempre': False,
    },
    {
        'codigo': 'atencion', 'titulo': '7. Atención', 'display': 'Atención',
        'opciones': [
            ('adecuada', 'Adecuada'), ('hiperprosexico', 'Hiperprosexico'), ('hipoprosexico', 'Hipoprosexico'),
            ('disperso', 'Disperso'), ('fatigable', 'Fatigable'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['otro'], 'texto_siempre': False,
    },
    {
        'codigo': 'sensopercepcion', 'titulo': '9. Sensopercepción', 'display': 'Sensopercepción',
        'opciones': [
            ('sin_patologia', 'Sin limitación'), ('patologias_sensoriales', 'Limitaciones sensoriales'),
            ('alucinaciones', 'Presenta alucinaciones'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['patologias_sensoriales', 'alucinaciones', 'otro'],
        'placeholders': {'patologias_sensoriales': 'Tipo de limitación sensorial', 'alucinaciones': 'Tipo de alucinación', 'otro': '¿Cuál?'},
        'texto_siempre': False,
    },
    {
        'codigo': 'afectividad', 'titulo': '10. Afectividad', 'display': 'Afectividad',
        'opciones': [
            ('estable', 'Estable'), ('inestable', 'Inestable'), ('triste', 'Triste'), ('euforico', 'Eufórico'),
            ('irritable', 'Irritable'), ('tranquilo', 'Tranquilo'), ('ira', 'Ira'), ('angustia', 'Angustia'),
            ('anhedonia', 'Anhedonia'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['otro'], 'texto_siempre': False, 'observaciones_extra': True,
    },
    {
        'codigo': 'psicomotricidad', 'titulo': '11. Psicomotricidad', 'display': 'Psicomotricidad',
        'opciones': [
            ('sin_alteraciones', 'Sin alteraciones'), ('hiperactividad', 'Hiperactividad'), ('hiperbulia', 'Hiperbulia'),
            ('agitacion_psicomotriz', 'Agitación psicomotriz'), ('hipoactividad', 'Hipoactividad'),
            ('hipobulia', 'Hipobulia'), ('estereotipias', 'Estereotipias'), ('manerismo', 'Manerismo'),
            ('temblor', 'Temblor'), ('otro', 'Otro'),
        ],
        'opciones_con_texto': ['otro'], 'texto_siempre': False,
    },
    {
        'codigo': 'introspeccion', 'titulo': '12. Introspección', 'display': 'Introspección',
        'opciones': [('adecuada', 'Adecuada'), ('regular', 'Regular'), ('poca_nula', 'Poca o nula'), ('otro', 'Otro')],
        'opciones_con_texto': ['otro'], 'texto_siempre': False, 'observaciones_extra': True,
    },
]

# Sección 8, con dos checklists independientes bajo un mismo encabezado.
CURSO_PENSAMIENTO = {
    'codigo': 'curso_pensamiento', 'titulo': 'Tipo de curso de pensamiento', 'display': 'Tipo de curso de pensamiento',
    'opciones': [
        ('normal', 'Normal'), ('disgregado', 'Disgregado'), ('bloqueo', 'Bloqueo de pensamiento'),
        ('prolijo', 'Prolijo'), ('incoherente', 'Incoherente'), ('otro', 'Otro'),
    ],
    'opciones_con_texto': ['otro'], 'texto_siempre': False,
}
CONTENIDO_PENSAMIENTO = {
    'codigo': 'contenido_pensamiento', 'titulo': 'Tipo de contenido de pensamiento', 'display': 'Tipo de contenido de pensamiento',
    'opciones': [('normal', 'Normal'), ('obsesivo', 'Obsesivo'), ('delirante', 'Delirante'), ('otro', 'Otro')],
    'opciones_con_texto': ['otro'], 'texto_siempre': False,
}

SECCIONES_PENSAMIENTO = [CURSO_PENSAMIENTO, CONTENIDO_PENSAMIENTO]


def _extraer_seccion(form, seccion):
    codigo = seccion['codigo']
    opciones_validas = {c for c, _ in seccion['opciones']}
    display_por_codigo = dict(seccion['opciones'])

    opcion_elegida = form.get(codigo, '')
    if opcion_elegida not in opciones_validas:
        opcion_elegida = None

    notas = []
    if opcion_elegida and opcion_elegida in seccion.get('opciones_con_texto', []):
        texto_opcion = (form.get(f'{codigo}_texto_{opcion_elegida}', '') or '').strip()
        if texto_opcion:
            notas.append(texto_opcion)
    if seccion.get('texto_siempre'):
        texto_siempre = (form.get(f'{codigo}_texto', '') or '').strip()
        if texto_siempre:
            notas.append(texto_siempre)
    if seccion.get('observaciones_extra'):
        obs = (form.get(f'{codigo}_observaciones', '') or '').strip()
        if obs:
            notas.append(obs)

    if not opcion_elegida and not notas:
        return None

    return {
        'seccion_codigo': codigo,
        'seccion_display': seccion['display'],
        'opcion_codigo': opcion_elegida,
        'opcion_display': display_por_codigo.get(opcion_elegida),
        'notas': notas,
    }


def extraer_datos_examen_mental(form):
    resultado = []
    for seccion in SECCIONES + SECCIONES_PENSAMIENTO:
        entrada = _extraer_seccion(form, seccion)
        if entrada:
            resultado.append(entrada)

    # 13. Observación de comportamiento (verbal/no-verbal): solo texto libre
    texto_comportamiento = (form.get('observacion_comportamiento', '') or '').strip()
    if texto_comportamiento:
        resultado.append({
            'seccion_codigo': 'observacion_comportamiento',
            'seccion_display': 'Observación de comportamiento (verbal/no-verbal)',
            'opcion_codigo': None, 'opcion_display': None,
            'notas': [texto_comportamiento],
        })

    return resultado
