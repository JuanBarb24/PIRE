# =============================================================================
# UTILIDADES COMPARTIDAS PARA PDF DE ANEXOS DE CONSULTA / ATENCIÓN MÉDICA
# -----------------------------------------------------------------------------
# Piezas comunes a todos los anexos generados con reportlab (logo, estilos
# de texto, tabla de etiqueta/valor, traducción de tipo de documento,
# incrustar la firma dibujada con el mouse) — para no repetirlas en cada
# módulo *_pdf.py de un anexo nuevo.
# =============================================================================

import base64
import os
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, Paragraph, Table, TableStyle

LOGO_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'psicologia', 'static', 'img', 'logo_psicologia_morado.png')

TIPO_DOCUMENTO_DESCRIPTIVO = {
    'CC': 'cédula de ciudadanía', 'TI': 'tarjeta de identidad', 'CE': 'cédula de extranjería',
    'PA': 'pasaporte', 'RC': 'registro civil', 'MS': 'documento de identificación',
    'AS': 'documento de identificación', 'PPT': 'permiso de protección temporal',
}


def imagen_logo(width=3.5 * cm, height=3.5 * cm):
    if not os.path.exists(LOGO_PATH):
        return None
    img = Image(LOGO_PATH, width=width, height=height)
    img.hAlign = 'CENTER'
    return img


def imagen_firma(data_url, max_width=6 * cm, max_height=2.2 * cm):
    """Decodifica el trazo de firma dibujado con el mouse (data URL PNG en
    base64) a un flowable Image de reportlab, escalado para caber en el
    recuadro sin deformarse. Devuelve None si no hay firma guardada o si
    no se puede decodificar."""
    if not data_url:
        return None
    try:
        _, b64data = data_url.split(',', 1) if ',' in data_url else (None, data_url)
        raw = base64.b64decode(b64data)
        buffer = BytesIO(raw)
        ancho_original, alto_original = ImageReader(buffer).getSize()
        buffer.seek(0)
        escala = min(max_width / ancho_original, max_height / alto_original)
        return Image(buffer, width=ancho_original * escala, height=alto_original * escala)
    except Exception:
        return None


def estilos_base():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle('TituloCert', parent=styles['Heading1'], alignment=TA_CENTER, textColor=colors.HexColor('#5b2a86')))
    styles.add(ParagraphStyle('Cuerpo', parent=styles['Normal'], alignment=TA_JUSTIFY, spaceAfter=8, leading=14))
    styles.add(ParagraphStyle('Subtitulo', parent=styles['Heading3'], textColor=colors.HexColor('#5b2a86'), spaceBefore=10, spaceAfter=4))
    styles.add(ParagraphStyle('Nota', parent=styles['Normal'], fontSize=8, textColor=colors.grey, spaceBefore=10))
    styles.add(ParagraphStyle('EtiquetaTabla', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, leading=11))
    styles.add(ParagraphStyle('ValorTabla', parent=styles['Normal'], fontSize=9, leading=11))
    return styles


def tabla_etiqueta_valor(filas, styles, col_widths=(7 * cm, 8 * cm), con_grid=True):
    """`filas` es una lista de (etiqueta, valor_o_flowable). Si el valor ya
    es un flowable (p.ej. una Image de firma) se usa tal cual; si es texto
    se envuelve en un Paragraph."""
    etiqueta_style = styles['EtiquetaTabla']
    valor_style = styles['ValorTabla']

    filas_tabla = []
    for etiqueta, valor in filas:
        celda_valor = valor if hasattr(valor, 'wrap') else Paragraph(str(valor) if valor else '', valor_style)
        filas_tabla.append([Paragraph(etiqueta, etiqueta_style), celda_valor])

    tabla = Table(filas_tabla, colWidths=list(col_widths))
    estilo = [
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6 if con_grid else 0),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]
    if con_grid:
        estilo.append(('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')))
    tabla.setStyle(TableStyle(estilo))
    return tabla


def tabla_firma_profesional(anexo, styles):
    """Bloque de firma del profesional (nombre, documento, trazo dibujado
    con el mouse o texto de respaldo, fecha/hora) — reutilizado por todos
    los anexos que firma el profesional autenticado."""
    firmado_en = anexo.get('firmado_en')
    firmado_en_txt = firmado_en.strftime('%Y-%m-%d %H:%M') if firmado_en and not isinstance(firmado_en, str) else (firmado_en or '')
    trazo = imagen_firma(anexo.get('firma_imagen'))
    valor_firma = trazo if trazo else f"Firmado electrónicamente por {anexo.get('firmado_por_nombre') or ''}"

    return tabla_etiqueta_valor([
        ('NOMBRES Y APELLIDOS:', anexo.get('firmado_por_nombre')),
        ('NÚMERO DE DOCUMENTO DE IDENTIFICACIÓN:', anexo.get('firmado_por_documento')),
        ('FIRMA:', valor_firma),
        ('FECHA Y HORA:', firmado_en_txt),
    ], styles, con_grid=False)
