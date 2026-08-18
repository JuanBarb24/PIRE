# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE ANAMNESIS (Psicología)
# -----------------------------------------------------------------------------
# 4 subsecciones, cada campo es un cuadro de texto libre y opcional (si
# queda vacío, simplemente no se guarda nada para ese campo).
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
    """Devuelve la lista de campos con texto no vacío: [{codigo, display,
    texto}, ...]. Todos los campos son opcionales."""
    resultado = []
    for codigo, display in TODOS_LOS_CAMPOS:
        texto = (form.get(codigo, '') or '').strip()
        if texto:
            resultado.append({'codigo': codigo, 'display': display, 'texto': texto})
    return resultado
