# =============================================================================
# EXTRACCIÓN DEL FORMULARIO "INDICADORES CLÍNICOS PARA FORMULACIÓN
# PSICODINÁMICA" (Psicología)
# -----------------------------------------------------------------------------
# 4 Ejes (adaptados del OPD-2), cada uno con varias preguntas guía. Cada
# pregunta es un cuadro de texto libre y opcional, igual que Preguntas
# Complementarias de Anamnesis.
# =============================================================================

EJES = [
    ('eje1', 'EJE I — Experiencia de enfermedad y prerrequisitos para el tratamiento', [
        ('eje1_p1', '¿Qué cree usted que está originando la situación que lo trae a consulta?'),
        ('eje1_p2', '¿Qué espera que cambie como resultado de este proceso terapéutico?'),
        ('eje1_p3', '¿Qué ha intentado hacer para resolver esta situación?'),
    ]),
    ('eje2', 'EJE II — Eje relacional', [
        ('eje2_p1', '¿Cómo suelen comenzar y terminar sus relaciones importantes?'),
        ('eje2_p2', '¿Qué tipo de conflictos tiende a tener con las personas cercanas?'),
        ('eje2_p3', '¿Hay situaciones que parezcan repetirse en sus relaciones?'),
        ('eje2_p4', '¿Qué suele esperar de las personas importantes para usted?'),
        ('eje2_p5', '¿Cómo cree que las demás personas lo perciben?'),
    ]),
    ('eje3', 'EJE III — Conflicto', [
        ('eje3_p1', '¿Qué situaciones le generan mayor malestar emocional?'),
        ('eje3_p2', 'Cuando tiene que tomar una decisión importante, ¿qué suele ocurrir internamente?'),
        ('eje3_p3', '¿Hay aspectos de usted mismo con los que mantiene una lucha constante?'),
        ('eje3_p4', '¿Qué teme que pueda ocurrir si expresa libremente lo que siente?'),
        ('eje3_p5', '¿Qué suele hacer cuando siente enojo, tristeza, nervios o culpa?'),
    ]),
    ('eje4', 'EJE IV — Estructura', [
        ('eje4_p1', '¿Cómo se describiría como persona?'),
        ('eje4_p2', '¿Qué hace normalmente para tranquilizarse cuando está muy angustiado?'),
        ('eje4_p3', '¿Qué hace cuando alguien lo decepciona?'),
        ('eje4_p4', '¿Le resulta fácil identificar lo que siente?'),
        ('eje4_p5', '¿Siente que cambia mucho dependiendo de con quién está?'),
    ]),
]


def extraer_datos_indicadores_clinicos(form):
    """Devuelve la lista de preguntas respondidas (texto no vacío):
    [{eje_codigo, eje_display, pregunta_codigo, pregunta_display, texto}, ...]."""
    resultado = []
    for eje_codigo, eje_display, preguntas in EJES:
        for pregunta_codigo, pregunta_display in preguntas:
            texto = (form.get(pregunta_codigo, '') or '').strip()
            if texto:
                resultado.append({
                    'eje_codigo': eje_codigo, 'eje_display': eje_display,
                    'pregunta_codigo': pregunta_codigo, 'pregunta_display': pregunta_display,
                    'texto': texto,
                })
    return resultado
