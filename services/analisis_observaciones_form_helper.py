# =============================================================================
# EXTRACCIÓN DEL FORMULARIO "ANÁLISIS Y OBSERVACIONES DEL PROFESIONAL QUE
# INTERVIENE" (Psicología)
# -----------------------------------------------------------------------------
# 7 campos de texto libre y opcionales, cada uno independiente (mismo patrón
# que Anamnesis e Indicadores Clínicos).
# =============================================================================

CAMPOS = [
    ('observaciones_generales', 'Observaciones generales'),
    ('hipotesis_diagnostica', 'Hipótesis diagnóstica'),
    ('factores_predisponentes', 'Factores predisponentes'),
    ('factores_precipitantes', 'Factores precipitantes'),
    ('factores_perpetuantes', 'Factores perpetuantes'),
    ('factores_protectores', 'Factores protectores'),
    ('factores_riesgo', 'Factores de riesgo'),
]


def extraer_datos_analisis_observaciones(form):
    """Devuelve la lista de campos con texto no vacío: [{codigo, display,
    texto}, ...]. Todos los campos son opcionales."""
    resultado = []
    for codigo, display in CAMPOS:
        texto = (form.get(codigo, '') or '').strip()
        if texto:
            resultado.append({'codigo': codigo, 'display': display, 'texto': texto})
    return resultado
