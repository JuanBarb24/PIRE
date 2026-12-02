# =============================================================================
# PDF DEL RETIRO VOLUNTARIO DEL PROCESO TERAPÉUTICO (Anexo 2)
# -----------------------------------------------------------------------------
# Mismo patrón que consentimiento_informado_pdf.py: título, párrafo inicial
# con la identificación del paciente insertada en el propio texto (más el
# motivo, diligenciado por el profesional), los párrafos fijos del
# documento institucional, y el bloque de firma del PACIENTE. Piezas
# comunes con otros anexos en pdf_anexos_utils.py.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_persona,
)

# Los párrafos fijos del documento institucional, después del párrafo de
# identificación (que sí lleva datos del paciente y el motivo insertados —
# ver _parrafo_identificacion). Se reutilizan también para mostrarlos en
# la pantalla de la consulta antes de firmar (ver routes.py:
# consulta_detalle, que los pasa a _anexo_retiro_voluntario.html).
PARRAFOS_CUERPO = [
    'Así mismo, dejo claridad que la decisión no se relaciona con mala '
    'praxis por parte de los estudiantes que desarrollan sus prácticas '
    'formativas o del profesional supervisor a cargo de mi caso, tengo '
    'pleno conocimiento que a partir de la fecha aspectos relacionados '
    'con mi integridad física, emocional y comportamental se encuentran '
    'bajo mi responsabilidad por lo cual me comprometo a velar por mi '
    'bienestar en dichas áreas.',

    'En forma expresa manifiesto que he leído y comprendido íntegramente '
    'este documento, acepto su contenido y las consecuencias que de él '
    'se deriven.',
]


def _parrafo_identificacion(paciente, motivo):
    """Primer párrafo del documento institucional, con los datos del
    paciente y el motivo del retiro insertados directamente en el texto —
    'Yo [nombre], identificado con [tipo] número [número] de [lugar de
    expedición] en mi calidad de paciente decido abandonar
    voluntariamente el proceso terapéutico por motivos de [motivo].'."""
    nombre_completo = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()
    tipo_doc_desc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    lugar_expedicion = paciente.get('lugar_expedicion_documento') or '_______________'

    return (
        f"Yo {nombre_completo}, identificado con {tipo_doc_desc} número "
        f"{paciente.get('numero_documento') or ''} de {lugar_expedicion} en mi calidad "
        f"de paciente decido abandonar voluntariamente el proceso terapéutico por "
        f"motivos de {motivo or ''}."
    )


def generar_pdf(retiro, paciente):
    """`retiro` es la fila de anexo_retiro_voluntario (dict). `paciente`
    es el patient_view (build_patient_view). Devuelve un BytesIO con el
    PDF."""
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
    story.append(Paragraph('RETIRO VOLUNTARIO DEL PROCESO TERAPÉUTICO', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph(_parrafo_identificacion(paciente, retiro.get('motivo')), styles['Cuerpo']))
    for parrafo in PARRAFOS_CUERPO:
        story.append(Paragraph(parrafo, styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_persona(
        retiro.get('firmado_por_nombre'), retiro.get('firmado_por_documento'),
        retiro.get('firma_imagen'), retiro.get('firmado_en'), styles,
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
