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
        'key': 'formato_remision',
        'nombre': 'Formato de remisión',
        'icono': 'bi-send-check',
        'endpoint_guardar': 'psicologia.remision_guardar',
        'template_parcial': 'psicologia/consultas/_anexo_remision.html',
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
