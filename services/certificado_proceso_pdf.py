# =============================================================================
# PDF DEL CERTIFICADO DE PROCESO TERAPÉUTICO (Anexo 3)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 3 - Historia
# Clínica - Colegio de Psicología - Certificado de proceso terapéutico.docx):
# título, descripción general, sesiones/hallazgos, los 6 bloques del proceso,
# nota de vigencia, identificación del usuario (paciente) y firma del
# profesional. Usa reportlab (sin dependencias de sistema) en vez de
# convertir HTML, para no depender de librerías nativas adicionales en el
# servidor. Piezas comunes con otros anexos en pdf_anexos_utils.py.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo,
    tabla_etiqueta_valor, tabla_firma_profesional,
)

SECCIONES = [
    ('antecedentes', 'Antecedentes'),
    ('descripcion_problematica', 'Descripción de la problemática'),
    ('estado_actual', 'Estado actual del caso y justificación de tratamiento'),
    ('estrategias_resultados', 'Estrategias y resultados de evaluación'),
    ('conclusiones', 'Conclusiones'),
    ('recomendaciones', 'Recomendaciones y/o sugerencias'),
]


def generar_pdf(certificado, paciente):
    """`certificado` es la fila de anexo_certificado_proceso (dict).
    `paciente` es el patient_view (build_patient_view). Devuelve un
    BytesIO con el PDF."""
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

    nombre_completo = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()
    tipo_doc_desc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')

    story.append(Paragraph(f"Historia Clínica No. {paciente.get('numero_documento') or ''}", styles['Normal']))
    story.append(Spacer(1, 10))
    story.append(Paragraph('CERTIFICADO DE PROCESO TERAPÉUTICO', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Descripción general', styles['Subtitulo']))
    fecha_inicio = certificado.get('fecha_inicio_proceso')
    fecha_inicio_txt = fecha_inicio.strftime('%d/%m/%Y') if fecha_inicio and not isinstance(fecha_inicio, str) else (fecha_inicio or 'no registrada')
    story.append(Paragraph(
        f"{nombre_completo} identificado(a) con {tipo_doc_desc} número {paciente.get('numero_documento') or ''}, "
        f"lleva un proceso por psicología desde la fecha {fecha_inicio_txt} en el Centro de Atención "
        f"Psicológica de la Institución Universitaria Colegios de Colombia (Colegio de Psicología).",
        styles['Cuerpo'],
    ))
    story.append(Paragraph(
        f"A la fecha se han tenido {certificado.get('numero_sesion')} sesiones, durante el proceso de "
        f"evaluación se ha identificado {certificado.get('hallazgos') or ''}.",
        styles['Cuerpo'],
    ))

    story.append(Paragraph('A continuación se detallan los aspectos del proceso:', styles['Normal']))

    for clave, titulo in SECCIONES:
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph((certificado.get(clave) or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Paragraph(
        f"Nota: El presente documento se expide a solicitud de {certificado.get('solicitado_por') or ''}, "
        f"para realizar seguimiento del proceso que se está realizando, el documento no es válido para un "
        f"informe pericial y tiene una vigencia de treinta (30) días.",
        styles['Nota'],
    ))

    story.append(Spacer(1, 16))
    story.append(Paragraph('IDENTIFICACIÓN DEL USUARIO', styles['Subtitulo']))
    story.append(tabla_etiqueta_valor([
        ('Nombres y Apellidos:', nombre_completo),
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(certificado.get('edad_actual') or '')),
    ], styles))

    story.append(Spacer(1, 20))
    story.append(tabla_firma_profesional(certificado, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
