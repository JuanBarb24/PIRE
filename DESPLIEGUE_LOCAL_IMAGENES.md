# Despliegue local de PIRE con DICOM y FHIR

Este entorno es de prueba y utiliza pacientes e imágenes sintéticos. `compose.local.yml` inicia cinco servicios del mismo proyecto: PostgreSQL de PIRE, Blaze FHIR R4, la aplicación Flask, el receptor DICOM y el worker de sincronización FHIR. Los datos se guardan en volúmenes de Docker. HTTP, Blaze y DICOM se enlazan únicamente a `127.0.0.1` del equipo.

## Requisitos

- Docker Desktop con el motor Linux iniciado y Docker Compose.
- Puertos locales 8000, 8080 y 11112 libres.
- PowerShell en `C:\Users\Aurik3\Desktop\pire\PIRE-PISCOLOG-A`.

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

PIRE: `http://127.0.0.1:8000/login`. Blaze de prueba: `http://127.0.0.1:8080/fhir/metadata`. Receptor DICOM: `127.0.0.1:11112`, Called AE `PIRE_DICOM`, Calling AE permitido `LOCALTEST`.

## Crear usuario y paciente de prueba

```powershell
docker compose -f compose.local.yml exec app python -m imagenes.local_bootstrap
```

El comando pide usuario y contraseña (mínimo 10 caracteres), crea un `super_admin` local y un paciente sintético en Blaze con documento `TEST-DICOM-001`. Al escribir la contraseña no aparecen caracteres en pantalla; escríbala y pulse Enter, luego repítala para confirmarla. Si es demasiado corta o no coincide, el comando vuelve a pedirla. No usa credenciales de sandbox ni producción. Inicie sesión en PIRE con ese usuario.

## Enviar un DICOM sintético por el protocolo real

```powershell
docker compose -f compose.local.yml exec app python -m imagenes.sample_sender --host dicom --port 11112 --calling-ae LOCALTEST --called-ae PIRE_DICOM
```

El comando ejecuta C-ECHO y C-STORE y muestra el SOP Instance UID. Luego:

1. Abra `http://127.0.0.1:8000/imagenes` y confirme que el estudio aparece.
2. Abra **Visor** y compruebe imagen, zoom, ventana/nivel y descarga DICOM.
3. En la fila del estudio, escriba `TEST-DICOM-001` en **Documento de paciente en PIRE** y pulse **Revisar paciente**. Compare los datos DICOM y FHIR en la pantalla de revisión y confirme el vínculo. El `PatientID` DICOM del ejemplo es `SAMPLE-POCUS`, así que esta es una asociación manual deliberada.
4. Tras comprobar que el emisor terminó, pulse **Confirmar entrega**. El estudio sintético no anuncia el total de instancias; esta confirmación habilita la publicación clínica.
5. Actualice la lista: la columna FHIR debe indicar `ImagingStudy`. Verifique además en `http://127.0.0.1:8080/fhir/ImagingStudy?_count=10` que existe un recurso con `subject=Patient/<id>` y el `StudyInstanceUID` recibido.
6. Abra la lista desde **Imágenes** en la ficha del paciente o en `/imagenes/pacientes/<id>`.

Si Blaze tarda o falla, el worker reintenta cada 15 segundos. Revise:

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

La configuración incluida es solo local: claves y contraseña conocidas de prueba, puertos enlazados a loopback, Calling AE de ejemplo y DICOM sin TLS. Para usar Butterfly o desplegar en una sandbox compartida se necesita configurar red, certificados, AE, credenciales, volumen y respaldo propios de ese entorno. Este archivo no debe usarse como despliegue de producción.
