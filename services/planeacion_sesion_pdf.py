# =============================================================================
# PDF DE LA PLANEACIÓN DE SESIÓN (Anexo 17)
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_profesional


def generar_pdf(planeacion, paciente):
    """`planeacion` es la fila de anexo_planeacion_sesion (dict).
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
    story.append(Paragraph('PLANEACIÓN DE SESIÓN', styles['TituloCert']))
    story.append(Spacer(1, 12))

    tipo_doc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()

    story.append(Paragraph('IDENTIFICACIÓN DEL USUARIO', styles['Subtitulo']))
    story.append(Paragraph(f"Nombres y apellidos: {nombre}", styles['Cuerpo']))
    story.append(Paragraph(f"Tipo y número de documento: {tipo_doc} {paciente.get('numero_documento') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Fecha de nacimiento: {paciente.get('fecha_nacimiento') or 'No disponible'}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('DATOS DEL SERVICIO', styles['Subtitulo']))
    story.append(Paragraph(f"Número de sesión: {planeacion.get('numero_sesion') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Fecha de sesión: {planeacion.get('fecha_sesion') or ''}", styles['Cuerpo']))

    story.append(Spacer(1, 8))
    story.append(Paragraph('DESARROLLO DE SESIÓN', styles['Subtitulo']))
    story.append(Paragraph(f"Objetivo: {planeacion.get('objetivo') or ''}", styles['Cuerpo']))
    story.append(Paragraph(f"Temas a trabajar: {planeacion.get('temas_trabajar') or ''}", styles['Cuerpo']))

    secciones = [
        ('ACTIVIDADES TERAPÉUTICAS', planeacion.get('actividades_terapeuticas')),
        ('TAREAS O ACTIVIDADES FUERA DE SESIÓN', planeacion.get('tareas_fuera_sesion')),
        ('OBSERVACIONES', planeacion.get('observaciones')),
    ]
    for titulo, texto in secciones:
        story.append(Spacer(1, 8))
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph(texto or '', styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_profesional(planeacion, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
