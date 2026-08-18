# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE IMPRESIÓN DIAGNÓSTICA (Psicología)
# -----------------------------------------------------------------------------
# 3 partes: descriptiva CIE-11 (uno o varios códigos + texto libre de
# respaldo), descriptiva DSM-V (texto libre) y estructural psicodinámica
# OPD-2 (5 Ejes, uno cada uno).
# =============================================================================

import json

OPD2_EJES = [
    ('opd2_eje1', 'EJE I (Experiencia de enfermedad y prerrequisitos para el tratamiento)'),
    ('opd2_eje2', 'EJE II (Eje relacional)'),
    ('opd2_eje3', 'EJE III (Conflicto)'),
    ('opd2_eje4', 'EJE IV (Estructura)'),
    ('opd2_eje5', 'EJE V (Trastornos psíquicos y psicosomáticos)'),
]


def _resolver_por_codigo(catalogo, codigo):
    for c in catalogo:
        if c['codigo'] == codigo:
            return c['descripcion']
    return None


def _extraer_chips_cie(form, campo_json, catalogo):
    """Parsea el JSON de códigos agregados (uno por chip), revalidando
    cada código contra el catálogo real. Compartido por CIE-10 y CIE-11:
    son listas independientes, no acopladas 1 a 1 (mismo criterio que
    Antecedentes)."""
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
            continue
        resultado.append({'codigo': codigo, 'display': display})
    return resultado


def _extraer_chips_dsm5(form, campo_json, catalogo_dsm5):
    """Como _extraer_chips_cie, pero el catálogo DSM-5 (a diferencia de
    CIE-10/CIE-11) reutiliza el mismo código numérico para varios
    trastornos distintos según el especificador — es una característica
    real de la "Clasificación del DSM-5" oficial, no un defecto del
    catálogo. Por eso aquí se revalida la pareja (código, descripción)
    completa contra el catálogo, en vez de solo el código: el código por
    sí solo no identifica un trastorno único."""
    bruto = (form.get(campo_json, '') or '').strip()
    if not bruto:
        return []
    try:
        items = json.loads(bruto)
    except (ValueError, TypeError):
        return []
    pares_validos = {(c['codigo'], c['descripcion']) for c in catalogo_dsm5}
    resultado = []
    for item in items:
        if not isinstance(item, dict):
            continue
        codigo = (item.get('codigo') or '').strip()
        display = (item.get('display') or '').strip()
        if not codigo or (codigo, display) not in pares_validos:
            continue
        resultado.append({'codigo': codigo, 'display': display})
    return resultado


def extraer_datos_impresion_diagnostica(form, catalogo_cie10, catalogo_cie11, catalogo_dsm5):
    """Devuelve {'diagnosticos_cie10': [...], 'cie10_texto_libre': str|None,
    'diagnosticos_cie11': [...], 'texto_libre': str|None,
    'diagnosticos_dsm5': [...], 'dsm5_descriptiva': str|None,
    'opd2': [{'codigo','display','texto'}...]}."""
    diagnosticos_cie10 = _extraer_chips_cie(form, 'diagnostico_cie10_json', catalogo_cie10)
    cie10_texto_libre = (form.get('diagnostico_cie10_texto_libre', '') or '').strip() or None
    diagnosticos_cie11 = _extraer_chips_cie(form, 'diagnostico_cie11_json', catalogo_cie11)
    texto_libre = (form.get('diagnostico_texto_libre', '') or '').strip() or None
    diagnosticos_dsm5 = _extraer_chips_dsm5(form, 'diagnostico_dsm5_json', catalogo_dsm5)
    dsm5_descriptiva = (form.get('dsm5_descriptiva', '') or '').strip() or None

    opd2 = []
    for codigo, display in OPD2_EJES:
        texto = (form.get(codigo, '') or '').strip()
        if texto:
            opd2.append({'codigo': codigo, 'display': display, 'texto': texto})

    return {
        'diagnosticos_cie10': diagnosticos_cie10,
        'cie10_texto_libre': cie10_texto_libre,
        'diagnosticos_cie11': diagnosticos_cie11,
        'texto_libre': texto_libre,
        'diagnosticos_dsm5': diagnosticos_dsm5,
        'dsm5_descriptiva': dsm5_descriptiva,
        'opd2': opd2,
    }
