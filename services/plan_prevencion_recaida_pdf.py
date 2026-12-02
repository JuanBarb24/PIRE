# =============================================================================
# PDF DEL FORMATO PLAN DE PREVENCIÓN DE RECAÍDA (Anexo 18)
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_profesional


def generar_pdf(plan, paciente):
    """`plan` es la fila de anexo_plan_prevencion_recaida (dict).
    `paciente` es el patient_view del paciente (build_patient_view).
    Devuelve un BytesIO con el PDF."""
    styles = estilos_base()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm, leftMargin=2 * cm, rightMargin=2 * cm,
    )
    story = []

    logo = imagen_logo()
    if logo:
        story.append(logo)

    story.append(Paragraph(f"Historia Clínica No. {paciente.get('numero_documento') or ''}", styles['Normal']))
    story.append(Spacer(1, 10))
    story.append(Paragraph('FORMATO PLAN DE PREVENCIÓN DE RECAÍDA', styles['TituloCert']))
    story.append(Spacer(1, 12))

    tipo_doc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()

    story.append(Paragraph('IDENTIFICACIÓN DEL USUARIO', styles['Subtitulo']))
    story.append(Paragraph(f"Nombres y apellidos: {nombre}", styles['Cuerpo']))
    story.append(Paragraph(f"Tipo y número de documento: {tipo_doc} {paciente.get('numero_documento') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Fecha de nacimiento: {paciente.get('fecha_nacimiento') or 'No disponible'}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('DATOS DEL SERVICIO', styles['Subtitulo']))
    story.append(Paragraph(f"Fecha de realización del plan: {plan.get('fecha_realizacion') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Fecha de explicación del plan al paciente: {plan.get('fecha_explicacion') or ''}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('ESTRATEGIAS DE AFRONTAMIENTO', styles['Subtitulo']))
    story.append(Paragraph(plan.get('estrategias_afrontamiento') or '', styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('RED DE APOYO PARA LA PREVENCIÓN DE RECAÍDAS', styles['Subtitulo']))
    for i in range(1, 5):
        valor = plan.get(f'persona{i}')
        if valor:
            story.append(Paragraph(f"Persona {i}: {valor}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('CONSECUENCIAS DE UNA RECAÍDA', styles['Subtitulo']))
    story.append(Paragraph(f"Consecuencias de una recaída en tu vida: {plan.get('consecuencias_recaida_vida') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Resultados de mantener el estado de equilibrio actual: {plan.get('resultados_mantener_equilibrio') or ''}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('PLAN DE ACCIÓN INMEDIATA', styles['Subtitulo']))
    story.append(Paragraph(f"Situación de riesgo: {plan.get('plan1_situacion_riesgo') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Plan inmediato: {plan.get('plan1_plan_inmediato') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Plan radical (en caso de no funcionar el inmediato): {plan.get('plan1_plan_radical') or ''}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('SEGUNDO PLAN DE ACCIÓN INMEDIATA', styles['Subtitulo']))
    story.append(Paragraph(f"Situación de riesgo: {plan.get('plan2_situacion_riesgo') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Plan inmediato: {plan.get('plan2_plan_inmediato') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Plan radical (en caso de no funcionar el inmediato): {plan.get('plan2_plan_radical') or ''}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('RECOMENDACIONES PARA EVITAR LA RECAÍDA', styles['Subtitulo']))
    story.append(Paragraph(plan.get('recomendaciones_evitar_recaida') or '', styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_profesional(plan, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
