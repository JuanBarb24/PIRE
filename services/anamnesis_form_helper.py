# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE ANAMNESIS (Psicología)
# -----------------------------------------------------------------------------
# 4 subsecciones. Todos los campos son obligatorios (puede ser con un solo
# carácter, p. ej. un punto, si el profesional considera que no hay nada
# más que agregar o que el paciente decidió no responder), excepto las
# preguntas complementarias, que son opcionales.
# =============================================================================

ANAMNESIS_PSICOLOGICA_CAMPO = ('anamnesis_psicologica', 'Anamnesis psicológica')
MOTIVO_CONSULTA_CAMPO = ('motivo_consulta', 'Motivo de consulta')

AREA_AJUSTE_CAMPOS = [
    ('area_familiar', 'Área familiar (relación con ellos)'),
    ('area_laboral', 'Área laboral/económica/escolar'),
    ('area_intrapersonal', 'Área intrapersonal'),
    ('area_pareja_sexual', 'Área de pareja/sexual (relación con pareja)'),
    ('area_espiritual', 'Área espiritual'),
    ('area_social', 'Área social'),
    ('habitos_vida', 'Hábitos de vida'),
    ('proyectos_expectativas', 'Proyectos y expectativas de vida'),
    ('observaciones_ajuste', 'Observaciones'),
]

PREGUNTAS_COMPLEMENTARIAS_CAMPOS = [
    ('dificultades_momento', 'Dificultades presentadas en el momento'),
    ('tiempo_dificultades', '¿Hace cuánto tiempo empezaron las dificultades?'),
    ('afectacion_vida', '¿Cómo han afectado su vida esas dificultades?'),
    ('intentos_superar', '¿Qué ha intentado hacer para superar esas dificultades?'),
    ('razones_ayuda', 'Razones que le llevaron a buscar ayuda actualmente'),
    ('expectativa_proceso', '¿Qué espera obtener del proceso terapéutico?'),
    ('dificultades_relacionarse', '¿Ha tenido dificultades para relacionarse con las personas?'),
    ('dificultades_hablar_publico', '¿Presenta dificultades para hablar en público?'),
]

TODOS_LOS_CAMPOS = [ANAMNESIS_PSICOLOGICA_CAMPO, MOTIVO_CONSULTA_CAMPO] + AREA_AJUSTE_CAMPOS + PREGUNTAS_COMPLEMENTARIAS_CAMPOS


def extraer_datos_anamnesis(form):
    """Valida y extrae los campos de Anamnesis. Devuelve (resultado,
    errores) — mismo contrato que extraer_datos_formulario() en
    patient_form_helper.py: si `errores` no está vacío, `resultado` es
    None y el formulario debe volver a mostrarse con esos mensajes. Todos
    los campos son obligatorios (puede ser con un solo carácter), excepto
    las preguntas complementarias, que son opcionales y se omiten del
    resultado si quedan en blanco."""
    campos_opcionales = {codigo for codigo, _ in PREGUNTAS_COMPLEMENTARIAS_CAMPOS}
    resultado = []
    errores = []
    for codigo, display in TODOS_LOS_CAMPOS:
        texto = (form.get(codigo, '') or '').strip()
        if not texto:
            if codigo not in campos_opcionales:
                errores.append(f'Debe diligenciar: "{display}" (puede ser un solo carácter, ej. un punto, si no aplica).')
            continue
        resultado.append({'codigo': codigo, 'display': display, 'texto': texto})

    if errores:
        return None, errores
    return resultado, []
