# =============================================================================
# PDF DEL INFORME DE APLICACIÓN DE PRUEBAS PSICOLÓGICAS (Anexo 15)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional. El archivo
# adjunto (prueba digitalizada/escaneada, si se subió) NO se incrusta
# aquí — se descarga aparte con su propio botón (ver
# informe_pruebas_psicologicas_archivo_descarga en routes.py), igual que
# las facturas/comprobantes de Pagos y facturación.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_profesional


def generar_pdf(informe, paciente):
    """`informe` es la fila de anexo_informe_pruebas_psicologicas (dict).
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
    story.append(Paragraph('INFORME DE APLICACIÓN DE PRUEBAS PSICOLÓGICAS', styles['TituloCert']))
    story.append(Spacer(1, 12))

    tipo_doc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()

    story.append(Paragraph('IDENTIFICACIÓN DEL USUARIO', styles['Subtitulo']))
    story.append(Paragraph(f"Nombres y apellidos: {nombre}", styles['Cuerpo']))
    story.append(Paragraph(f"Tipo y número de documento: {tipo_doc} {paciente.get('numero_documento') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Fecha de nacimiento: {paciente.get('fecha_nacimiento') or 'No disponible'}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('DATOS DEL SERVICIO', styles['Subtitulo']))
    story.append(Paragraph(f"Fecha de aplicación: {informe.get('fecha_aplicacion') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Hora de sesión: {informe.get('hora_sesion') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Evaluador: {informe.get('evaluador') or ''}", styles['Cuerpo']))

    secciones = [
        ('MOTIVO DE CONSULTA', informe.get('motivo_consulta')),
        ('DESCRIPCIÓN DE LA PRUEBA', informe.get('descripcion_prueba')),
        ('RESULTADOS', informe.get('resultados')),
        ('INTERPRETACIÓN DE RESULTADOS', informe.get('interpretacion_resultados')),
        ('CONCLUSIONES Y RECOMENDACIONES', informe.get('conclusiones_recomendaciones')),
    ]
    for titulo, texto in secciones:
        story.append(Spacer(1, 8))
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph(texto or '', styles['Cuerpo']))

    if informe.get('archivo_prueba'):
        story.append(Spacer(1, 8))
        story.append(Paragraph(
            f"Prueba digitalizada/escaneada adjunta: {informe.get('archivo_prueba_nombre') or ''} "
            '(descarga aparte, disponible en el detalle de la consulta).', styles['Cuerpo'],
        ))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_profesional(informe, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
