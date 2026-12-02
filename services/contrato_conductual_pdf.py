# =============================================================================
# PDF DEL CONTRATO CONDUCTUAL — PACIENTES CON RIESGO SUICIDA (Anexo 14)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional: un párrafo de
# identificación (paciente + terapeuta a cargo) y 5 puntos del plan de
# seguridad, cada uno con sus espacios ya rellenos con lo que el paciente
# diligenció, más una sola firma (la del paciente) al final.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_persona,
)


def _parrafo_identificacion(contrato, paciente):
    tipo_doc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()
    return (
        f"Yo {nombre}, identificado con {tipo_doc} número {paciente.get('numero_documento') or ''}, de "
        f"{paciente.get('lugar_expedicion_documento') or ''}, manifiesto por medio de este documento acordar con mi "
        f"terapeuta a cargo {contrato.get('terapeuta_a_cargo') or ''}, que implementaré las siguientes acciones "
        "durante mi participación en los servicios y procesos ofrecidos por el Centro de Atención Psicológica de la "
        "Institución Universitaria Colegios de Colombia (Colegio de Psicología):"
    )


def _puntos_plan(contrato):
    return [
        'No realizaré conductas que pongan en riesgo mi vida, ni me autolesionaré.',
        f"Respecto al punto anterior, si tengo deseos de realizarlo, le avisaré a: {contrato.get('persona_aviso') or ''}.",
        (
            "En caso de que no logre contactar a esa persona, tendré estas diferentes opciones para comunicar mi "
            f"deseo: {contrato.get('contacto1_nombre') or ''}, teléfono {contrato.get('contacto1_telefono') or ''}; "
            f"{contrato.get('contacto2_nombre') or ''}, teléfono {contrato.get('contacto2_telefono') or ''}."
        ),
        (
            'Si no logro comunicarme con las personas cercanas a mí, acudiré a la línea de emergencia 123 y '
            'comentaré la situación por la cual estoy atravesando.'
        ),
        f"En caso de no recibir la ayuda pertinente, me comunicaré con {contrato.get('recurso_adicional') or ''}, con el fin de expresar la situación en la cual me encuentro.",
    ]


def generar_pdf(contrato, paciente):
    """`contrato` es la fila de anexo_contrato_conductual (dict).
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
    story.append(Paragraph('CONTRATO CONDUCTUAL', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph(_parrafo_identificacion(contrato, paciente), styles['Cuerpo']))
    for punto in _puntos_plan(contrato):
        story.append(Paragraph(punto, styles['Cuerpo']))

    story.append(Paragraph(
        'De forma expresa manifiesto a ustedes haber comprendido íntegramente este documento y en consecuencia '
        'aceptar su contenido.', styles['Cuerpo'],
    ))

    story.append(Spacer(1, 16))
    nombre = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()
    story.append(tabla_firma_persona(
        nombre, paciente.get('numero_documento'),
        contrato.get('firma_imagen'), contrato.get('firmado_en'), styles,
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
