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


def imagen_logo(width=6 * cm, height=None):
    """El logo real es un rectángulo ancho (~1.98:1), no un cuadrado —
    forzar width=height lo comprimía/deformaba y lo hacía ver pequeño.
    Por defecto solo se fija el ancho y la altura se calcula a partir de
    las proporciones reales del archivo, para que nunca se distorsione."""
    if not os.path.exists(LOGO_PATH):
        return None
    if height is None:
        ancho_original, alto_original = ImageReader(LOGO_PATH).getSize()
        height = width * (alto_original / ancho_original)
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


TEXTO_NO_DILIGENCIADO = 'No diligenciado'


def _celda_valor(valor, valor_style):
    """Envuelve `valor` en un Paragraph con el estilo dado — o, si viene
    vacío (None / '' / solo espacios), en un Paragraph con el texto
    "No diligenciado" en cursiva gris, para que ningún espacio del PDF
    quede simplemente en blanco. Si `valor` ya es un flowable (p.ej. una
    Image de firma) se usa tal cual, sin tocarlo."""
    if hasattr(valor, 'wrap'):
        return valor
    texto = str(valor).strip() if valor is not None else ''
    if not texto:
        estilo_vacio = ParagraphStyle(
            f'{valor_style.name}Vacio', parent=valor_style,
            textColor=colors.grey, fontName='Helvetica-Oblique',
        )
        return Paragraph(TEXTO_NO_DILIGENCIADO, estilo_vacio)
    return Paragraph(texto, valor_style)


def tabla_etiqueta_valor(filas, styles, col_widths=(7 * cm, 8 * cm), con_grid=True):
    """`filas` es una lista de (etiqueta, valor_o_flowable). Si el valor ya
    es un flowable (p.ej. una Image de firma) se usa tal cual; si es texto
    se envuelve en un Paragraph. Un valor vacío se muestra como
    "No diligenciado" en vez de quedar en blanco."""
    etiqueta_style = styles['EtiquetaTabla']
    valor_style = styles['ValorTabla']

    filas_tabla = []
    for etiqueta, valor in filas:
        filas_tabla.append([Paragraph(etiqueta, etiqueta_style), _celda_valor(valor, valor_style)])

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


def bloque_identificacion_paciente(nombre_completo, filas, styles, col_widths=(7 * cm, 8 * cm)):
    """Bloque de identificación del paciente en formato de "ficha": el
    nombre destacado como encabezado sobre fondo lila suave, y el resto de
    los datos en una lista limpia (sin cuadrícula, con franjas alternadas
    y separadores suaves) en vez de una tabla de base de datos. `filas` NO
    debe incluir el nombre — ya se muestra como encabezado del bloque.
    Cualquier valor vacío se muestra como "No diligenciado"."""
    ancho_total = col_widths[0] + col_widths[1]

    etiqueta_paciente_style = ParagraphStyle(
        'EtiquetaPaciente', parent=styles['Normal'], fontName='Helvetica-Bold',
        fontSize=7.5, textColor=colors.HexColor('#8a7a97'), leading=9,
    )
    nombre_style = ParagraphStyle(
        'NombrePaciente', parent=styles['Normal'], fontName='Helvetica-Bold',
        fontSize=14, textColor=colors.HexColor('#492564'), leading=17,
    )
    encabezado = Table(
        [[Paragraph('PACIENTE', etiqueta_paciente_style)], [Paragraph(nombre_completo or TEXTO_NO_DILIGENCIADO, nombre_style)]],
        colWidths=[ancho_total],
    )
    encabezado.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#ece5f0')),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (0, 0), 8),
        ('BOTTOMPADDING', (0, 0), (0, 0), 0),
        ('TOPPADDING', (0, 1), (0, 1), 0),
        ('BOTTOMPADDING', (0, 1), (0, 1), 8),
    ]))

    etiqueta_style = ParagraphStyle(
        'EtiquetaFicha', parent=styles['Normal'], fontName='Helvetica-Bold',
        fontSize=8.5, textColor=colors.HexColor('#625d6b'), leading=11,
    )
    valor_style = ParagraphStyle(
        'ValorFicha', parent=styles['Normal'], fontSize=9.5,
        textColor=colors.HexColor('#2a262e'), leading=12,
    )

    filas_tabla = []
    for etiqueta, valor in filas:
        filas_tabla.append([Paragraph(etiqueta, etiqueta_style), _celda_valor(valor, valor_style)])

    cuerpo = Table(filas_tabla, colWidths=list(col_widths)) if filas_tabla else None
    if cuerpo:
        estilo_cuerpo = [
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]
        if len(filas_tabla) > 1:
            estilo_cuerpo.append(('LINEBELOW', (0, 0), (-1, -2), 0.4, colors.HexColor('#e3daea')))
        for i in range(len(filas_tabla)):
            if i % 2 == 1:
                estilo_cuerpo.append(('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7f4fa')))
        cuerpo.setStyle(TableStyle(estilo_cuerpo))

    filas_contenedor = [[encabezado]] + ([[cuerpo]] if cuerpo else [])
    contenedor = Table(filas_contenedor, colWidths=[ancho_total])
    contenedor.setStyle(TableStyle([
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 0),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#d7c9e3')),
    ]))
    return contenedor


def tabla_firma_persona(nombre, documento, firma_imagen, firmado_en, styles):
    """Bloque de firma genérico (nombre, documento, trazo dibujado con el
    mouse o texto de respaldo, fecha/hora) — reutilizado tanto por los
    anexos que firma el profesional autenticado (tabla_firma_profesional)
    como por los que firma el paciente (p.ej. Consentimiento informado)."""
    firmado_en_txt = firmado_en.strftime('%Y-%m-%d %H:%M') if firmado_en and not isinstance(firmado_en, str) else (firmado_en or '')
    trazo = imagen_firma(firma_imagen)
    valor_firma = trazo if trazo else f"Firmado electrónicamente por {nombre or ''}"

    return tabla_etiqueta_valor([
        ('NOMBRES Y APELLIDOS:', nombre),
        ('NÚMERO DE DOCUMENTO DE IDENTIFICACIÓN:', documento),
        ('FIRMA:', valor_firma),
        ('FECHA Y HORA:', firmado_en_txt),
    ], styles, con_grid=False)


def tabla_firma_profesional(anexo, styles):
    """Bloque de firma del profesional — ver tabla_firma_persona. Se
    mantiene esta envoltura para no tocar cada *_pdf.py que ya la usa."""
    return tabla_firma_persona(
        anexo.get('firmado_por_nombre'), anexo.get('firmado_por_documento'),
        anexo.get('firma_imagen'), anexo.get('firmado_en'), styles,
    )
