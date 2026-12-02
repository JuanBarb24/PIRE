# =============================================================================
# PDF DEL RETIRO VOLUNTARIO MENORES DE EDAD
# -----------------------------------------------------------------------------
# Mismo patrón que retiro_voluntario_pdf.py (Anexo 2, adultos), adaptado
# igual que consentimiento_informado_menor_pdf.py adapta el Anexo 1: quien
# decide y firma es el acompañante/representante legal, no el menor. El
# párrafo de identificación combina la identidad del acompañante (guardada
# en el propio retiro) con la del menor (leída en vivo de su Patient).
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_persona,
)

# Párrafos fijos, adaptados del Anexo 2 institucional: el primero deja
# claro que la integridad física/emocional/comportamental que queda bajo
# responsabilidad de quien firma es la DEL MENOR (no la propia, como en el
# de adultos), porque quien firma es su representante legal, no quien
# recibe la atención.
PARRAFOS_CUERPO = [
    'Así mismo, dejo claridad que la decisión no se relaciona con mala '
    'praxis por parte de los estudiantes que desarrollan sus prácticas '
    'formativas o del profesional supervisor a cargo del caso, tengo '
    'pleno conocimiento que a partir de la fecha aspectos relacionados '
    'con la integridad física, emocional y comportamental del menor se '
    'encuentran bajo mi responsabilidad como representante legal, por lo '
    'cual me comprometo a velar por su bienestar en dichas áreas.',

    'En forma expresa manifiesto que he leído y comprendido íntegramente '
    'este documento, acepto su contenido y las consecuencias que de él '
    'se deriven.',
]


def _parrafo_identificacion(retiro, paciente_menor):
    """Primer párrafo del documento, combinando la identificación del
    acompañante que firma (guardada en el propio retiro) con la del menor
    (leída en vivo de su Patient) y el motivo del retiro — 'Yo
    [acompañante], identificado con [tipo] número [número], de [lugar],
    actuando en calidad de representante legal del menor [nombre]
    identificado con [tipo] número [número], decido retirar
    voluntariamente al menor del proceso terapéutico por motivos de
    [motivo].'."""
    tipo_doc_acompanante = TIPO_DOCUMENTO_DESCRIPTIVO.get(
        retiro.get('tipo_documento_acompanante'), 'documento de identificación'
    )
    nombre_menor = f"{paciente_menor.get('nombres') or ''} {paciente_menor.get('apellido_paterno') or ''} {paciente_menor.get('apellido_materno') or ''}".strip()
    tipo_doc_menor = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente_menor.get('tipo_documento'), 'documento de identificación')

    return (
        f"Yo {retiro.get('nombre_acompanante') or ''}, identificado con {tipo_doc_acompanante} número "
        f"{retiro.get('numero_documento_acompanante') or ''}, de {retiro.get('lugar_expedicion_acompanante') or ''}, "
        f"actuando en calidad de representante legal del menor {nombre_menor} identificado con {tipo_doc_menor} número "
        f"{paciente_menor.get('numero_documento') or ''}, decido retirar voluntariamente al menor del proceso "
        f"terapéutico por motivos de {retiro.get('motivo') or ''}."
    )


def generar_pdf(retiro, paciente_menor):
    """`retiro` es la fila de anexo_retiro_voluntario_menor (dict).
    `paciente_menor` es el patient_view del menor (build_patient_view).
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

    story.append(Paragraph(f"Historia Clínica No. {paciente_menor.get('numero_documento') or ''}", styles['Normal']))
    story.append(Spacer(1, 10))
    story.append(Paragraph('RETIRO VOLUNTARIO DEL PROCESO TERAPÉUTICO (MENOR DE EDAD)', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph(_parrafo_identificacion(retiro, paciente_menor), styles['Cuerpo']))
    for parrafo in PARRAFOS_CUERPO:
        story.append(Paragraph(parrafo, styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_persona(
        retiro.get('nombre_acompanante'), retiro.get('numero_documento_acompanante'),
        retiro.get('firma_imagen'), retiro.get('firmado_en'), styles,
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
