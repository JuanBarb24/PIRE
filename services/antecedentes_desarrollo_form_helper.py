# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE ANTECEDENTES DEL DESARROLLO (Formato Niños)
# -----------------------------------------------------------------------------
# Subsección 3.1 del Formato Historia Clínica Niños, exclusiva del formato
# de menores. Cada campo tiene un tipo que determina cómo se diligencia en
# el formulario y cómo se combina en un solo texto para guardar (un
# Observation por campo, igual que el resto de Antecedentes del desarrollo):
#
#   'texto'    — un cuadro de texto libre (igual que Anamnesis).
#   'unica'    — checkboxes mutuamente excluyentes (una sola opción posible,
#                p.ej. Sí/No, Buena/Regular/Mala) + un cuadro de texto para
#                información adicional. Se guarda como "Opción — detalle".
#   'multiple' — checkboxes independientes (pueden marcarse varios a la vez,
#                p.ej. "Al nacer necesitó: Oxígeno, Incubadora") + un cuadro
#                de texto para información adicional. Se guarda como
#                "Opción 1, Opción 2 — detalle".
#   'hito'     — un hito de desarrollo puntual (p.ej. "Sostén cefálico"):
#                checkbox Sí/No + un campo de texto para la edad en que
#                sucedió (se escribe, no es una fecha). Se guarda como
#                "Sí — Edad: 3 meses" o "No".
#
# Todos los campos son opcionales — si no se diligencia nada para uno, no
# se guarda ningún Observation para ese campo.
# =============================================================================

CAMPOS_PRENATALES = [
    ('prenatal_embarazo_deseado', 'Embarazo deseado', 'unica', ['Sí', 'No']),
    ('prenatal_consumo_spa_madre', 'Consumo de SPA de la madre durante el embarazo', 'unica', ['Sí', 'No']),
    ('prenatal_patologias', 'Patologías presentes durante el embarazo de la madre', 'texto', None),
    ('prenatal_alimentacion', 'Alimentación durante el embarazo', 'unica', ['Buena', 'Regular', 'Mala']),
    ('prenatal_observaciones', 'Observaciones (antecedentes prenatales)', 'texto', None),
]

CAMPOS_PERINATALES = [
    ('perinatal_caracteristicas_parto', 'Características del parto', 'unica',
     ['Natural', 'Cesárea', 'Hospitalario', 'Domiciliario', 'Otro']),
    ('perinatal_semanas_gestacion', 'Semanas de gestación', 'unica',
     ['Pretérmino (menos de 38 semanas)', 'Término (38 semanas)', 'Postérmino (más de 42 semanas)']),
    ('perinatal_duracion_parto', 'Duración del parto', 'texto', None),
    ('perinatal_tipo_parto', 'Tipo de parto', 'multiple', ['Inducido', 'Espontáneo', 'Eutócico', 'Distócico']),
    ('perinatal_al_nacer_necesito', 'Al nacer necesitó', 'multiple',
     ['Maniobras de resucitación', 'Oxígeno', 'Incubadora', 'Canguro']),
    ('perinatal_al_nacer_presento', 'Al nacer presentó', 'multiple',
     ['Cianosis', 'Ictericia', 'Hipoxia', 'Aspiración de meconio']),
    ('perinatal_observaciones', 'Observaciones (antecedentes perinatales)', 'texto', None),
]

CAMPOS_POSTNATALES_GENERALES = [
    ('postnatal_tipo_alimentacion', 'Tipo de alimentación', 'unica', ['Materna', 'Artificial', 'Mixta']),
    ('postnatal_observaciones_alimentacion', 'Observaciones (tipo de alimentación)', 'texto', None),
    ('postnatal_condiciones_primer_anio', 'Condiciones del menor durante el primer año de vida', 'texto', None),
]

HITOS_MOTOR = [
    ('postnatal_motor_sosten_cefalico', 'Sostén cefálico'),
    ('postnatal_motor_sedestacion', 'Sedestación'),
    ('postnatal_motor_gateo', 'Gateo'),
    ('postnatal_motor_caminar', 'Caminar'),
    ('postnatal_motor_correr', 'Correr'),
]
CAMPO_OBSERVACIONES_HITOS_MOTOR = ('postnatal_hitos_motor_observaciones', 'Observaciones (hitos de desarrollo motor)', 'texto', None)

HITOS_LENGUAJE = [
    ('postnatal_lenguaje_balbuceo', 'Balbuceo'),
    ('postnatal_lenguaje_primeras_palabras', 'Primeras palabras'),
    ('postnatal_lenguaje_dos_tres_palabras', 'Unió dos/tres palabras'),
    ('postnatal_lenguaje_construccion_frases', 'Construcción de frases'),
]
CAMPO_OBSERVACIONES_HITOS_LENGUAJE = ('postnatal_hitos_lenguaje_observaciones', 'Observaciones (hitos de desarrollo de lenguaje)', 'texto', None)

CONTROL_ESFINTERES = [
    ('postnatal_esfinteres_diurno', 'Diurno'),
    ('postnatal_esfinteres_nocturno', 'Nocturno'),
    ('postnatal_esfinteres_vesical', 'Vesical'),
    ('postnatal_esfinteres_anal', 'Anal'),
]
CAMPO_OBSERVACIONES_ESFINTERES = ('postnatal_control_esfinteres_observaciones', 'Observaciones (control de esfínteres)', 'texto', None)

CAMPOS_HABILIDADES = [
    ('postnatal_habilidades_autosuficiente', 'Habilidades en la vida diaria — autosuficiente en', 'texto', None),
    ('postnatal_habilidades_deficiente', 'Habilidades en la vida diaria — deficiente en', 'texto', None),
]


def _hito_specs(pares):
    return [(codigo, etiqueta, 'hito', None) for codigo, etiqueta in pares]


TODOS_LOS_CAMPOS = (
    CAMPOS_PRENATALES + CAMPOS_PERINATALES + CAMPOS_POSTNATALES_GENERALES
    + _hito_specs(HITOS_MOTOR) + [CAMPO_OBSERVACIONES_HITOS_MOTOR]
    + _hito_specs(HITOS_LENGUAJE) + [CAMPO_OBSERVACIONES_HITOS_LENGUAJE]
    + _hito_specs(CONTROL_ESFINTERES) + [CAMPO_OBSERVACIONES_ESFINTERES]
    + CAMPOS_HABILIDADES
)


def _combinar_unica(form, codigo):
    seleccion = (form.get(codigo + '_opcion', '') or '').strip()
    detalle = (form.get(codigo + '_detalle', '') or '').strip()
    if seleccion and detalle:
        return f'{seleccion} — {detalle}'
    return seleccion or detalle


def _combinar_multiple(form, codigo):
    selecciones = [v for v in form.getlist(codigo + '_opcion') if v]
    detalle = (form.get(codigo + '_detalle', '') or '').strip()
    texto_opciones = ', '.join(selecciones)
    if texto_opciones and detalle:
        return f'{texto_opciones} — {detalle}'
    return texto_opciones or detalle


def _combinar_hito(form, codigo):
    if form.get(codigo + '_si'):
        edad = (form.get(codigo + '_edad', '') or '').strip()
        return f'Sí — Edad: {edad}' if edad else 'Sí'
    if form.get(codigo + '_no'):
        return 'No'
    return ''


def extraer_datos_antecedentes_desarrollo(form):
    """Devuelve la lista de campos con texto no vacío: [{codigo, display,
    texto}, ...]. Todos los campos son opcionales."""
    resultado = []
    for codigo, display, tipo, _opciones in TODOS_LOS_CAMPOS:
        if tipo == 'texto':
            texto = (form.get(codigo, '') or '').strip()
        elif tipo == 'unica':
            texto = _combinar_unica(form, codigo)
        elif tipo == 'multiple':
            texto = _combinar_multiple(form, codigo)
        else:  # 'hito'
            texto = _combinar_hito(form, codigo)

        if texto:
            resultado.append({'codigo': codigo, 'display': display, 'texto': texto})
    return resultado
