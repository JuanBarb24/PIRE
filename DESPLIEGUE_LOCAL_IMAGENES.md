# Despliegue local de PIRE con DICOM y FHIR

Este entorno es de prueba y utiliza pacientes e imágenes sintéticos. `compose.local.yml` inicia cinco servicios del mismo proyecto: PostgreSQL de PIRE, Blaze FHIR R4, la aplicación Flask, el receptor DICOM y el worker de sincronización FHIR. Los datos se guardan en volúmenes de Docker. HTTP, Blaze y DICOM se enlazan únicamente a `127.0.0.1` del equipo.

## Requisitos

- Docker Desktop con el motor Linux iniciado y Docker Compose.
- Puertos locales 8000, 8080 y 11112 libres.
- PowerShell en `C:\Users\Aurik3\Desktop\pire\PIRE-PISCOLOG-A`.
- Para DICOM-TLS, los archivos de certificado y clave que corresponden a la conexión configurada en Butterfly Cloud deben estar en `certs/Butterfly_SCP_Cert.pem` y `certs/Butterfly_SCP_Key.pem` antes de iniciar el servicio `dicom`.

## Arranque

```powershell
cd 'C:\Users\Aurik3\Desktop\pire\PIRE-PISCOLOG-A'
docker compose -f compose.local.yml config --quiet
docker compose -f compose.local.yml up --build -d
docker compose -f compose.local.yml ps
```

La primera descarga y compilación puede tomar varios minutos. Si algún servicio no arranca, ver:

```powershell
docker compose -f compose.local.yml logs --tail=100 app dicom fhir-sync blaze postgres
```

PIRE: `http://127.0.0.1:8000/login`. Blaze de prueba: `http://127.0.0.1:8080/fhir/metadata`. Receptor DICOM: `127.0.0.1:11112`, Called AE `POCUS_BACKEND`, Calling AE permitido `LOCALTEST` o `BUTTERFLY`. El servicio DICOM usa el certificado y la clave locales en `certs/` para DICOM-TLS; estos archivos no se incorporan a la imagen ni a Git.

## Conexión DICOM-TLS desde Butterfly Cloud por ngrok

En una ventana PowerShell independiente, mantenga `ngrok tcp 11112` en ejecución. Ngrok mostrará una dirección `tcp://HOST:PUERTO`; use **HOST** y **PUERTO** por separado en Butterfly Cloud. Este es un túnel TCP: la negociación DICOM-TLS termina en el servicio `dicom` de PIRE. El certificado del servidor debe corresponder al SCP Certificate cargado en la conexión de Butterfly.

En **Connectivity → Connections**, abra la conexión DICOM-TLS de PIRE y cambie **SCP Host** al HOST publicado por ngrok. En **Connectivity → Integrations → PACS/VNA**, abra la integración y cambie **SCP Port** al PUERTO publicado. Mantenga **SCU Calling AET** `BUTTERFLY` y **SCP AET** `POCUS_BACKEND`. Guarde la conexión y la integración, luego ejecute **Echo**. Si Echo pasa, envíe un estudio de prueba y revise **Imágenes** en PIRE.

Para consultar la dirección del túnel mientras ngrok está activo:

```powershell
(Invoke-RestMethod http://127.0.0.1:4040/api/tunnels).tunnels | Select-Object public_url
```

Una dirección aleatoria puede cambiar al reiniciar ngrok; en ese caso actualice de nuevo Host y Port en Butterfly. Las direcciones TCP fijas requieren reservar una dirección en ngrok. Esta configuración local debe usarse solo con estudios sintéticos de prueba.

Si **Echo** queda cargando, compare el contador de conexiones de ngrok antes y después de pulsarlo:

```powershell
(Invoke-RestMethod http://127.0.0.1:4040/api/tunnels).tunnels | ForEach-Object { [pscustomobject]@{ PublicUrl=$_.public_url; Connections=$_.metrics.conns.count } }
docker compose -f compose.local.yml logs --tail=80 dicom
```

Si el contador no aumenta, Butterfly aún no está abriendo una conexión hacia el túnel: confirme que Host y Port quedaron guardados en las dos pantallas, que la integración usa la conexión DICOM-TLS correcta y que la organización tiene habilitada esa ruta. Si aumenta pero no aparece `Received Echo Request`, revise el certificado TLS de la conexión. Si Echo funciona y no llegan imágenes, confirme que el estudio de la tablet está finalizado y que su archive tiene asignado este PACS.

## Crear usuario local

```powershell
docker compose -f compose.local.yml exec app python -m imagenes.local_bootstrap
```

El comando pide usuario y contraseña (mínimo 10 caracteres) y crea un `super_admin` local. Al escribir la contraseña no aparecen caracteres en pantalla; escríbala y pulse Enter, luego repítala para confirmarla. Si es demasiado corta o no coincide, el comando vuelve a pedirla. No usa credenciales de sandbox ni producción. Inicie sesión en PIRE con ese usuario.

## Enviar un DICOM sintético por el protocolo real

```powershell
docker compose -f compose.local.yml exec dicom python -m imagenes.sample_sender --host 127.0.0.1 --port 11112 --calling-ae LOCALTEST --called-ae POCUS_BACKEND --tls-ca-cert /app/certs/Butterfly_SCP_Cert.pem --tls-server-name butterflynetwork.com
```

El comando ejecuta C-ECHO y C-STORE y muestra el SOP Instance UID. Luego:

1. Abra `http://127.0.0.1:8000/imagenes` y confirme que el estudio aparece.
2. Espere unos segundos y actualice la lista: **Paciente PIRE** debe mostrar **Ver paciente**. Si no existía un paciente identificable, el worker crea un `Patient` básico en Blaze con el PatientID DICOM, nombre, nacimiento y sexo disponibles.
3. Abra **Visor** y compruebe imagen, zoom, ventana/nivel y descarga DICOM.
4. La columna FHIR debe indicar `ImagingStudy` cuando termine la verificación de los archivos. Verifique además en `http://127.0.0.1:8080/fhir/ImagingStudy?_count=10` que existe un recurso con `subject=Patient/<id>` y el UID DICOM recibido.
5. Abra la lista desde **Imágenes** en la ficha del paciente o en `/imagenes/pacientes/<id>`.

PIRE agrupa las instancias DICOM de la tablet por su StudyInstanceUID internamente. Primero busca un identificador DICOM ya vinculado; luego un documento numérico coincidente; después un único paciente con nombre, nacimiento y sexo compatibles. Si no existe, crea un `Patient` básico y vincula el estudio. Si hay varios candidatos, muestra **Error de vinculación** y evita crear o asociar uno arbitrariamente. El perfil `super_admin` puede usar **Eliminar** en la bandeja para borrar un estudio de prueba; si ya se publicó en FHIR, PIRE elimina primero el `ImagingStudy` correspondiente y después los archivos DICOM.

Cuando coinciden el documento, el nombre completo y el sexo, pero el nacimiento informado por el PACS difiere del registrado en PIRE, el estudio se vincula al paciente existente y aparece **Revisar nacimiento** en la bandeja. Se debe corregir el dato en la fuente que esté equivocada antes de continuar con otros envíos.

Si Blaze tarda o falla, el worker reintenta cada 5 segundos. Revise:

```powershell
docker compose -f compose.local.yml logs --tail=100 fhir-sync
```

## Pruebas rápidas de código

En Windows, para ejecutar las pruebas sin Docker:

```powershell
uv venv --python 3.12 .venv
uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt pytest
.\.venv\Scripts\python.exe -m pytest tests/imagenes -q
```

También se puede arrancar solo el SCP con `python -m imagenes.dicom_backend.dicom_server` y enviar el ejemplo con `python -m imagenes.sample_sender`, configurando `DATA_DIR`, `DATABASE_PATH`, `DICOM_LISTEN_PORT`, `DICOM_AE_TITLE` y `DICOM_ALLOWED_CALLING_AETS` en el entorno de ambos procesos.

## Detención y datos

```powershell
docker compose -f compose.local.yml down
```

Ese comando conserva los volúmenes para continuar las pruebas. El volumen `dicom-data` contiene tanto los originales DICOM como `index.sqlite3`, incluido el vínculo con pacientes y el estado de sincronización. Respalde ambos juntos si necesita conservar los resultados.

## Alcance de este Compose

La configuración incluida es solo local: claves y contraseña conocidas de prueba, puertos enlazados a loopback y certificado de prueba. Para usar Butterfly con datos clínicos o desplegar en una sandbox compartida se necesita configurar autenticación del emisor, red, certificados, AE, credenciales, volumen y respaldo propios de ese entorno. Este archivo no debe usarse como despliegue de producción.
