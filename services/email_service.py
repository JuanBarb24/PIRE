# =============================================================================
# EMAIL SERVICE
# -----------------------------------------------------------------------------
# Envío de correo transaccional (por ahora, solo el enlace + código OTP de
# la firma de consentimiento). Usa AWS SES vía boto3 si SES_SENDER_EMAIL
# está configurado en el entorno.
#
# Recomendado en producción: adjuntar a esta instancia EC2 un IAM role con
# permiso ses:SendEmail (sin llaves de acceso estáticas — boto3 las toma
# automáticamente del rol de la instancia). Falta por hacer:
#   1. Verificar el dominio o el remitente en AWS SES.
#   2. Adjuntar el IAM role con ses:SendEmail a esta instancia (o exportar
#      AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY si no se usa IAM role).
#   3. Definir SES_SENDER_EMAIL (y SES_REGION si no es us-east-1) en
#      /etc/pire/db.env.
#
# Mientras eso no esté configurado, cae a registrar el contenido del
# correo en el logger de la aplicación — así el flujo completo de firma se
# puede probar ya mismo sin esperar a tener SES verificado.
# =============================================================================

import os

from utils.logger import AppLogger

SES_SENDER_EMAIL = os.environ.get('SES_SENDER_EMAIL')
SES_REGION = os.environ.get('SES_REGION', 'us-east-1')


def _enviar_por_ses(destinatario, asunto, cuerpo_texto):
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    cliente = boto3.client('ses', region_name=SES_REGION)
    try:
        cliente.send_email(
            Source=SES_SENDER_EMAIL,
            Destination={'ToAddresses': [destinatario]},
            Message={
                'Subject': {'Data': asunto, 'Charset': 'UTF-8'},
                'Body': {'Text': {'Data': cuerpo_texto, 'Charset': 'UTF-8'}},
            },
        )
        return True
    except (BotoCoreError, ClientError) as e:
        AppLogger.log_error(e, 'email_service._enviar_por_ses')
        return False


def enviar_correo(destinatario, asunto, cuerpo_texto):
    """Envía un correo transaccional. Devuelve True si se envió (o se
    registró en el fallback de desarrollo), False si SES estaba
    configurado pero el envío falló."""
    if not SES_SENDER_EMAIL:
        AppLogger.log_security_event(
            'EMAIL_FALLBACK_LOG',
            details=(
                f"SES no configurado (falta SES_SENDER_EMAIL en el entorno). "
                f"Destinatario: {destinatario} | Asunto: {asunto} | Cuerpo: {cuerpo_texto}"
            )
        )
        return True

    try:
        import boto3  # noqa: F401 -- valida que boto3 esté instalado en el venv
    except ImportError:
        AppLogger.log_error(
            "boto3 no está instalado en el venv; agréguelo a requirements.txt "
            "e instálelo antes de configurar SES_SENDER_EMAIL.",
            'email_service.enviar_correo'
        )
        return False

    return _enviar_por_ses(destinatario, asunto, cuerpo_texto)
