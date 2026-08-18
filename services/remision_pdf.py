# =============================================================================
# PDF DEL FORMATO DE REMISIÓN (Anexo 5)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 5 - Historia
# Clínica - Colegio de Psicología - Formato de remisión.docx): título,
# identificación completa del paciente, servicio al que se remite, motivo
# de la remisión, y firma del profesional responsable. Piezas comunes con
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


def generar_pdf(remision, paciente):
    """`remision` es la fila de anexo_remision (dict). `paciente` es el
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
    story.append(Paragraph('FORMATO DE REMISIÓN', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Identificación del paciente', styles['Subtitulo']))
    contacto = paciente.get('contacto_emergencia') or {}
    story.append(tabla_etiqueta_valor([
        ('Nombres y Apellidos:', nombre_completo),
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Nivel de escolaridad:', paciente.get('escolaridad')),
        ('Género:', paciente.get('identidad_genero')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(remision.get('edad_actual') or '')),
        ('Lugar de nacimiento:', paciente.get('lugar_nacimiento')),
        ('Localidad/Municipio de residencia:', paciente.get('municipio_residencia')),
        ('Dirección de residencia:', paciente.get('direccion')),
        ('Estado civil:', paciente.get('estado_civil')),
        ('Correo electrónico:', paciente.get('correo_electronico')),
        ('Teléfono de contacto:', paciente.get('telefono')),
        ('Ocupación actual:', paciente.get('ocupacion')),
        ('Empresa/institución de ocupación actual:', paciente.get('empresa_institucion')),
        ('Nombre de contacto en caso de emergencias:', contacto.get('nombre')),
        ('Teléfono de contacto en caso de emergencias:', contacto.get('telefono')),
        ('Nombre EPS:', paciente.get('eps')),
        ('Tipo de afiliado:', paciente.get('tipo_afiliado')),
        ('Régimen:', paciente.get('regimen')),
    ], styles))

    story.append(Spacer(1, 16))
    story.append(Paragraph('Servicio al que se remite', styles['Subtitulo']))
    story.append(Paragraph(f"Especialidad remitida: {remision.get('especialidad_remitida') or ''}", styles['Cuerpo']))

    story.append(Paragraph('Motivo por el cual se remite', styles['Subtitulo']))
    story.append(Paragraph((remision.get('motivo_remision') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 20))
    story.append(Paragraph('Profesional responsable de la atención', styles['Subtitulo']))
    story.append(tabla_firma_profesional(remision, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
