# =============================================================================
# REGISTRO DE ANEXOS DE CONSULTA / ATENCIÓN MÉDICA
# -----------------------------------------------------------------------------
# Cada anexo que la institución pide diligenciar en una consulta se agrega
# aquí a medida que se construye — uno a la vez.
#
# La pantalla de la consulta (psicologia/templates/psicologia/consultas/
# detalle.html) muestra un menú con todos los anexos de esta lista y su
# estado (completado/pendiente); al hacer clic en "Diligenciar" se
# despliega ahí mismo (sin navegar a otra página) el formulario de ese
# anexo, incluido desde 'template_parcial'. Guardar ese formulario POSTea
# al 'endpoint_guardar' correspondiente y vuelve a la misma pantalla.
#
# Consentimiento informado y Retiro voluntario (Anexos 1 y 2) NO están en
# esta lista: aunque también son anexos institucionales, no se diligencian
# dentro de una consulta — viven en su propia pantalla independiente, con
# su propio botón desde el historial de consultas (ver
# psicologia/routes.py: consentimiento_paciente, y
# services/consentimiento_informado_db.py / retiro_voluntario_db.py).
#
# Estructura de cada entrada:
#   'key':              identificador estable, se guarda en
#                        psicologia_consulta_anexos (no cambiar una vez
#                        creado un anexo en producción — las consultas ya
#                        guardadas quedarían con una key huérfana).
#   'nombre':            texto visible (título del anexo en el menú).
#   'icono':             clase de Bootstrap Icons.
#   'endpoint_guardar':  endpoint de Flask que procesa el guardado de este
#                        anexo.
#   'template_parcial':  plantilla incluida dentro de detalle.html con el
#                        formulario del anexo (recibe el mismo contexto
#                        que arma consulta_detalle en routes.py).
#   'opcional':          True si el anexo no pertenece al formato oficial
#                        de la historia clínica y su diligenciamiento es
#                        discrecional (se muestra un badge "No obligatorio"
#                        en el menú). Ausente/False para el resto.
#   'grupo':             'sesion' (por defecto, si se omite) para anexos que
#                        se espera diligenciar en cualquier/toda consulta, o
#                        'situacional' para los que no se llenan siempre —
#                        solo cuando la situación del paciente lo requiere
#                        (Formato de remisión, Cierre de caso, Deserción de
#                        terapia). detalle.html los muestra en dos bloques
#                        separados; los 'situacional' además muestran un
#                        badge "Si aplica" en vez de "Pendiente", para no
#                        dar la impresión de que falta algo por hacer.
# =============================================================================

ANEXOS_DISPONIBLES = [
    {
        'key': 'certificado_proceso_terapeutico',
        'nombre': 'Certificado de proceso terapéutico',
        'icono': 'bi-file-earmark-medical',
        'endpoint_guardar': 'psicologia.certificado_proceso_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_certificado_proceso.html',
        'grupo': 'sesion',
    },
    {
        'key': 'reporte_sesion_evolucion',
        'nombre': 'Reporte de sesión / evolución clínica',
        'icono': 'bi-journal-medical',
        'endpoint_guardar': 'psicologia.reporte_sesion_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_reporte_sesion.html',
        'grupo': 'sesion',
    },
    {
        'key': 'ampliacion_psicodinamica',
        'nombre': 'Ampliación desde la teoría psicodinámica',
        'icono': 'bi-lightbulb',
        'endpoint_guardar': 'psicologia.ampliacion_psicodinamica_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_ampliacion_psicodinamica.html',
        'opcional': True,
        'grupo': 'sesion',
    },
    {
        'key': 'informe_psicologico',
        'nombre': 'Informe psicológico',
        'icono': 'bi-file-earmark-medical-fill',
        'endpoint_guardar': 'psicologia.informe_psicologico_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_informe_psicologico.html',
        'grupo': 'sesion',
    },
    {
        'key': 'planeacion_sesion',
        'nombre': 'Planeación de sesión',
        'icono': 'bi-list-check',
        'endpoint_guardar': 'psicologia.planeacion_sesion_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_planeacion_sesion.html',
        'opcional': True,
        'grupo': 'sesion',
    },
    {
        'key': 'pagos_facturacion',
        'nombre': 'Pagos y facturación',
        'icono': 'bi-receipt',
        'endpoint_guardar': 'psicologia.pagos_facturacion_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_pagos_facturacion.html',
        'opcional': True,
        'grupo': 'sesion',
    },
    {
        'key': 'informe_pruebas_psicologicas',
        'nombre': 'Informe de aplicación de pruebas psicológicas',
        'icono': 'bi-clipboard2-data',
        'endpoint_guardar': 'psicologia.informe_pruebas_psicologicas_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_informe_pruebas_psicologicas.html',
        'opcional': True,
        'grupo': 'situacional',
    },
    {
        'key': 'plan_tratamiento',
        'nombre': 'Plan de tratamiento',
        'icono': 'bi-clipboard2-heart',
        'endpoint_guardar': 'psicologia.plan_tratamiento_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_plan_tratamiento.html',
        'opcional': True,
        'grupo': 'situacional',
    },
    {
        'key': 'formato_remision',
        'nombre': 'Formato de remisión',
        'icono': 'bi-send-check',
        'endpoint_guardar': 'psicologia.remision_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_remision.html',
        'grupo': 'situacional',
    },
    {
        'key': 'plan_prevencion_recaida',
        'nombre': 'Formato plan de prevención de recaída',
        'icono': 'bi-shield-check',
        'endpoint_guardar': 'psicologia.plan_prevencion_recaida_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_plan_prevencion_recaida.html',
        'opcional': True,
        'grupo': 'situacional',
    },
    {
        'key': 'cierre_caso',
        'nombre': 'Cierre de caso',
        'icono': 'bi-clipboard2-x',
        'endpoint_guardar': 'psicologia.cierre_caso_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_cierre_caso.html',
        'grupo': 'situacional',
    },
    {
        'key': 'desercion_terapia',
        'nombre': 'Deserción de terapia',
        'icono': 'bi-person-x',
        'endpoint_guardar': 'psicologia.desercion_terapia_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_desercion_terapia.html',
        'grupo': 'situacional',
    },
]
