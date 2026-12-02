# =============================================================================
# PDF DEL INFORME PSICOLÓGICO (Anexo 10)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 10 - Historia
# Clínica - Colegio de Psicología - Informe psicológico.docx). Termina con
# el mismo bloque de firma auto-capturada que Certificado de proceso
# terapéutico (ver informe_psicologico_db.py). Piezas comunes con otros
# anexos en pdf_anexos_utils.py.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, bloque_identificacion_paciente, estilos_base, imagen_logo,
    tabla_etiqueta_valor, tabla_firma_profesional,
)

SECCIONES = [
    ('motivo_consulta', 'Motivo de consulta'),
    ('hipotesis_diagnostica', 'Hipótesis diagnóstica'),
    ('objetivo_tratamiento', 'Objetivo de tratamiento'),
    ('estrategias_evaluacion_intervencion', 'Estrategias de evaluación o intervención aplicadas'),
    ('descripcion_problema_actual', 'Descripción del problema actual'),
    ('observacion_valoracion', 'Observación durante la valoración'),
    ('resultados_evaluacion', 'Resultados de evaluación'),
    ('impresion_diagnostica', 'Impresión diagnóstica (CIE-11, DSM-V, OPD-2)'),
    ('plan_tratamiento', 'Plan de tratamiento'),
    ('pronostico', 'Pronóstico'),
    ('recomendaciones', 'Recomendaciones'),
]


def generar_pdf(informe, paciente):
    """`informe` es la fila de anexo_informe_psicologico (dict). `paciente`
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
    story.append(Paragraph('INFORME PSICOLÓGICO', styles['TituloCert']))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Identificación del usuario', styles['Subtitulo']))
    story.append(bloque_identificacion_paciente(nombre_completo, [
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(informe.get('edad_actual') or '')),
    ], styles))

    story.append(Spacer(1, 12))
    story.append(Paragraph('Datos del servicio', styles['Subtitulo']))
    fecha_sesion = informe.get('fecha_sesion')
    fecha_sesion_txt = fecha_sesion.strftime('%d/%m/%Y') if fecha_sesion and not isinstance(fecha_sesion, str) else (fecha_sesion or '')
    hora_sesion = informe.get('hora_sesion')
    hora_sesion_txt = hora_sesion.strftime('%H:%M') if hora_sesion and hasattr(hora_sesion, 'strftime') else (str(hora_sesion) if hora_sesion else '')
    story.append(tabla_etiqueta_valor([
        ('Número de sesión:', str(informe.get('numero_sesion') or '')),
        ('Fecha de sesión:', fecha_sesion_txt),
        ('Hora de sesión:', hora_sesion_txt),
    ], styles))

    for clave, titulo in SECCIONES:
        story.append(Spacer(1, 6))
        story.append(Paragraph(titulo, styles['Subtitulo']))
        story.append(Paragraph((informe.get(clave) or '—').replace('\n', '<br/>'), styles['Cuerpo']))

    story.append(Spacer(1, 20))
    story.append(tabla_firma_profesional(informe, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
