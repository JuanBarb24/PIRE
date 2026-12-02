# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE ANAMNESIS DEL MENOR (Formato Niños)
# -----------------------------------------------------------------------------
# Idéntico al de adultos (anamnesis_form_helper.py) en todo salvo el Área
# de ajuste: el documento institucional de menores no incluye el área "de
# pareja/sexual" (no aplica a un niño/adolescente en ese sentido). Se
# reutilizan sin cambios ANAMNESIS_PSICOLOGICA_CAMPO, MOTIVO_CONSULTA_CAMPO
# y PREGUNTAS_COMPLEMENTARIAS_CAMPOS del módulo de adultos — solo se
# redefine AREA_AJUSTE_CAMPOS sin ese campo.
# =============================================================================

from services.anamnesis_form_helper import (
    ANAMNESIS_PSICOLOGICA_CAMPO, MOTIVO_CONSULTA_CAMPO, PREGUNTAS_COMPLEMENTARIAS_CAMPOS,
)

AREA_AJUSTE_CAMPOS_MENOR = [
    ('area_familiar', 'Área familiar (relación con ellos)'),
    ('area_laboral', 'Área laboral/económica/escolar'),
    ('area_intrapersonal', 'Área intrapersonal'),
    ('area_espiritual', 'Área espiritual'),
    ('area_social', 'Área social'),
    ('habitos_vida', 'Hábitos de vida'),
    ('proyectos_expectativas', 'Proyectos y expectativas de vida'),
    ('observaciones_ajuste', 'Observaciones'),
]

TODOS_LOS_CAMPOS_MENOR = (
    [ANAMNESIS_PSICOLOGICA_CAMPO, MOTIVO_CONSULTA_CAMPO] + AREA_AJUSTE_CAMPOS_MENOR + PREGUNTAS_COMPLEMENTARIAS_CAMPOS
)


def extraer_datos_anamnesis_menor(form):
    """Valida y extrae los campos de Anamnesis del menor. Devuelve
    (resultado, errores) — mismo contrato que extraer_datos_anamnesis()
    de adultos. Todos los campos son obligatorios (puede ser con un solo
    carácter), excepto las preguntas complementarias, que son opcionales
    y se omiten del resultado si quedan en blanco."""
    campos_opcionales = {codigo for codigo, _ in PREGUNTAS_COMPLEMENTARIAS_CAMPOS}
    resultado = []
    errores = []
    for codigo, display in TODOS_LOS_CAMPOS_MENOR:
        texto = (form.get(codigo, '') or '').strip()
        if not texto:
            if codigo not in campos_opcionales:
                errores.append(f'Debe diligenciar: "{display}" (puede ser un solo carácter, ej. un punto, si no aplica).')
            continue
        resultado.append({'codigo': codigo, 'display': display, 'texto': texto})

    if errores:
        return None, errores
    return resultado, []
