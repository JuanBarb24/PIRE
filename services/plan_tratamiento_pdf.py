# =============================================================================
# PDF DEL PLAN DE TRATAMIENTO (Anexo 16)
# -----------------------------------------------------------------------------
# La Impresión diagnóstica que trae este PDF (DSM-V, CIE-11, OPD-2) se lee
# en vivo de la Impresión diagnóstica oficial del paciente (vista_diagnostica,
# de build_impresion_diagnostica_view) — no se guarda en este anexo.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_profesional


def generar_pdf(plan, paciente, vista_diagnostica):
    """`plan` es la fila de anexo_plan_tratamiento (dict). `paciente` es el
    patient_view del paciente (build_patient_view). `vista_diagnostica` es
    el resultado de build_impresion_diagnostica_view(patient_id), leído en
    vivo. Devuelve un BytesIO con el PDF."""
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
    story.append(Paragraph('PLAN DE TRATAMIENTO', styles['TituloCert']))
    story.append(Spacer(1, 12))

    tipo_doc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()

    story.append(Paragraph('IDENTIFICACIÓN DEL USUARIO', styles['Subtitulo']))
    story.append(Paragraph(f"Nombres y apellidos: {nombre}", styles['Cuerpo']))
    story.append(Paragraph(f"Tipo y número de documento: {tipo_doc} {paciente.get('numero_documento') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Fecha de nacimiento: {paciente.get('fecha_nacimiento') or 'No disponible'}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('MOTIVO DE CONSULTA', styles['Subtitulo']))
    story.append(Paragraph(plan.get('motivo_consulta') or '', styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('IMPRESIÓN DIAGNÓSTICA', styles['Subtitulo']))
    dsm5_codigos = ', '.join(d['codigo'] for d in (vista_diagnostica.get('diagnosticos_dsm5') or []) if d.get('codigo'))
    cie11_codigos = ', '.join(d['codigo'] for d in (vista_diagnostica.get('diagnosticos_cie11') or []) if d.get('codigo'))
    opd2_texto = '; '.join(f"{e.get('display')}: {e.get('texto')}" for e in (vista_diagnostica.get('opd2') or []) if e.get('texto'))
    story.append(Paragraph(f"Código DSM-V: {dsm5_codigos or 'No registrado'}", styles['Cuerpo']))
    if vista_diagnostica.get('dsm5_descriptiva'):
        story.append(Paragraph(f"DSM-V, texto libre: {vista_diagnostica['dsm5_descriptiva']}", styles['Cuerpo']))
    story.append(Paragraph(f"Código CIE-11: {cie11_codigos or 'No registrado'}", styles['Cuerpo']))
    story.append(Paragraph(f"Diagnóstico psicodinámico operacionalizado (OPD-2): {opd2_texto or 'No registrado'}", styles['Cuerpo']))

    secciones = [
        ('DESCRIPTORES DEL PROBLEMA', plan.get('descriptores_problema')),
        ('HIPÓTESIS DE ADQUISICIÓN', plan.get('hipotesis_adquisicion')),
        ('HIPÓTESIS DE MANTENIMIENTO', plan.get('hipotesis_mantenimiento')),
    ]
    for titulo, texto in secciones:
        story.append(Spacer(1, 8))
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph(texto or '', styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('OBJETIVOS DEL PROCESO TERAPÉUTICO', styles['Subtitulo']))
    story.append(Paragraph(f"Objetivo general: {plan.get('objetivo_general') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Objetivos específicos: {plan.get('objetivos_especificos') or ''}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('INTERVENCIONES BASADAS EN EVIDENCIA A APLICAR', styles['Subtitulo']))
    story.append(Paragraph(plan.get('intervenciones_evidencia') or '', styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('INDICADORES DE PROGRESO', styles['Subtitulo']))
    story.append(Paragraph(plan.get('indicadores_progreso') or '', styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_profesional(plan, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
