# =============================================================================
# EXTRACCIÓN DEL FORMULARIO "INDICADORES CLÍNICOS PARA FORMULACIÓN
# PSICODINÁMICA" (Psicología)
# -----------------------------------------------------------------------------
# 4 Ejes (adaptados del OPD-2), cada uno con varias preguntas guía.
#
# 2026-10-08 — cambios pedidos por Psicología tras las pruebas ("Cambios
# establecidos para HC.docx"):
#   - La sección completa pasa de obligatoria a OPCIONAL (puede quedar en
#     blanco sin bloquear el guardado) — antes cada pregunta exigía al
#     menos un carácter.
#   - Eje I: título "Experiencia" → "Vivencia"; se reescriben las 3
#     preguntas originales y se agregan 2 nuevas (ahora 5 en total). El
#     orden de las preguntas se ajustó al orden "primera/segunda/tercera"
#     que pidió Psicología — no es el mismo orden que tenían en el código
#     antes de este cambio.
#   - Eje II: se reescriben las primeras 4 preguntas; la 5ª se deja igual
#     tal como pidieron explícitamente ("mantenerla igual a como ya
#     estaba").
#   - Eje III: se eliminan las 5 preguntas anteriores, se reemplazan por
#     4 preguntas nuevas.
#   - Eje IV: título "Estructura" → "Estructural"; se eliminan las 5
#     preguntas anteriores, se reemplazan por 3 preguntas nuevas.
# =============================================================================

EJES = [
    ('eje1', 'EJE I — Vivencia de enfermedad y prerrequisitos para el tratamiento', [
        ('eje1_p1', '¿Qué cambios esperaría observar en usted mismo como resultado de un proceso terapéutico?'),
        ('eje1_p2', '¿Qué cree que está pasando con usted y qué significado tiene para usted lo que está viviendo?'),
        ('eje1_p3', '¿Qué cree que está causando o manteniendo sus dificultades?'),
        ('eje1_p4', '¿Qué dificultades o sacrificios cree que tendría que asumir para mantener un proceso terapéutico?'),
        ('eje1_p5', 'Si valorara su disposición para trabajar en terapia del 1 al 10, ¿qué puntuación se pondría y por qué?'),
    ]),
    ('eje2', 'EJE II — Eje relacional', [
        ('eje2_p1', '¿Cómo han comenzado y terminado sus relaciones importantes?'),
        ('eje2_p2', 'Cuando tiene un conflicto con alguien cercano, ¿qué suele hacer usted y qué suele hacer la otra persona?'),
        ('eje2_p3', 'Cuénteme ¿Qué situaciones conflictivas se repiten en sus relaciones?'),
        ('eje2_p4', 'Cuénteme ¿Qué cree que necesita usted de las personas cercanas, y qué cree que ellas necesitan de usted?'),
        ('eje2_p5', '¿Cómo cree que las demás personas lo perciben?'),
    ]),
    ('eje3', 'EJE III — Conflicto', [
        ('eje3_p1', 'Cuando tiene que tomar una decisión importante, ¿qué ocurre cuando lo que usted quiere es diferente de lo que esperan o necesitan las personas importantes para usted?'),
        ('eje3_p2', 'Cuando siente que alguien está intentando decidir por usted, controlarlo o imponerle algo, ¿cómo suele reaccionar?'),
        ('eje3_p3', '¿Qué ocurre con usted cuando siente que ha cometido un error, ha fallado o no ha cumplido con lo que esperaba de sí mismo?'),
        ('eje3_p4', 'Cuando enfrenta un conflicto que le resulta difícil de resolver, ¿qué suele hacer para manejarlo y qué suele pasar después con ese problema?'),
    ]),
    ('eje4', 'EJE IV — Estructural', [
        ('eje4_p1', 'Cuando ha atravesado una situación emocionalmente difícil, ¿cómo se da cuenta de lo que está sintiendo y de lo que necesita en ese momento?'),
        ('eje4_p2', 'Cuando experimenta emociones intensas como tristeza, rabia, miedo o ansiedad, ¿qué hace para manejarlas?'),
        ('eje4_p3', '¿Cómo construye y mantiene relaciones cercanas, y qué ocurre cuando siente que una persona importante se distancia, lo rechaza o lo decepciona?'),
    ]),
]


def extraer_datos_indicadores_clinicos(form):
    """Extrae las preguntas de los 4 Ejes que el usuario sí diligenció.
    Devuelve (resultado, errores) — mismo contrato que
    extraer_datos_formulario(), pero desde 2026-10-08 la sección entera es
    OPCIONAL: una pregunta en blanco ya no genera error, simplemente no se
    incluye en el resultado. Si nada se diligenció, resultado queda como
    lista vacía (no None) — el llamador decide si eso es "nada que
    guardar" o "se guarda vacío", no es un error de validación."""
    resultado = []
    for eje_codigo, eje_display, preguntas in EJES:
        for pregunta_codigo, pregunta_display in preguntas:
            texto = (form.get(pregunta_codigo, '') or '').strip()
            if not texto:
                continue
            resultado.append({
                'eje_codigo': eje_codigo, 'eje_display': eje_display,
                'pregunta_codigo': pregunta_codigo, 'pregunta_display': pregunta_display,
                'texto': texto,
            })

    return resultado, []
