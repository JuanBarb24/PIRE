# =============================================================================
# PDF DEL CIERRE DE CASO (Anexo 7)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 7 - Historia
# Clínica - Colegio de Psicología - Cierre de caso.docx). Piezas comunes con
# otros anexos en pdf_anexos_utils.py.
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
    ('procedimientos_intervencion', 'Procedimientos de intervención empleados'),
    ('razon_cierre', 'Razón del cierre de caso'),
    ('consideraciones_recaidas', 'Consideraciones para evitar recaídas'),
    ('otras_observaciones', 'Otras observaciones'),
]


def _fecha_txt(valor):
    if valor and not isinstance(valor, str):
        return valor.strftime('%d/%m/%Y')
    return valor or ''


def generar_pdf(cierre, paciente):
    """`cierre` es la fila de anexo_cierre_caso (dict). `paciente` es el
    patient_view (build_patient_view). Devuelve un BytesIO con el PDF."""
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
    story.append(Paragraph('CIERRE DE CASO', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Información general', styles['Subtitulo']))
    story.append(tabla_etiqueta_valor([
        ('Nombres y Apellidos:', nombre_completo),
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(cierre.get('edad_actual') or '')),
        ('Número de sesiones atendidas:', str(cierre.get('numero_sesiones_atendidas') or '')),
        ('Fecha de primera sesión:', _fecha_txt(cierre.get('fecha_primera_sesion'))),
        ('Fecha de última sesión:', _fecha_txt(cierre.get('fecha_ultima_sesion'))),
    ], styles))

    for clave, titulo in SECCIONES:
        story.append(Spacer(1, 6))
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph((cierre.get(clave) or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 12))
    story.append(Paragraph('Responsable de la atención', styles['Subtitulo']))
    story.append(Paragraph((cierre.get('responsable_atencion') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 20))
    story.append(Paragraph('Firma', styles['Subtitulo']))
    story.append(tabla_firma_profesional(cierre, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
