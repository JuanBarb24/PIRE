# =============================================================================
# PDF DEL CONSENTIMIENTO INFORMADO ADULTOS (Anexo 1)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 1 - Historia
# Clínica - Colegio de Psicología - Consentimiento informado adultos.docx):
# título, párrafo inicial con la identificación del paciente insertada en
# el propio texto (no en una tabla, a diferencia de los demás anexos),
# los 6 párrafos fijos del documento institucional, y el bloque de firma
# — aquí la firma es la del PACIENTE, no la del profesional (ver
# consentimiento_informado_db.py). Piezas comunes con otros anexos en
# pdf_anexos_utils.py.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_persona,
)

# Los 6 párrafos fijos del documento institucional, después del párrafo de
# identificación (que sí lleva datos del paciente insertados — ver
# _parrafo_identificacion). Se reutilizan tal cual, también para mostrarlos
# en la pantalla de la consulta antes de firmar (ver routes.py:
# consulta_detalle, que los pasa a _anexo_consentimiento_informado.html).
PARRAFOS_CUERPO = [
    'Tengo pleno conocimiento y acepto que los procesos de evaluación e intervención '
    'serán realizados por estudiantes del Programa de Psicología que desarrollan sus '
    'prácticas formativas, bajo la supervisión y responsabilidad de un psicólogo '
    'debidamente titulado y habilitado para el ejercicio profesional, entiendo que '
    'toda la información concerniente a mi evaluación y tratamiento es confidencial y '
    'no será divulgada ni entregada a ninguna otra institución o individuo sin mi '
    'consentimiento expreso, excepto cuando la orden de entrega provenga de una '
    'autoridad judicial competente. También, entiendo y por lo tanto estoy de acuerdo '
    'con la necesidad de exceptuar este principio de confidencialidad en caso de '
    'presentarse situaciones que pongan en grave peligro mi integridad física o mental '
    'o de algún miembro de la comunidad. La valoración de la gravedad de la situación '
    'que permitirá exceptuar el principio de confidencialidad, será determinada '
    'conforme a los principios éticos y a la normatividad vigente por el profesional '
    'supervisor en concepto escrito que será puesto en mi conocimiento, pero que no '
    'tiene que contar con mi aceptación expresa.',

    'Con el fin de brindar un servicio adecuado, autorizo al profesional supervisor o '
    'los estudiantes que desarrollan sus prácticas formativas a consultar mi caso con '
    'profesionales de la salud o profesionales competentes vinculados al proceso '
    'asistencial o académico, preservando en todo momento la confidencialidad de mi '
    'información. Asimismo, autorizo que cuando se considere pertinente, pueda ser '
    'remitido(a) a otros profesionales o servicios especializados para brindarme el '
    'mejor tratamiento posible.',

    'De igual manera entiendo y estoy de acuerdo que el proceso de intervención que '
    'llevaré a cabo, será realizado con el mejor esfuerzo del profesional supervisor y '
    'los estudiantes en formación a cargo del caso, no obstante se me ha informado y '
    'comprendo que los resultados del proceso psicológico puede variar entre las '
    'personas, debido a que dependen de múltiples factores, entre ellos mi '
    'participación activa, las características o contextos de la problemática '
    'presentada y las condiciones propias del proceso terapéutico. El profesional a '
    'cargo se compromete a realizar intervenciones basadas en la evidencia con el fin '
    'de promover el mejor proceso posible.',

    'Entiendo que proceso de atención psicológica ofrecido por el Centro de Atención '
    'Psicológica se desarrollará de conformidad con los principios establecidos en el '
    'Código Deontológico y Bioético del Psicólogo (Ley 1090 de 2006), garantizando el '
    'respeto por mi dignidad, autonomía, bienestar, confidencialidad y derechos como '
    'usuario. En consecuencia, la atención será orientada por los principios de '
    'beneficencia, no maleficencia, autonomía, justicia, veracidad, solidaridad, '
    'lealtad y fidelidad, procurando en todo momento una actuación profesional ética, '
    'responsable y basada en la evidencia científica. Asimismo, comprendo que las '
    'actividades de evaluación e intervención psicológica desarrolladas durante el '
    'proceso asistencial corresponden, en términos generales, a procedimientos de '
    'riesgo mínimo, de conformidad con los criterios establecidos en la Resolución '
    '8430 de 1993 del Ministerio de Salud, por cuanto implican procedimientos propios '
    'del ejercicio profesional de la psicología, tales como la entrevista clínica, la '
    'observación, la aplicación de instrumentos de evaluación psicológica y las '
    'intervenciones terapéuticas. Se me ha informado que, durante el proceso, podrían '
    'presentarse reacciones emocionales transitorias derivadas de la exploración de '
    'experiencias personales, las cuales serán abordadas de manera ética y profesional '
    'por el estudiante en formación bajo la supervisión permanente del psicólogo '
    'responsable.',

    'Además, autorizo el tratamiento de mis datos personales y de la información '
    'contenida en mi historia clínica para fines asistenciales, académicos, '
    'investigativos, administrativos y de mejoramiento de la calidad del servicio, '
    'anonimizando mis datos personales y respetando la confidencialidad, conforme la '
    'Ley 1581 de 2012 decretado por el Congreso de la República, el decreto 1377 de '
    '2013, las demás normas que las modifiquen o sustituyan, y la política de '
    'tratamiento de datos personales de la Institución Universitaria Colegios de '
    'Colombia.',

    'De forma expresa manifiesto a ustedes que he leído y comprendido íntegramente '
    'este documento y en consecuencia acepto su contenido y las consecuencias que de '
    'él se deriven.',
]


def _parrafo_identificacion(paciente):
    """Primer párrafo del documento institucional, con los datos del
    paciente insertados directamente en el texto (no en una tabla, a
    diferencia de los demás anexos) — 'Yo [nombre], identificado con
    [tipo] número [número], de [lugar de expedición], manifiesto...'."""
    nombre_completo = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()
    tipo_doc_desc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')
    lugar_expedicion = paciente.get('lugar_expedicion_documento') or '_______________'

    return (
        f"Yo {nombre_completo}, identificado con {tipo_doc_desc} número "
        f"{paciente.get('numero_documento') or ''}, de {lugar_expedicion}, manifiesto que "
        "otorgo mi consentimiento libre, previo e informado para participar de los "
        "servicios y procesos ofrecidos por el Centro de Atención Psicológica de la "
        "Institución Universitaria Colegios de Colombia (Colegio de Psicología), cuyas "
        "condiciones generales me han sido explicadas de manera clara y suficientes "
        "para ser entendidas por mí, y de las cuales he recibido copia del presente "
        "consentimiento informado."
    )


def generar_pdf(consentimiento, paciente):
    """`consentimiento` es la fila de anexo_consentimiento_informado (dict).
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

    story.append(Paragraph(f"Historia Clínica No. {paciente.get('numero_documento') or ''}", styles['Normal']))
    story.append(Spacer(1, 10))
    story.append(Paragraph('CONSENTIMIENTO INFORMADO ADULTOS', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph(_parrafo_identificacion(paciente), styles['Cuerpo']))
    for parrafo in PARRAFOS_CUERPO:
        story.append(Paragraph(parrafo, styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_persona(
        consentimiento.get('firmado_por_nombre'), consentimiento.get('firmado_por_documento'),
        consentimiento.get('firma_imagen'), consentimiento.get('firmado_en'), styles,
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
