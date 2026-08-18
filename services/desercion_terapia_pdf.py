# =============================================================================
# PDF DE LA DESERCIÓN DE TERAPIA (Anexo 8)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 8 - Historia
# Clínica - Colegio de Psicología - Deserción de terapia.docx). Piezas
# comunes con otros anexos en pdf_anexos_utils.py.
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
    ('necesidades_identificadas', 'Necesidades identificadas'),
    ('necesidades_abordadas', 'Necesidades abordadas'),
    ('procedimientos_evaluacion_intervencion', 'Procedimientos de evaluación o intervención realizados'),
    ('motivo_desercion', 'Motivo de deserción'),
]

INTENTO_REINCORPORACION_LABEL = {'si': 'Sí', 'no': 'No'}


def _fecha_txt(valor):
    if valor and not isinstance(valor, str):
        return valor.strftime('%d/%m/%Y')
    return valor or ''


def generar_pdf(desercion, paciente):
    """`desercion` es la fila de anexo_desercion_terapia (dict). `paciente`
    es el patient_view (build_patient_view). Devuelve un BytesIO con el PDF."""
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
    story.append(Paragraph('DESERCIÓN DE TERAPIA', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Información general', styles['Subtitulo']))
    story.append(tabla_etiqueta_valor([
        ('Nombres y Apellidos:', nombre_completo),
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(desercion.get('edad_actual') or '')),
        ('Número de sesiones atendidas:', str(desercion.get('numero_sesiones_atendidas') or '')),
        ('Fecha de primera sesión:', _fecha_txt(desercion.get('fecha_primera_sesion'))),
        ('Fecha de última sesión:', _fecha_txt(desercion.get('fecha_ultima_sesion'))),
    ], styles))

    for clave, titulo in SECCIONES:
        story.append(Spacer(1, 6))
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph((desercion.get(clave) or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 6))
    story.append(Paragraph('Actividades de reincorporación a la terapia', styles['Subtitulo']))
    intento = INTENTO_REINCORPORACION_LABEL.get(desercion.get('intento_reincorporacion'), '—')
    story.append(Paragraph(f"¿Se intentaron realizar actividades de reincorporación al proceso terapéutico del consultante? {intento}", styles['Cuerpo']))
    story.append(Paragraph((desercion.get('actividades_reincorporacion_cuales') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 6))
    story.append(Paragraph('Otras observaciones', styles['Subtitulo']))
    story.append(Paragraph((desercion.get('otras_observaciones') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 12))
    story.append(Paragraph('Responsable de la atención', styles['Subtitulo']))
    story.append(Paragraph((desercion.get('responsable_atencion') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 20))
    story.append(Paragraph('Firma', styles['Subtitulo']))
    story.append(tabla_firma_profesional(desercion, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
