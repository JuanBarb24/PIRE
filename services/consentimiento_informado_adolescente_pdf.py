# =============================================================================
# PDF DEL CONSENTIMIENTO INFORMADO ADOLESCENTES (Anexo 12)
# -----------------------------------------------------------------------------
# Mismo patrón que consentimiento_informado_menor_pdf.py (Anexo 11), pero
# con DOS firmas en vez de una: el párrafo de identificación combina al
# representante legal (guardado en anexo_consentimiento_informado_adolescente)
# con el propio adolescente (leído en vivo de su Patient), y al final del
# documento van las dos firmas, en ese mismo orden — representante primero,
# adolescente después —, tal como las presenta el Anexo 12 institucional.
# Los 6 párrafos del cuerpo se transcriben tal cual del .docx original
# (en primera persona del plural: "aceptamos", "manifestamos"...), sin
# corregir las inconsistencias de número gramatical que ya trae el
# documento oficial.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, estilos_base, imagen_logo, tabla_firma_persona,
)

PARRAFOS_CUERPO = [
    'Tenemos pleno conocimiento y aceptamos que los procesos de evaluación e '
    'intervención serán realizados por estudiantes del Programa de Psicología que '
    'desarrollan sus prácticas formativas, bajo la supervisión y responsabilidad de '
    'un psicólogo debidamente titulado y habilitado para el ejercicio profesional, '
    'entendemos que toda la información concerniente a la evaluación y tratamiento '
    'es confidencial y no será divulgada ni entregada a ninguna otra institución o '
    'individuo sin nuestro consentimiento expreso, excepto cuando la orden de '
    'entrega provenga de una autoridad judicial competente. También, entendemos y '
    'por lo tanto estamos de acuerdo con la necesidad de exceptuar este principio '
    'de confidencialidad en caso de presentarse situaciones que pongan en grave '
    'peligro la integridad física o mental del menor o de algún miembro de la '
    'comunidad. La valoración de la gravedad de la situación que permitirá '
    'exceptuar el principio de confidencialidad, será determinada conforme a los '
    'principios éticos y a la normatividad vigente por el profesional supervisor '
    'en concepto escrito que será puesto en nuestro conocimiento, pero que no '
    'tiene que contar con la aceptación expresa de nosotros.',

    'Con el fin de brindar un servicio adecuado, autorizamos al profesional '
    'supervisor o los estudiantes que desarrollan sus prácticas formativas a '
    'consultar el caso con profesionales de la salud o profesionales competentes '
    'vinculados al proceso asistencial o académico, preservando en todo momento '
    'la confidencialidad de mi información. Asimismo, autorizo que cuando se '
    'considere pertinente, el menor pueda ser remitido(a) a otros profesionales o '
    'servicios especializados para brindarme el mejor tratamiento posible.',

    'De igual manera entendemos y estamos de acuerdo que el proceso de '
    'intervención que se llevará a cabo, será realizado con el mejor esfuerzo del '
    'profesional supervisor y los estudiantes en formación a cargo del caso, no '
    'obstante se nos ha informado y comprendemos que los resultados del proceso '
    'psicológico puede variar entre las personas, debido a que dependen de '
    'múltiples factores, entre ellos la participación activa, las características '
    'o contextos de la problemática presentada y las condiciones propias del '
    'proceso terapéutico. El profesional a cargo se compromete a realizar '
    'intervenciones basadas en la evidencia con el fin de promover el mejor '
    'proceso posible.',

    'Entendemos que el proceso de atención psicológica ofrecido por el Centro de '
    'Atención Psicológica se desarrollará de conformidad con los principios '
    'establecidos en el Código Deontológico y Bioético del Psicólogo (Ley 1090 de '
    '2006), garantizando el respeto por la dignidad, autonomía, bienestar, '
    'confidencialidad y derechos como usuario. En consecuencia, la atención será '
    'orientada por los principios de beneficencia, no maleficencia, autonomía, '
    'justicia, veracidad, solidaridad, lealtad y fidelidad, procurando en todo '
    'momento una actuación profesional ética, responsable y basada en la '
    'evidencia científica. Asimismo, comprendo que las actividades de evaluación '
    'e intervención psicológica desarrolladas durante el proceso asistencial '
    'corresponden, en términos generales, a procedimientos de riesgo mínimo, de '
    'conformidad con los criterios establecidos en la Resolución 8430 de 1993 del '
    'Ministerio de Salud, por cuanto implican procedimientos propios del '
    'ejercicio profesional de la psicología, tales como la entrevista clínica, la '
    'observación, la aplicación de instrumentos de evaluación psicológica y las '
    'intervenciones terapéuticas. Se me ha informado que, durante el proceso, '
    'podrían presentarse reacciones emocionales transitorias derivadas de la '
    'exploración de experiencias personales, las cuales serán abordadas de '
    'manera ética y profesional por el estudiante en formación bajo la '
    'supervisión permanente del psicólogo responsable.',

    'Además, autorizamos el tratamiento de los datos personales y de la '
    'información contenida en la historia clínica para fines asistenciales, '
    'académicos, investigativos, administrativos y de mejoramiento de la calidad '
    'del servicio, anonimizando mis datos personales y respetando la '
    'confidencialidad, conforme la Ley 1581 de 2012 decretado por el Congreso de '
    'la República, el decreto 1377 de 2013, las demás normas que las modifiquen o '
    'sustituyan, y la política de tratamiento de datos personales de la '
    'Institución Universitaria Colegios de Colombia.',

    'De forma expresa manifiesto a ustedes que hemos leído y comprendido '
    'íntegramente este documento y en consecuencia aceptamos su contenido y las '
    'consecuencias que de él se deriven.',
]


def _parrafo_identificacion(consentimiento, paciente_adolescente):
    """Primer párrafo del documento institucional: combina la
    identificación del representante legal que firma (guardada en el
    propio consentimiento) con la del adolescente (leída en vivo de su
    Patient, es el propio paciente) — 'Yo [representante], identificado
    con [tipo] número [número], de [lugar], actuando en calidad de
    representante legal del menor, y yo [adolescente] identificado con
    [tipo] número [número], manifestamos otorgar nuestra aceptación...'."""
    tipo_doc_representante = TIPO_DOCUMENTO_DESCRIPTIVO.get(
        consentimiento.get('tipo_documento_representante'), 'documento de identificación'
    )
    nombre_adolescente = f"{paciente_adolescente.get('nombres') or ''} {paciente_adolescente.get('apellido_paterno') or ''} {paciente_adolescente.get('apellido_materno') or ''}".strip()
    tipo_doc_adolescente = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente_adolescente.get('tipo_documento'), 'documento de identificación')

    return (
        f"Yo {consentimiento.get('nombre_representante') or ''}, identificado con {tipo_doc_representante} número "
        f"{consentimiento.get('numero_documento_representante') or ''}, de {consentimiento.get('lugar_expedicion_representante') or ''}, "
        "actuando en calidad de representante legal del menor, y yo "
        f"{nombre_adolescente} identificado con {tipo_doc_adolescente} número {paciente_adolescente.get('numero_documento') or ''}, "
        "manifestamos otorgar nuestra aceptación para la participación de los servicios y procesos ofrecidos por el Centro "
        "de Atención Psicológica de la Institución Universitaria Colegios de Colombia (Colegio de Psicología), cuyas "
        "condiciones generales nos han sido explicadas de manera clara y suficientes para ser entendidas por nosotros, y "
        "de las cuales hemos recibido copia del presente consentimiento informado."
    )


def generar_pdf(consentimiento, paciente_adolescente):
    """`consentimiento` es la fila de anexo_consentimiento_informado_adolescente
    (dict). `paciente_adolescente` es el patient_view del adolescente
    (build_patient_view). Devuelve un BytesIO con el PDF."""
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

    story.append(Paragraph(f"Historia Clínica No. {paciente_adolescente.get('numero_documento') or ''}", styles['Normal']))
    story.append(Spacer(1, 10))
    story.append(Paragraph('CONSENTIMIENTO INFORMADO ADOLESCENTES', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph(_parrafo_identificacion(consentimiento, paciente_adolescente), styles['Cuerpo']))
    for parrafo in PARRAFOS_CUERPO:
        story.append(Paragraph(parrafo, styles['Cuerpo']))

    story.append(Spacer(1, 16))
    story.append(tabla_firma_persona(
        consentimiento.get('nombre_representante'), consentimiento.get('numero_documento_representante'),
        consentimiento.get('firma_representante_imagen'), consentimiento.get('firmado_en'), styles,
    ))
    story.append(Spacer(1, 10))
    nombre_adolescente = f"{paciente_adolescente.get('nombres') or ''} {paciente_adolescente.get('apellido_paterno') or ''} {paciente_adolescente.get('apellido_materno') or ''}".strip()
    story.append(tabla_firma_persona(
        nombre_adolescente, paciente_adolescente.get('numero_documento'),
        consentimiento.get('firma_adolescente_imagen'), consentimiento.get('firmado_en'), styles,
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
