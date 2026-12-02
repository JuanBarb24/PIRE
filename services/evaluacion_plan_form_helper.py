# =============================================================================
# EXTRACCIÓN DEL FORMULARIO "EVALUACIÓN Y PLAN TERAPÉUTICO" (Psicología)
# -----------------------------------------------------------------------------
# 3 partes: 10.1 Evaluación psicológica (texto libre), 10.2 Tipo de
# tratamiento (checklist de selección múltiple, no excluyente — un
# consultante puede recibir varios tipos de tratamiento a la vez) y
# 10.3 Plan de intervención propuesto (texto libre).
# =============================================================================

TIPOS_TRATAMIENTO = [
    ('terapia_pareja', 'Terapia de pareja'),
    ('terapia_familia', 'Terapia de familia'),
    ('manejo_especifico', 'Manejo específico de la problemática'),
    ('proyecto_vida', 'Proyecto de vida'),
    ('terapia_individual', 'Terapia individual'),
    ('orientacion_vocacional', 'Orientación vocacional y profesional'),
    ('terapia_grupo', 'Terapia de grupo'),
    ('asesoria_academica', 'Asesoría académica'),
]


def extraer_datos_evaluacion_plan(form):
    """Valida y extrae Evaluación y plan terapéutico. Devuelve (data,
    errores) — mismo contrato que extraer_datos_formulario(). Evaluación
    psicológica y Plan de intervención son obligatorios (puede ser con un
    solo carácter); Tipo de tratamiento exige al menos una opción
    marcada."""
    evaluacion_psicologica = (form.get('evaluacion_psicologica', '') or '').strip() or None
    plan_intervencion = (form.get('plan_intervencion', '') or '').strip() or None

    tipos_tratamiento = []
    for codigo, display in TIPOS_TRATAMIENTO:
        if form.get(codigo):
            tipos_tratamiento.append({'codigo': codigo, 'display': display})

    errores = []
    if not evaluacion_psicologica:
        errores.append('Debe diligenciar: "Evaluación psicológica" (puede ser un solo carácter, ej. un punto, si no aplica).')
    if not tipos_tratamiento:
        errores.append('Debe seleccionar al menos una opción en "Tipo de tratamiento".')
    if not plan_intervencion:
        errores.append('Debe diligenciar: "Plan de intervención propuesto" (puede ser un solo carácter, ej. un punto, si no aplica).')

    if errores:
        return None, errores

    return {
        'evaluacion_psicologica': evaluacion_psicologica,
        'tipos_tratamiento': tipos_tratamiento,
        'plan_intervencion': plan_intervencion,
    }, []
