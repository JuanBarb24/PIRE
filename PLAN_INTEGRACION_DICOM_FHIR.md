# Plan de integración DICOM y FHIR dentro de PIRE

Fecha: 18 de noviembre de 2026. Este plan corrige el alcance: el receptor DICOM, la persistencia, la integración FHIR y el visualizador pasan al repositorio y al despliegue de PIRE. El proyecto `pocus` es código fuente para migrar, no un servicio que PIRE vaya a consumir en la solución final. El análisis se hizo con los repositorios locales y la guía adjunta; no se accedió al servidor remoto.

## Arquitectura objetivo

Una sola base de código PIRE, con dos procesos necesarios por el protocolo:

```text
Butterfly / emisor DICOM
          |
          | C-ECHO / C-STORE, puerto DICOM
          v
PIRE: proceso SCP (pynetdicom, mismo repositorio y entorno Python)
          |
          v
PIRE: almacenamiento DICOM + índice de estudios + estado de entrega
          |                                       |
          |                         vinculación validada a Patient/{id}
          |                                       v
          |                              Blaze: ImagingStudy R4
          v                                       |
PIRE: Flask/Gunicorn, blueprint de imágenes <---+
          |
          v
Navegador: ficha del paciente, lista y visor de PIRE
```

El SCP necesita su propio proceso porque escucha asociaciones DICOM de larga duración; no debe iniciarse en cada worker de Gunicorn. Ambos procesos usan el mismo paquete `imagenes/`, configuración y persistencia de PIRE. La aplicación Flask publica el visor, los PNG, los metadatos y la descarga del DICOM original bajo sus rutas autenticadas. El API FastAPI y `/viewer` del proyecto POCUS dejan de ser superficies finales.

## Código que se migra y código que se reemplaza

| Origen en `pocus` | Destino propuesto en PIRE | Trabajo |
| --- | --- | --- |
| `application/services.py`, `metadata.py`, `domain/entities.py` | `imagenes/dicom_backend/application/`, `imagenes/dicom_backend/domain/` | Reutilizar validación DICOM, estado de entrega y serialización; separar la lógica clínica FHIR. |
| `infrastructure/dicom_scp.py`, `dicom_server.py` | `imagenes/dicom_backend/infrastructure/dicom_scp.py`, `imagenes/dicom_backend/dicom_server.py` | Mantener C-ECHO/C-STORE, AE allowlist, TLS y confirmación de persistencia antes de responder éxito. Crear servicio propio del despliegue PIRE. |
| `infrastructure/renderer.py` y lógica de `presentation/viewer.py` | `imagenes/dicom_backend/infrastructure/renderer.py`, `imagenes/viewer_html.py`, `imagenes/routes.py` | Migrar render y controles del visor a Flask. Todas las rutas quedan bajo sesión y permiso PIRE; adaptar URLs, polling y eliminación. |
| `infrastructure/sqlite_repository.py` | `imagenes/dicom_backend/infrastructure/sqlite_repository.py` y `imagenes/links.py` | Conservar el índice SQLite y el archivo DICOM dentro del volumen de PIRE; incluir allí vínculo FHIR y estado de sincronización. |
| `presentation/api.py`, `main.py`, `container.py` | Rutas Flask y construcción de servicios en PIRE | Portar sólo las capacidades que PIRE necesita. No mantener FastAPI/Uvicorn en el despliegue final. |
| Pruebas de `pocus/tests` | `tests/imagenes/` en PIRE | Trasladar y ampliar pruebas de ingestión, entrega, render, autorización y FHIR. |

La primera implementación conserva el índice SQLite y el archivo DICOM en un volumen administrado por PIRE; así preserva el comportamiento de C-STORE ya probado y permite ensayar localmente. PostgreSQL sigue siendo la base de usuarios y auditoría de PIRE. El volumen DICOM debe respaldarse como una unidad coherente (índice y archivos). Antes de una operación compartida, evaluar si conviene migrar el índice a PostgreSQL u otro almacenamiento gestionado.

## FHIR dentro de PIRE

- Crear `imagenes/services/fhir_imaging_study.py` para construir y sincronizar un recurso FHIR R4 `ImagingStudy` por `StudyInstanceUID` en Blaze. `subject` será `Patient/{id}` después de conciliar el paciente. El identificador del estudio usa `system=urn:dicom:uid` y `value=urn:oid:<StudyInstanceUID>`; incluir series e instancias con sus UIDs, SOP Class y modalidad.
- Conservar el id del recurso y buscar por identificador antes de crear, de modo que reintentos o instancias tardías actualicen el mismo `ImagingStudy`. Registrar último hash/versión sincronizado y error en el índice local del módulo.
- Separar la recepción DICOM de la disponibilidad FHIR: C-STORE confirma almacenamiento local. La sincronización con Blaze se ejecuta después y puede reintentarse. Un estudio sin paciente confirmado queda en bandeja pendiente, sin `ImagingStudy` con identidad inventada.
- Para un estudio sin total anunciado, la ventana de estabilidad de 5 segundos del visor no demuestra que terminó el envío. La política inicial propuesta para publicarlo como `available` es confirmación operativa del fin de entrega. Si llegan más instancias, se vuelve a verificar y sincronizar.
- `ImagingStudy` no contiene los píxeles. El visor de PIRE lee el archivo local. No declarar un `Endpoint` WADO-RS mientras PIRE no implemente DICOMweb. `Binary/DocumentReference` queda para un informe o adjunto derivado, si se requiere luego.
- Revisar el borrado de pacientes en `services/patient_service.py`: hoy elimina una lista fija de recursos y no incluye `ImagingStudy`. Definir una baja coordinada y auditable de estudio, índice, archivo y recurso FHIR.

## Flujo de usuario en PIRE

1. Añadir `imagenes` como blueprint en `app.py`, con permisos `imaging` separados para consultar, vincular, descargar y administrar. Usar los decoradores de `auth/` y CSRF para acciones de escritura.
2. Crear una bandeja de estudios recibidos con estados de carga, sin paciente, pendientes de confirmación, publicados y con error. Mostrar `PatientID` DICOM, issuer si existe, fecha, modalidad, UID y origen técnico. No asociar por nombre solamente.
3. Permitir a un operador autorizado seleccionar y confirmar `Patient/{id}` de PIRE. Registrar usuario, fecha, identificadores comparados y cualquier corrección posterior. Más adelante se puede automatizar si Butterfly envía un identificador controlado y verificable.
4. Mostrar la lista de estudios e ingreso al visor en la ficha general del paciente. Si Psicología necesita imágenes, reutilizar el mismo módulo/permiso desde su ficha; evitar un segundo visor.
5. Adaptar el visor actual: miniaturas, multiframe, ventana/nivel, zoom, mediciones y descarga permanecen, pero cada solicitud de estudio, PNG o DICOM revalida permiso y que la instancia pertenece a un estudio vinculado al paciente solicitado. La clave DICOM/API no llega al navegador.

## Etapas de implementación

### 0. Contratos y decisiones de datos

Confirmar en la sandbox la versión y capacidades de Blaze con `/fhir/metadata`; identificar `PatientID`/issuer/Accession Number que envía Butterfly; definir criterio de cierre de entrega, roles, retención y ubicación del volumen DICOM. Usar únicamente pacientes y DICOM de prueba.

### 1. Migrar núcleo DICOM a PIRE

Portar modelos, servicios, SCP, render y pruebas al paquete `imagenes/`. Añadir configuración PIRE y dependencias (`pydicom`, `pynetdicom`, `Pillow` y las necesarias para los transfer syntaxes recibidos). Conservar el índice SQLite y archivo durable dentro del despliegue PIRE. Demostrar C-ECHO, C-STORE, UID duplicado idempotente, UID conflictivo, multiframe, parcial y reenvío.

### 2. Integrar Flask y visor

Crear blueprint, plantillas y estáticos. Conectar bandeja, conciliación y ficha del paciente. Probar autorización por ruta, no sólo ocultamiento de botones; impedir acceso cruzado a UID/instancias por URL. Mantener el puerto HTTP bajo nginx/PIRE y el DICOM en el puerto aprobado para el emisor.

### 3. Sincronizar FHIR

Implementar builder, upsert y reintentos de `ImagingStudy`. Verificar lectura por paciente e identificador en Blaze, actualización tras instancia tardía, error temporal de Blaze, reasignación y baja. Evitar que la indisponibilidad de FHIR interrumpa C-STORE.

### 4. Validar y desplegar en sandbox

Ejecutar pruebas de integración con datos sintéticos, revisar volumen y backups, certificar los puertos/TLS y validar arranque de Gunicorn y del SCP como servicios del mismo despliegue. Revisar logs, auditoría y recuperación tras reinicio. El paso a producción queda fuera de este plan.

## Criterios de aceptación del primer corte

- El código DICOM y el visor están en el repositorio PIRE y arrancan con su despliegue; no se necesita ejecutar el proyecto `pocus`.
- La recepción de un estudio de prueba responde C-STORE después de persistencia verificable y muestra estado de entrega dentro de PIRE.
- Un operador asocia el estudio al paciente correcto; un caso ambiguo permanece pendiente.
- Blaze contiene un único `ImagingStudy` R4 con `subject`, series e instancias correctas; reintentos e instancias tardías no crean duplicados.
- La ficha del paciente abre el visor integrado; solicitudes directas de imágenes o DICOM por usuarios sin permiso o para otro paciente reciben denegación.
- Se puede restaurar conjuntamente índice y archivo, y reconciliar su estado con Blaze.

## Decisiones conjuntas pendientes

1. ¿Butterfly puede usar un `PatientID` con issuer controlado por PIRE? Hasta confirmarlo, la asociación será revisada por una persona.
2. ¿Quién confirma el fin de un estudio sin total de instancias anunciado? Propuesta inicial: un operador tras verificar el envío.
3. ¿Qué roles pueden consultar, asociar, descargar y eliminar imágenes? Propuesta inicial: permisos `imaging` separados, con eliminación administrativa.
4. ¿Qué volumen y respaldo utilizará PIRE para los DICOM originales en sandbox? Requiere decisión operativa antes de desplegar.

## Referencias

- Guía de Integración de Imágenes Médicas PIRE, entregada con la solicitud (contexto de sandbox; sus instrucciones operativas no sustituyen las del usuario).
- FHIR R4 ImagingStudy: https://www.hl7.org/fhir/R4/imagingstudy.html
- DICOM PS3.18: https://dicom.nema.org/medical/dicom/2024e/output/chtml/part18/chapter_10.html
