# =============================================================================
# EXTRACCIÓN DEL FORMULARIO DE IMPRESIÓN DIAGNÓSTICA (Psicología)
# -----------------------------------------------------------------------------
# 3 partes: descriptiva CIE-11 (uno o varios códigos + texto libre de
# respaldo), descriptiva DSM-V (texto libre) y estructural psicodinámica
# OPD-2 — solo el Eje V (los Ejes I-IV se eliminaron a pedido de
# Psicología), opcional, no obligatorio. El Eje V ya no admite texto
# libre: se diligencia agregando uno o varios códigos de CIE-10 (solo
# capítulo V, trastornos mentales, F00-F99), CIE-11 (solo capítulo 06,
# 6A00-6E8Z) y/o DSM-V (catálogo completo, igual que en la Descriptiva) —
# mismo mecanismo de chips que la Descriptiva, reutilizado tal cual.
# =============================================================================

import json

OPD2_EJE5_CODIGO = 'opd2_eje5'
OPD2_EJE5_DISPLAY = 'EJE V (Trastornos psíquicos y psicosomáticos)'
OPD2_EJES = [
    (OPD2_EJE5_CODIGO, OPD2_EJE5_DISPLAY),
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


def extraer_datos_impresion_diagnostica(form, catalogo_cie10, catalogo_cie11, catalogo_dsm5,
                                         catalogo_cie10_mental, catalogo_cie11_mental):
    """Valida y extrae Impresión diagnóstica. Devuelve (data, errores) —
    mismo contrato que extraer_datos_formulario(). Es obligatorio
    seleccionar al menos un código CIE-10, uno CIE-11 y uno DSM-V (no
    basta con el texto libre de respaldo) y diligenciar los 3 textos
    libres. El Eje V de la Estructural psicodinámica (OPD-2) es opcional
    — si no se agrega ningún código, simplemente se omite del resultado.
    `catalogo_cie10_mental`/`catalogo_cie11_mental` son los subconjuntos
    ya filtrados a trastornos mentales (mismos que usa Antecedentes vía
    cargar_catalogos_clinicos) — el Eje V solo admite esos, no el
    catálogo completo que sí puede usar la Descriptiva."""
    diagnosticos_cie10 = _extraer_chips_cie(form, 'diagnostico_cie10_json', catalogo_cie10)
    cie10_texto_libre = (form.get('diagnostico_cie10_texto_libre', '') or '').strip() or None
    diagnosticos_cie11 = _extraer_chips_cie(form, 'diagnostico_cie11_json', catalogo_cie11)
    texto_libre = (form.get('diagnostico_texto_libre', '') or '').strip() or None
    diagnosticos_dsm5 = _extraer_chips_dsm5(form, 'diagnostico_dsm5_json', catalogo_dsm5)
    dsm5_descriptiva = (form.get('dsm5_descriptiva', '') or '').strip() or None

    errores = []
    if not diagnosticos_cie10:
        errores.append('Debe seleccionar al menos un código CIE-10.')
    if not cie10_texto_libre:
        errores.append('Debe diligenciar el texto libre de respaldo de CIE-10 (puede ser un solo carácter).')
    if not diagnosticos_cie11:
        errores.append('Debe seleccionar al menos un código CIE-11.')
    if not texto_libre:
        errores.append('Debe diligenciar el texto libre de respaldo de CIE-11 (puede ser un solo carácter).')
    if not diagnosticos_dsm5:
        errores.append('Debe seleccionar al menos un código DSM-V.')
    if not dsm5_descriptiva:
        errores.append('Debe diligenciar el texto libre de DSM-V (puede ser un solo carácter).')

    eje5_cie10 = _extraer_chips_cie(form, 'opd2_eje5_cie10_json', catalogo_cie10_mental)
    eje5_cie11 = _extraer_chips_cie(form, 'opd2_eje5_cie11_json', catalogo_cie11_mental)
    eje5_dsm5 = _extraer_chips_dsm5(form, 'opd2_eje5_dsm5_json', catalogo_dsm5)
    opd2 = []
    if eje5_cie10 or eje5_cie11 or eje5_dsm5:
        opd2.append({
            'codigo': OPD2_EJE5_CODIGO, 'display': OPD2_EJE5_DISPLAY,
            'diagnosticos_cie10': eje5_cie10, 'diagnosticos_cie11': eje5_cie11, 'diagnosticos_dsm5': eje5_dsm5,
        })

    if errores:
        return None, errores

    return {
        'diagnosticos_cie10': diagnosticos_cie10,
        'cie10_texto_libre': cie10_texto_libre,
        'diagnosticos_cie11': diagnosticos_cie11,
        'texto_libre': texto_libre,
        'diagnosticos_dsm5': diagnosticos_dsm5,
        'dsm5_descriptiva': dsm5_descriptiva,
        'opd2': opd2,
    }, []
