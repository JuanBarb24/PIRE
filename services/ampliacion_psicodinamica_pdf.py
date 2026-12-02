# =============================================================================
# PDF DE LA AMPLIACIÓN DESDE LA TEORÍA PSICODINÁMICA (Anexo 9)
# -----------------------------------------------------------------------------
# Reproduce la estructura de la plantilla institucional (Anexo 9 - Historia
# Clínica - Colegio de Psicología - Ampliación teoría psicodinámica.docx),
# más el bloque de firma del profesional responsable al final (agregado
# después: al principio este anexo no pedía firma — ver
# ampliacion_psicodinamica_db.py). Piezas comunes con otros anexos en
# pdf_anexos_utils.py.
# =============================================================================

from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

from services.pdf_anexos_utils import (
    TIPO_DOCUMENTO_DESCRIPTIVO, bloque_identificacion_paciente, estilos_base, imagen_logo,
    tabla_firma_profesional,
)

TIPO_APEGO_LABEL = {
    'seguro': 'Seguro', 'ansioso_ambivalente': 'Ansioso-ambivalente',
    'evitativo': 'Evitativo', 'desorganizado': 'Desorganizado',
}
FUNCION_REFLEXIVA_LABEL = {'alto': 'Alto', 'moderado': 'Moderado', 'bajo': 'Bajo', 'ausente': 'Ausente'}
ORGANIZACION_CARACTER_LABEL = {
    'obsesivo': 'Obsesivo', 'historico': 'Histérico', 'narcisista': 'Narcisista',
    'limite': 'Límite', 'esquizoide': 'Esquizoide', 'dependiente': 'Dependiente',
    'depresivo': 'Depresivo', 'otro': 'Otro',
}
ENCUADRE_LABEL = {'apoyo': 'Terapia psicodinámica de apoyo', 'breve': 'Terapia psicodinámica breve'}

MECANISMOS_DEFENSA_LABEL = {
    'escision': 'Escisión', 'idealizacion': 'Idealización', 'devaluacion': 'Devaluación',
    'identificacion_proyectiva': 'Identificación proyectiva', 'negacion': 'Negación',
    'represion': 'Represión', 'aislamiento_afectivo': 'Aislamiento afectivo',
    'anulacion': 'Anulación', 'formacion_reactiva': 'Formación reactiva',
    'desplazamiento': 'Desplazamiento', 'racionalizacion': 'Racionalización',
    'sublimacion': 'Sublimación', 'humor': 'Humor', 'proyeccion': 'Proyección',
    'anticipacion': 'Anticipación',
}


def _texto(valor):
    return (valor or '—').replace('\n', '<br/>')


def _mecanismos_texto(valor):
    if not valor:
        return '—'
    codigos = [c for c in valor.split(',') if c]
    if not codigos:
        return '—'
    return ', '.join(MECANISMOS_DEFENSA_LABEL.get(c, c) for c in codigos)


def generar_pdf(ampliacion, paciente):
    """`ampliacion` es la fila de anexo_ampliacion_psicodinamica (dict).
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

    nombre_completo = f"{paciente.get('nombres') or ''} {paciente.get('apellido_paterno') or ''} {paciente.get('apellido_materno') or ''}".strip()
    tipo_doc_desc = TIPO_DOCUMENTO_DESCRIPTIVO.get(paciente.get('tipo_documento'), 'documento de identificación')

    story.append(Paragraph(f"Historia Clínica No. {paciente.get('numero_documento') or ''}", styles['Normal']))
    story.append(Spacer(1, 10))
    story.append(Paragraph('ANEXO — AMPLIACIÓN DESDE LA TEORÍA PSICODINÁMICA', styles['TituloCert']))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        'Este anexo no pertenece al formato oficial de la historia clínica del Colegio de '
        'Psicología. Se incorpora como cuerpo adicional para profundizar la lectura '
        'psicodinámica contemporánea del caso (teoría del apego, mecanismos de defensa, '
        'mentalización, organización del carácter y psicología del self), sin recurrir a '
        'categorías del modelo estructural clásico ni a la técnica interpretativa propia '
        'del psicoanálisis freudiano. Su diligenciamiento queda a criterio del profesional '
        'supervisor y antecede la impresión diagnóstica del bloque 9 y el plan terapéutico '
        'del bloque 10 del formato oficial.', styles['Nota'],
    ))
    story.append(Spacer(1, 12))

    story.append(Paragraph('Información general', styles['Subtitulo']))
    story.append(bloque_identificacion_paciente(nombre_completo, [
        ('Tipo de Documento de Identidad:', tipo_doc_desc.title()),
        ('Número de Documento de Identidad:', paciente.get('numero_documento')),
        ('Fecha de nacimiento:', paciente.get('fecha_nacimiento')),
        ('Edad actual:', str(ampliacion.get('edad_actual') or '')),
    ], styles))

    story.append(Spacer(1, 10))
    story.append(Paragraph('1. Vínculos tempranos, apego y escena familiar', styles['Subtitulo']))
    story.append(Paragraph('1.1 Vínculo primario y apego', styles['EtiquetaTabla']))
    story.append(Paragraph(_texto(ampliacion.get('vinculo_apego_calidad')), styles['Cuerpo']))
    tipo_apego_txt = TIPO_APEGO_LABEL.get(ampliacion.get('tipo_apego'), '—')
    story.append(Paragraph(f"Tipo de apego que se infiere: {tipo_apego_txt}", styles['Cuerpo']))
    story.append(Paragraph(f"Evidencia: {_texto(ampliacion.get('tipo_apego_evidencia'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Separaciones, pérdidas o rupturas tempranas significativas: {_texto(ampliacion.get('separaciones_perdidas_tempranas'))}", styles['Cuerpo']))
    story.append(Paragraph('1.2 Escena familiar', styles['EtiquetaTabla']))
    story.append(Paragraph(f"Lugar entre hermanos y rivalidad/alianza fraterna: {_texto(ampliacion.get('escena_familiar_hermanos'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Mitos, secretos o guiones familiares relevantes: {_texto(ampliacion.get('escena_familiar_mitos'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Patrones transgeneracionales: {_texto(ampliacion.get('escena_familiar_patrones_transgeneracionales'))}", styles['Cuerpo']))

    story.append(Spacer(1, 10))
    story.append(Paragraph('2. Duelos y pérdidas significativas', styles['Subtitulo']))
    story.append(Paragraph(f"Pérdidas significativas a lo largo de la vida: {_texto(ampliacion.get('duelos_perdidas_significativas'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Grado de elaboración y manifestaciones de duelo no resuelto: {_texto(ampliacion.get('duelos_elaboracion'))}", styles['Cuerpo']))

    story.append(Spacer(1, 10))
    story.append(Paragraph('3. Mecanismos de defensa', styles['Subtitulo']))
    story.append(Paragraph(f"Seleccionados: {_mecanismos_texto(ampliacion.get('mecanismos_defensa'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Observaciones: {_texto(ampliacion.get('mecanismos_defensa_observaciones'))}", styles['Cuerpo']))

    story.append(Spacer(1, 10))
    story.append(Paragraph('4. Mentalización y función reflexiva', styles['Subtitulo']))
    story.append(Paragraph(f"Reconocer y nombrar sus propios estados emocionales: {_texto(ampliacion.get('mentalizacion_reconocer_propios'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Atribuir estados mentales a los demás: {_texto(ampliacion.get('mentalizacion_atribuir_demas'))}", styles['Cuerpo']))
    nivel_reflexivo_txt = FUNCION_REFLEXIVA_LABEL.get(ampliacion.get('funcion_reflexiva_nivel'), '—')
    story.append(Paragraph(f"Nivel global de función reflexiva estimado: {nivel_reflexivo_txt}", styles['Cuerpo']))
    story.append(Paragraph(f"Justificación clínica: {_texto(ampliacion.get('funcion_reflexiva_justificacion'))}", styles['Cuerpo']))

    story.append(Spacer(1, 10))
    story.append(Paragraph('5. Organización del carácter', styles['Subtitulo']))
    organizacion_txt = ORGANIZACION_CARACTER_LABEL.get(ampliacion.get('organizacion_caracter'), '—')
    if ampliacion.get('organizacion_caracter') == 'otro' and ampliacion.get('organizacion_caracter_otro_texto'):
        organizacion_txt = f"Otro: {ampliacion.get('organizacion_caracter_otro_texto')}"
    story.append(Paragraph(f"Hipótesis de organización caracterológica predominante: {organizacion_txt}", styles['Cuerpo']))
    story.append(Paragraph(f"Evidencia que sustenta la hipótesis: {_texto(ampliacion.get('organizacion_caracter_evidencia'))}", styles['Cuerpo']))

    story.append(Spacer(1, 10))
    story.append(Paragraph('6. Regulación del self y la autoestima', styles['Subtitulo']))
    story.append(Paragraph(f"Estabilidad de la autoestima ante la crítica o el fracaso: {_texto(ampliacion.get('self_estabilidad_autoestima'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Necesidad de reconocimiento o admiración externa: {_texto(ampliacion.get('self_necesidad_reconocimiento'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Autorregulación emocional ante la frustración narcisista: {_texto(ampliacion.get('self_autorregulacion_emocional'))}", styles['Cuerpo']))

    story.append(Spacer(1, 10))
    story.append(Paragraph('7. Tipos de resistencia y encuadre terapéutico propuesto', styles['Subtitulo']))
    story.append(Paragraph(f"Ello (satisfacción del instinto): {_texto(ampliacion.get('resistencia_ello_satisfaccion'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Yo (ganancias secundarias de enfermedad): {_texto(ampliacion.get('resistencia_yo_ganancias'))}", styles['Cuerpo']))
    story.append(Paragraph(f"Ello (necesidad de autocastigo y culpa): {_texto(ampliacion.get('resistencia_ello_autocastigo'))}", styles['Cuerpo']))
    encuadre_txt = ENCUADRE_LABEL.get(ampliacion.get('encuadre_propuesto'), '—')
    story.append(Paragraph(f"Encuadre propuesto: {encuadre_txt}", styles['Cuerpo']))
    story.append(Paragraph(f"Frecuencia propuesta: {ampliacion.get('frecuencia_propuesta') or '—'}", styles['Cuerpo']))
    story.append(Paragraph(f"Duración estimada del proceso: {ampliacion.get('duracion_estimada') or '—'}", styles['Cuerpo']))

    story.append(Spacer(1, 14))
    story.append(tabla_firma_profesional(ampliacion, styles))

    doc.build(story)
    buffer.seek(0)
    return buffer
