# =============================================================================
# EXTRACCIÓN DEL FORMULARIO "ANÁLISIS Y OBSERVACIONES DEL PROFESIONAL QUE
# INTERVIENE" (Psicología)
# -----------------------------------------------------------------------------
# 7 campos de texto libre, cada uno independiente. Todos son obligatorios
# (puede ser con un solo carácter).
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
    """Valida y extrae los 7 campos. Devuelve (resultado, errores) —
    mismo contrato que extraer_datos_formulario(). Todos los campos son
    obligatorios (puede ser con un solo carácter)."""
    resultado = []
    errores = []
    for codigo, display in CAMPOS:
        texto = (form.get(codigo, '') or '').strip()
        if not texto:
            errores.append(f'Debe diligenciar: "{display}" (puede ser un solo carácter, ej. un punto, si no aplica).')
            continue
        resultado.append({'codigo': codigo, 'display': display, 'texto': texto})

    if errores:
        return None, errores
    return resultado, []
