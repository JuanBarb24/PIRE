# =============================================================================
# EXTRACCIÓN DEL FORMULARIO "ACUDE A SERVICIO" (Psicología)
# =============================================================================

TIPO_PACIENTE_OPCIONES = [
    ('particular', 'Particular'),
    ('remision', 'Remisión'),
    ('convenio', 'Convenio'),
    ('otro', 'Otro'),
]
TIPO_PACIENTE_VALIDOS = {codigo for codigo, _ in TIPO_PACIENTE_OPCIONES}


def extraer_datos_acude_servicio(form):
    """Devuelve {'tipo_paciente', 'quien_remite', 'otro_texto'} o None si no
    se marcó ningún tipo de paciente."""
    tipo_paciente = form.get('tipo_paciente', '')
    if tipo_paciente not in TIPO_PACIENTE_VALIDOS:
        return None

    quien_remite = None
    if tipo_paciente == 'remision':
        quien_remite = (form.get('quien_remite', '') or '').strip() or None

    otro_texto = None
    if tipo_paciente == 'otro':
        otro_texto = (form.get('otro_tipo_texto', '') or '').strip() or None

    return {'tipo_paciente': tipo_paciente, 'quien_remite': quien_remite, 'otro_texto': otro_texto}
