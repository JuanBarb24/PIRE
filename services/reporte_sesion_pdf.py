# =============================================================================
# PDF DEL REPORTE DE SESIÓN / EVOLUCIÓN CLÍNICA (Anexo 6)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 6 - Historia
# Clínica - Colegio de Psicología - Reporte de sesión y evolución clínica.docx).
# Piezas comunes con otros anexos en pdf_anexos_utils.py.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, bloque_identificacion_paciente, estilos_base, imagen_logo,
    tabla_etiqueta_valor, tabla_firma_profesional,
)

ESTADO_PROCESO_LABEL = {
    'evaluacion': 'Evaluación', 'intervencion': 'Intervención', 'otro': 'Otro',
}

SECCIONES = [
    ('objetivo_sesion', 'Objetivo de la sesión'),
    ('procedimiento_realizado', 'Procedimiento de evaluación o intervención realizados'),
    ('desarrollo_sesion', 'Desarrollo de sesión'),
    ('evolucion_caso', 'Evolución del caso'),
    ('compromisos_tareas', 'Compromisos o tareas asignadas'),
    ('otras_observaciones', 'Otras observaciones'),
]


def generar_pdf(reporte, paciente):
    """`reporte` es la fila de anexo_reporte_sesion (dict). `paciente` es
    el patient_view (build_patient_view). Devuelve un BytesIO con el PDF."""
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
    story.append(Paragraph('REPORTE DE SESIÓN / EVOLUCIÓN CLÍNICA', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Identificación del usuario', styles['Subtitulo']))
    story.append(bloque_identificacion_paciente(nombre_completo, [
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(reporte.get('edad_actual') or '')),
    ], styles))

    story.append(Spacer(1, 12))
    story.append(Paragraph('Datos del servicio', styles['Subtitulo']))
    fecha_sesion = reporte.get('fecha_sesion')
    fecha_sesion_txt = fecha_sesion.strftime('%d/%m/%Y') if fecha_sesion and not isinstance(fecha_sesion, str) else (fecha_sesion or '')
    hora_sesion = reporte.get('hora_sesion')
    hora_sesion_txt = hora_sesion.strftime('%H:%M') if hora_sesion and hasattr(hora_sesion, 'strftime') else (str(hora_sesion) if hora_sesion else '')
    story.append(tabla_etiqueta_valor([
        ('Número de sesión:', str(reporte.get('numero_sesion') or '')),
        ('Fecha de sesión:', fecha_sesion_txt),
        ('Hora de sesión:', hora_sesion_txt),
    ], styles))

    story.append(Spacer(1, 12))
    story.append(Paragraph('Objetivos generales del tratamiento', styles['Subtitulo']))
    story.append(Paragraph((reporte.get('objetivos_generales_tratamiento') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    estado = ESTADO_PROCESO_LABEL.get(reporte.get('estado_proceso'), reporte.get('estado_proceso') or '—')
    estado_txt = estado
    if reporte.get('estado_proceso') == 'otro' and reporte.get('estado_proceso_cual'):
        estado_txt = f"Otro: {reporte.get('estado_proceso_cual')}"
    story.append(Paragraph('Estado del proceso', styles['Subtitulo']))
    story.append(Paragraph(estado_txt, styles['Cuerpo']))

    story.append(Paragraph('Código CUPS', styles['Subtitulo']))
    story.append(Paragraph(reporte.get('codigo_cups') or '—', styles['Cuerpo']))

    for clave, titulo in SECCIONES:
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph((reporte.get(clave) or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 12))
    story.append(Paragraph('Responsable de la atención', styles['Subtitulo']))
    story.append(Paragraph((reporte.get('responsable_atencion') or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 20))
    story.append(Paragraph('Firma', styles['Subtitulo']))
    story.append(tabla_firma_profesional(reporte, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
