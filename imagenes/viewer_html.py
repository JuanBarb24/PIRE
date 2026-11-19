"""Presentación del visor DICOM integrada en PIRE."""

import json
from html import escape

_LANGUAGE_SCRIPT = r"""
<script>
(() => {
    const translations = {
        es: {
            language: 'Idioma', of: 'de', secure_network: 'Red clínica segura', dicom_viewer: 'Visor DICOM',
            platform: 'Plataforma PIRE', footer: 'PIRE · Imágenes médicas',
            study_center: 'Centro de estudios', studies: 'Estudios DICOM', manage_studies: 'Gestiona y revisa estudios ecográficos recibidos.',
            recent_studies: 'Estudios recientes', auto_refresh: 'Actualización automática cada 5 segundos', records: 'registros',
            date: 'Fecha', dicom_prefix: 'Prefijo DICOM', dicom_suffix: 'Sufijo DICOM', patient: 'Paciente', modality: 'Modalidad',
            instances: 'Instancias', action: 'Acción', no_studies: 'No hay estudios recibidos.',
            loading_instances: 'Cargando instancias...', updating_studies: 'Actualizando estudios automáticamente...',
            loading_more: 'Cargando instancias de uno o más estudios...', open_study: 'Abrir estudio',
            requires_resend: 'Requiere reenvío', waiting_instances: 'Esperando instancias', resend_detail: 'El estudio requiere reenvío',
            pending_status: 'Cargando instancias... se habilitará Abrir estudio cuando termine la recepción.',
            temporary_connection: 'Sin conexión temporal con el backend', updated: 'Actualizado',
            clinical_review: 'Revisión clínica', explore_study: 'Explora las imágenes, ajusta la visualización y registra mediciones.',
            connecting: 'Conectando con el backend...', refresh_instances: 'Actualizar instancias', delete_study: 'Eliminar estudio',
            thumbnails: 'Miniaturas del estudio', back_to_studies: 'Volver a estudios', dicom_reception: 'Recepción DICOM',
            incomplete_resend: 'Estudio incompleto: requiere reenvío', loading_study: 'Cargando instancias del estudio',
            auto_update_ready: 'Esta página se actualizará automáticamente cuando termine la recepción.',
            resend_instruction: 'Revisa el estado del envío en Butterfly Cloud y reenvía el estudio al PACS cuando aparezca como fallido o incompleto.',
            waiting_connection: 'Esperando conexión con el backend...', image: 'Imagen', hand: 'Mano', exposure: 'Exposición',
            measure_distance: 'Medir distancia', rectangular_roi: 'ROI rectangular', clear_measurements: 'Limpiar mediciones',
            speed: 'Velocidad', preparing_frames: 'Preparando frames…', single_frame: 'Frame único', buffer: 'Buffer', ready: 'listos',
            previous_frame: 'Frame anterior', next_frame: 'Frame siguiente', play: 'Reproducir', pause: 'Pausar', level: 'Nivel', width: 'Ancho',
            apply_window: 'Aplicar ventana', apply_window_title: 'Aplicar ventana/nivel DICOM', invert: 'Invertir', reset: 'Restablecer',
            series: 'Serie', instance: 'Instancia', frames: 'Frames', download_original: 'Descargar DICOM original',
            patient_without_name: 'Paciente sin nombre', patient_id: 'Patient ID', birth_date: 'Fecha de nacimiento', sex: 'Sexo',
            accession_number: 'Accession Number', image_comments: 'Comentarios de imagen', study_datetime: 'Fecha y hora del estudio',
            study_description: 'Descripción del estudio', series_description: 'Descripción de serie', institution: 'Institución',
            department: 'Departamento', station: 'Estación', received: 'Recibidas', total_current: 'total actual', last_received: 'Última recepción',
            manual_updated: 'Actualizado manualmente', update_failed: 'No se pudo actualizar el estudio.', confirm_delete: '¿Eliminar este estudio y todas sus imágenes DICOM? Esta acción no se puede deshacer.',
            api_prompt: 'Introduce la API key configurada en el archivo .env:', deletion_error: 'No se pudo eliminar el estudio',
            frame_error: 'No se pudo cargar el frame', no_dicom_scale: 'sin escala DICOM', area: 'área'
        },
        en: {
            language: 'Language', of: 'of', secure_network: 'Secure clinical network', dicom_viewer: 'DICOM Viewer',
            platform: 'Plataforma PIRE', footer: 'PIRE · Imágenes médicas',
            study_center: 'Study center', studies: 'DICOM Studies', manage_studies: 'Manage and review received ultrasound studies.',
            recent_studies: 'Recent studies', auto_refresh: 'Automatic refresh every 5 seconds', records: 'records',
            date: 'Date', dicom_prefix: 'DICOM prefix', dicom_suffix: 'DICOM suffix', patient: 'Patient', modality: 'Modality',
            instances: 'Instances', action: 'Action', no_studies: 'No studies received.',
            loading_instances: 'Loading instances...', updating_studies: 'Automatically updating studies...',
            loading_more: 'Loading instances from one or more studies...', open_study: 'Open study',
            requires_resend: 'Resend required', waiting_instances: 'Waiting for instances', resend_detail: 'The study requires resending',
            pending_status: 'Loading instances... Open study will be enabled when reception is complete.',
            temporary_connection: 'Temporary connection to backend unavailable', updated: 'Updated',
            clinical_review: 'Clinical review', explore_study: 'Explore images, adjust viewing, and record measurements.',
            connecting: 'Connecting to backend...', refresh_instances: 'Refresh instances', delete_study: 'Delete study',
            thumbnails: 'Study thumbnails', back_to_studies: 'Back to studies', dicom_reception: 'DICOM reception',
            incomplete_resend: 'Incomplete study: resend required', loading_study: 'Loading study instances',
            auto_update_ready: 'This page will update automatically when reception is complete.',
            resend_instruction: 'Check the delivery status in Butterfly Cloud and resend the study to the PACS when it appears failed or incomplete.',
            waiting_connection: 'Waiting for backend connection...', image: 'Image', hand: 'Pan', exposure: 'Window',
            measure_distance: 'Measure distance', rectangular_roi: 'Rectangular ROI', clear_measurements: 'Clear measurements',
            speed: 'Speed', preparing_frames: 'Preparing frames…', single_frame: 'Single frame', buffer: 'Buffer', ready: 'ready',
            previous_frame: 'Previous frame', next_frame: 'Next frame', play: 'Play', pause: 'Pause', level: 'Level', width: 'Width',
            apply_window: 'Apply window', apply_window_title: 'Apply DICOM window/level', invert: 'Invert', reset: 'Reset',
            series: 'Series', instance: 'Instance', frames: 'Frames', download_original: 'Download original DICOM',
            patient_without_name: 'Unnamed patient', patient_id: 'Patient ID', birth_date: 'Date of birth', sex: 'Sex',
            accession_number: 'Accession Number', image_comments: 'Image comments', study_datetime: 'Study date and time',
            study_description: 'Study description', series_description: 'Series description', institution: 'Institution',
            department: 'Department', station: 'Station', received: 'Received', total_current: 'current total', last_received: 'Last received',
            manual_updated: 'Manually updated', update_failed: 'The study could not be updated.', confirm_delete: 'Delete this study and all its DICOM images? This action cannot be undone.',
            api_prompt: 'Enter the API key configured in the .env file:', deletion_error: 'The study could not be deleted',
            frame_error: 'The frame could not be loaded', no_dicom_scale: 'no DICOM scale', area: 'area'
        }
    };
    let language = localStorage.getItem('pocus-language') || 'es';
    const t = (key) => (translations[language] && translations[language][key]) || translations.es[key] || key;
    function translateStatus(value) {
        if (!value || language === 'es') return value;
        return String(value)
            .replaceAll('recepción DICOM en curso', 'DICOM reception in progress')
            .replace(/esperando (\d+) s de recepción estable/g, 'waiting $1 s for stable reception')
            .replaceAll('recepción estable', 'stable reception')
            .replaceAll('recepción detenida, posible estudio incompleto', 'reception stopped; study may be incomplete')
            .replaceAll('no se recibieron todas las instancias, requiere reenvío', 'not all instances received; resend required')
            .replaceAll('instancias recibidas', 'instances received')
            .replaceAll('Frames íntegros', 'Intact frames')
            .replaceAll('hay archivos incompletos o corruptos, requiere reenvío', 'some files are incomplete or corrupt; resend required')
            .replaceAll('recibidas', 'received');
    }
    function translatePage() {
        document.documentElement.lang = language;
        const page = document.body;
        if (page?.dataset.pageTitleEs) {
            document.title = language === 'en' ? page.dataset.pageTitleEn : page.dataset.pageTitleEs;
        }
        document.querySelectorAll('[data-i18n]').forEach((element) => {
            element.textContent = t(element.dataset.i18n);
        });
        document.querySelectorAll('[data-i18n-aria-label]').forEach((element) => {
            element.setAttribute('aria-label', t(element.dataset.i18nAriaLabel));
        });
        document.querySelectorAll('[data-i18n-title]').forEach((element) => {
            element.setAttribute('title', t(element.dataset.i18nTitle));
        });
        document.querySelectorAll('[data-i18n-status]').forEach((element) => {
            element.textContent = translateStatus(element.dataset.statusText || element.textContent);
        });
        document.querySelectorAll('[data-i18n-count]').forEach((element) => {
            element.textContent = `${element.dataset.count} ${t('records')}`;
        });
        document.querySelectorAll('[data-language]').forEach((button) => {
            const active = button.dataset.language === language;
            button.classList.toggle('active', active);
            button.setAttribute('aria-pressed', String(active));
        });
        window.dispatchEvent(new CustomEvent('pocus-languagechange', {detail: {language}}));
    }
    function setLanguage(nextLanguage) {
        if (!translations[nextLanguage] || nextLanguage === language) return;
        language = nextLanguage;
        localStorage.setItem('pocus-language', language);
        translatePage();
    }
    window.PocusI18n = {t, getLanguage: () => language, setLanguage, translatePage, translateStatus};
    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('[data-language]').forEach((button) => {
            button.addEventListener('click', () => setLanguage(button.dataset.language));
        });
        translatePage();
    });
})();
</script>
"""


def _study_action(status: dict) -> str:
    """Renderiza enlace solo cuando el backend confirmó que terminó la carga."""
    if status["is_ready"]:
        return f'<a data-i18n="open_study" href="/imagenes/estudios/{escape(status["study_instance_uid"])}">Abrir estudio</a>'
    detail = escape(status["status_detail"], quote=True)
    if status.get("needs_resend"):
        return f'<span class="delivery-warning" data-i18n="requires_resend" data-i18n-title="resend_detail" title="{detail}">⚠ Requiere reenvío</span>'
    return f'<button class="open-disabled" data-i18n="loading_instances" data-i18n-title="waiting_instances" disabled title="{detail}">Cargando instancias...</button>'


def _instance_count_label(status: dict) -> str:
    """Muestra instancias y frames sin ocultar el progreso multiframe."""
    expected = status.get("expected_instance_count")
    instances = f'{status["instance_count"]}/{expected}' if expected else str(status["instance_count"])
    frames = status.get("total_frame_count") or 0
    return f'{instances} inst. · {frames} frames' if frames > status["instance_count"] else f'{instances} inst.'


def _study_loading_body(study_uid: str, status: dict) -> str:
    """Página de espera para accesos directos mientras llegan instancias."""
    encoded_uid = json.dumps(study_uid)
    needs_resend = status.get("needs_resend", False)
    title = "Estudio incompleto: requiere reenvío" if needs_resend else "Cargando instancias del estudio"
    title_key = "incomplete_resend" if needs_resend else "loading_study"
    detail = escape(status.get("status_detail", "El estudio todavía está recibiendo imágenes DICOM."))
    instruction = (
        "Revisa el estado del envío en Butterfly Cloud y reenvía el estudio al PACS cuando aparezca como fallido o incompleto."
        if needs_resend
        else "Esta página se actualizará automáticamente cuando termine la recepción."
    )
    instruction_key = "resend_instruction" if needs_resend else "auto_update_ready"
    return f"""
    <div class="viewer-nav"><a class="back-link" href="/imagenes" data-i18n="back_to_studies">← Volver a estudios</a></div>
    <section class="study-loading {"needs-resend" if needs_resend else "waiting"}">
        <span class="eyebrow" data-i18n="dicom_reception">Recepción DICOM</span>
        <div class="loading-spinner" aria-hidden="true"></div>
        <h1 data-i18n="{title_key}">{title}</h1>
        <p id="loading-detail" data-i18n-status data-status-text="{detail}">{detail}</p>
        <p data-i18n="{instruction_key}">{instruction}</p>
    </section>
    <script>
    const studyUid = {encoded_uid};
    const t = window.PocusI18n.t;
    const translateStatus = window.PocusI18n.translateStatus;
    async function checkStudy() {{
        try {{
            const response = await fetch(`/imagenes/estudios/${{encodeURIComponent(studyUid)}}/delivery?ts=${{Date.now()}}`, {{cache: 'no-store'}});
            if (!response.ok) return;
            const study = await response.json();
            if (!study) {{ window.location.href = '/imagenes'; return; }}
            const detailText = study.status_detail || study.loading_status;
            const detailElement = document.getElementById('loading-detail');
            detailElement.dataset.statusText = detailText;
            detailElement.textContent = translateStatus(detailText);
            if (study.is_ready) window.location.reload();
        }} catch (error) {{
            document.getElementById('loading-detail').textContent = t('waiting_connection');
        }}
    }}
    checkStudy();
    setInterval(checkStudy, 2000);
    </script>
    """


def _study_body(study_uid: str) -> str:
    """Construye el shell del visor; los datos llegan por el endpoint de estado."""
    encoded_uid = json.dumps(study_uid)
    return f"""
    <div class="viewer-head">
        <div>
            <a class="back-link" href="/imagenes" data-i18n="back_to_studies">← Volver a estudios</a>
            <span class="eyebrow" data-i18n="clinical_review">Revisión clínica</span>
            <h1 data-i18n="dicom_viewer">Visor DICOM</h1>
            <p class="page-subtitle" data-i18n="explore_study">Explora las imágenes, ajusta la visualización y registra mediciones.</p>
        </div>
        <div class="viewer-actions">
            <span id="study-status" class="sync-status"><span class="status-dot"></span><span data-i18n="connecting">Conectando con el backend...</span></span>
            <button id="refresh-study" class="secondary" data-i18n="refresh_instances">Actualizar instancias</button>
            
        </div>
    </div>
    <section id="study-summary" class="summary"></section>
    <section id="instances" class="single-viewer"></section>
    <section id="filmstrip" class="filmstrip" aria-label="Miniaturas del estudio" data-i18n-aria-label="thumbnails"></section>
    <script>
    // La lista principal se actualiza sola; el detalle se actualiza bajo demanda
    // para no reemplazar la imagen activa mientras el usuario la inspecciona.
    const studyUid = {encoded_uid};
    const summary = document.getElementById('study-summary');
    const instances = document.getElementById('instances');
    const filmstrip = document.getElementById('filmstrip');
    const status = document.getElementById('study-status');
    const refreshButton = document.getElementById('refresh-study');
    
    const t = window.PocusI18n.t;
    let currentStudyData = null;
    let selectedIndex = 0;

    function textElement(tag, value, className = '') {{
        const element = document.createElement(tag);
        element.textContent = value ?? '-';
        if (className) element.className = className;
        return element;
    }}

    function formatDicomDate(value) {{
        // DICOM almacena las fechas como YYYYMMDD; el visor las muestra como DD/MM/YYYY.
        const raw = String(value || '');
        if (/^\\d{{8}}$/.test(raw)) return `${{raw.slice(6, 8)}}/${{raw.slice(4, 6)}}/${{raw.slice(0, 4)}}`;
        return raw || '-';
    }}

    function metadataNumber(metadata, keyword) {{
        // WindowCenter/WindowWidth pueden ser un valor o una lista DICOM.
        const item = metadata.find((entry) => entry.keyword === keyword);
        if (!item) return null;
        const raw = Array.isArray(item.value) ? item.value[0] : item.value;
        const number = Number(raw);
        return Number.isFinite(number) ? number : null;
    }}

    function metadataArray(metadata, keyword) {{
        const item = metadata.find((entry) => entry.keyword === keyword);
        if (!item) return [];
        const values = Array.isArray(item.value) ? item.value : [item.value];
        return values.map(Number).filter(Number.isFinite);
    }}

    function compactInfo(rows) {{
        // Presenta la información clínica esencial en una cuadrícula compacta.
        const grid = document.createElement('div');
        grid.className = 'compact-info';
        rows.forEach(([label, value]) => {{
            const field = document.createElement('div');
            field.className = 'compact-field';
            field.appendChild(textElement('span', label, 'compact-label'));
            field.appendChild(textElement('strong', value || '-'));
            grid.appendChild(field);
        }});
        return grid;
    }}

    function measurementCalibration(metadata) {{
        // PixelSpacing se expresa en milimetros por pixel.
        const pixelSpacing = metadataArray(metadata, 'PixelSpacing');
        if (pixelSpacing.length >= 2 && pixelSpacing[0] > 0 && pixelSpacing[1] > 0) {{
            return {{x: pixelSpacing[1], y: pixelSpacing[0], unit: 'mm'}};
        }}
        // Butterfly suele enviar la escala en SequenceOfUltrasoundRegions.
        // El codigo 3 de PhysicalUnits corresponde a centimetros; se convierte
        // a milimetros para que la medicion sea mas legible.
        const sequence = metadata.find((entry) => entry.keyword === 'SequenceOfUltrasoundRegions');
        const elements = sequence?.value?.[0]?.elements || [];
        const valueOf = (keyword) => {{
            const item = elements.find((entry) => entry.keyword === keyword);
            return item ? Number(item.value) : null;
        }};
        const deltaX = valueOf('PhysicalDeltaX');
        const deltaY = valueOf('PhysicalDeltaY');
        const unitsX = valueOf('PhysicalUnitsXDirection');
        const unitsY = valueOf('PhysicalUnitsYDirection');
        if (deltaX > 0 && deltaY > 0 && unitsX === 3 && unitsY === 3) {{
            return {{x: deltaX * 10, y: deltaY * 10, unit: 'mm'}};
        }}
        return null;
    }}

    function createImageCard(instance, index, total) {{
        const card = document.createElement('article');
        card.className = 'dicom-card';
        const metadata = instance.metadata || [];
        const frameCount = Math.max(Number(instance.number_of_frames) || 1, 1);
        const initialCenter = metadataNumber(metadata, 'WindowCenter');
        const initialWidth = metadataNumber(metadata, 'WindowWidth');
        const calibration = measurementCalibration(metadata);
        const state = {{
            frame: 0,
            center: initialCenter,
            width: initialWidth,
            invert: false,
            rotation: 0,
            zoom: 1,
            panX: 0,
            panY: 0,
            flipX: false,
            flipY: false,
        }};
        // El cine DICOM se reproduce desde un buffer local para que el cambio
        // de frame no dependa de que la petición HTTP termine justo a tiempo.
        const frameCache = new Map();
        const frameLoading = new Map();
        let renderSequence = 0;
        let playbackTimer = null;
        let isPlaying = false;

        card.appendChild(textElement('h3', `${{t('image')}} ${{index + 1}}/${{total}}`));
        const toolbar = document.createElement('div');
        toolbar.className = 'image-toolbar';
        const panTool = textElement('button', t('hand'));
        const exposureTool = textElement('button', t('exposure'));
        const distanceTool = textElement('button', t('measure_distance'));
        const roiTool = textElement('button', t('rectangular_roi'));
        const clearMeasurements = textElement('button', t('clear_measurements'));
        toolbar.append(panTool, exposureTool, distanceTool, roiTool, clearMeasurements);
        card.appendChild(toolbar);

        const viewport = document.createElement('div');
        viewport.className = 'image-viewport';
        const image = document.createElement('img');
        image.className = 'dicom-image';
        image.alt = `${{t('image')}} DICOM ${{index + 1}} ${{t('of')}} ${{total}}`;
        image.draggable = false;
        const measurementOverlay = document.createElement('canvas');
        measurementOverlay.className = 'measurement-overlay';
        viewport.append(image, measurementOverlay);
        card.appendChild(viewport);

        const controls = document.createElement('div');
        controls.className = 'viewer-controls';
        const frameLabel = textElement('span', `Frame 1/${{frameCount}}`, 'control-value');
        const frameSlider = document.createElement('input');
        frameSlider.type = 'range';
        frameSlider.min = '0';
        frameSlider.max = String(frameCount - 1);
        frameSlider.value = '0';
        frameSlider.disabled = frameCount === 1;
        const previousFrame = textElement('button', '‹');
        const nextFrame = textElement('button', '›');
        const playButton = textElement('button', `▶ ${{t('play')}}`);
        playButton.className = 'playback-toggle';
        const playbackRateLabel = document.createElement('label');
        playbackRateLabel.className = 'control-group playback-rate';
        playbackRateLabel.appendChild(textElement('span', t('speed')));
        const playbackRate = document.createElement('select');
        [['8', '8 fps'], ['12', '12 fps'], ['15', '15 fps']].forEach(([value, label]) => {{
            const option = document.createElement('option');
            option.value = value;
            option.textContent = label;
            if (value === '12') option.selected = true;
            playbackRate.appendChild(option);
        }});
        playbackRateLabel.appendChild(playbackRate);
        const bufferStatus = textElement('span', t('preparing_frames'), 'buffer-status');
        previousFrame.title = t('previous_frame');
        nextFrame.title = t('next_frame');
        previousFrame.disabled = frameCount === 1;
        nextFrame.disabled = frameCount === 1;
        playButton.disabled = frameCount === 1;

        const centerInput = document.createElement('input');
        centerInput.type = 'number';
        centerInput.step = 'any';
        centerInput.placeholder = t('level');
        if (initialCenter !== null) centerInput.value = initialCenter;
        const widthInput = document.createElement('input');
        widthInput.type = 'number';
        widthInput.step = 'any';
        widthInput.min = '1';
        widthInput.placeholder = t('width');
        if (initialWidth !== null) widthInput.value = initialWidth;
        const applyWindow = textElement('button', t('apply_window'));
        applyWindow.title = t('apply_window_title');

        const invertLabel = document.createElement('label');
        const invertInput = document.createElement('input');
        invertInput.type = 'checkbox';
        invertLabel.append(invertInput, document.createTextNode(` ${{t('invert')}}`));
        const zoomOut = textElement('button', '−');
        const zoomValue = textElement('span', '100%', 'control-value');
        const zoomIn = textElement('button', '+');
        const rotateLeft = textElement('button', '↺');
        const rotateRight = textElement('button', '↻');
        const flipHorizontal = textElement('button', '↔');
        const flipVertical = textElement('button', '↕');
        const reset = textElement('button', t('reset'));

        function addControl(label, element) {{
            const wrapper = document.createElement('label');
            wrapper.className = 'control-group';
            wrapper.append(textElement('span', label), element);
            controls.appendChild(wrapper);
        }}
        controls.append(frameLabel, previousFrame, frameSlider, nextFrame, playButton, playbackRateLabel, bufferStatus);
        addControl(t('level'), centerInput);
        addControl(t('width'), widthInput);
        controls.append(applyWindow, invertLabel, zoomOut, zoomValue, zoomIn, rotateLeft, rotateRight, flipHorizontal, flipVertical, reset);
        card.appendChild(controls);

        const measurements = [];
        let activeTool = 'pan';
        let drawing = null;
        let renderTimer = null;
        const overlayContext = measurementOverlay.getContext('2d');

        function resizeMeasurementOverlay() {{
            const rect = viewport.getBoundingClientRect();
            const pixelRatio = window.devicePixelRatio || 1;
            measurementOverlay.width = Math.max(1, Math.round(rect.width * pixelRatio));
            measurementOverlay.height = Math.max(1, Math.round(rect.height * pixelRatio));
            measurementOverlay.style.width = `${{rect.width}}px`;
            measurementOverlay.style.height = `${{rect.height}}px`;
            overlayContext.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
            drawMeasurements();
        }}

        function overlayPoint(event) {{
            const rect = measurementOverlay.getBoundingClientRect();
            return {{x: event.clientX - rect.left, y: event.clientY - rect.top}};
        }}

        function imageDisplayScale() {{
            const rect = image.getBoundingClientRect();
            const rotated = state.rotation % 180 !== 0;
            const naturalDimension = rotated ? image.naturalHeight : image.naturalWidth;
            return naturalDimension > 0 ? rect.width / naturalDimension : 1;
        }}

        function measurementText(measurement) {{
            const dx = measurement.end.x - measurement.start.x;
            const dy = measurement.end.y - measurement.start.y;
            const scale = Math.max(imageDisplayScale(), 0.0001);
            if (measurement.type === 'distance') {{
                const pixels = Math.hypot(dx, dy) / scale;
                if (calibration) {{
                    const horizontal = dx / scale * calibration.x;
                    const vertical = dy / scale * calibration.y;
                    const millimeters = Math.hypot(horizontal, vertical);
                    return `${{millimeters.toFixed(2)}} ${{calibration.unit}} (${{pixels.toFixed(1)}} px)`;
                }}
                return `${{pixels.toFixed(1)}} px (${{t('no_dicom_scale')}})`;
            }}
            const widthPixels = Math.abs(dx) / scale;
            const heightPixels = Math.abs(dy) / scale;
            if (calibration) {{
                const width = widthPixels * calibration.x;
                const height = heightPixels * calibration.y;
                return `${{width.toFixed(2)}} × ${{height.toFixed(2)}} ${{calibration.unit}} · ${{t('area')}} ${{(width * height).toFixed(2)}} ${{calibration.unit}}²`;
            }}
            return `${{widthPixels.toFixed(1)}} × ${{heightPixels.toFixed(1)}} px · ${{t('area')}} ${{(widthPixels * heightPixels).toFixed(1)}} px²`;
        }}

        function drawMeasurement(measurement, preview = false) {{
            const context = overlayContext;
            context.save();
            context.strokeStyle = preview ? '#facc15' : '#38bdf8';
            context.fillStyle = preview ? '#facc15' : '#38bdf8';
            context.lineWidth = 2;
            context.setLineDash(preview ? [6, 4] : []);
            const {{start, end}} = measurement;
            context.beginPath();
            if (measurement.type === 'distance') {{
                context.moveTo(start.x, start.y);
                context.lineTo(end.x, end.y);
            }} else {{
                context.rect(start.x, start.y, end.x - start.x, end.y - start.y);
            }}
            context.stroke();
            context.setLineDash([]);
            const labelX = measurement.type === 'distance' ? (start.x + end.x) / 2 : Math.min(start.x, end.x);
            const labelY = measurement.type === 'distance' ? (start.y + end.y) / 2 - 8 : Math.min(start.y, end.y) - 8;
            const label = measurementText(measurement);
            context.font = 'bold 13px system-ui';
            const labelWidth = context.measureText(label).width + 10;
            context.fillStyle = '#0f172acc';
            context.fillRect(labelX - 5, labelY - 15, labelWidth, 20);
            context.fillStyle = preview ? '#facc15' : '#e0f2fe';
            context.fillText(label, labelX, labelY);
            context.restore();
        }}

        function drawMeasurements(preview = null) {{
            const rect = viewport.getBoundingClientRect();
            overlayContext.clearRect(0, 0, rect.width, rect.height);
            measurements.forEach((measurement) => drawMeasurement(measurement));
            if (preview) drawMeasurement(preview, true);
        }}

        function setTool(tool) {{
            activeTool = tool;
            [panTool, exposureTool, distanceTool, roiTool].forEach((button) => button.classList.remove('active'));
            const button = {{pan: panTool, window: exposureTool, distance: distanceTool, roi: roiTool}}[tool];
            if (button) button.classList.add('active');
            measurementOverlay.style.pointerEvents = tool === 'pan' ? 'none' : 'auto';
            viewport.classList.toggle('measurement-mode', tool !== 'pan');
        }}

        function frameUrl(frame) {{
            const params = new URLSearchParams({{frame: String(frame), v: instance.received_at}});
            if (state.center !== null && state.width !== null && state.width > 0) {{
                params.set('window_center', String(state.center));
                params.set('window_width', String(state.width));
            }}
            if (state.invert) params.set('invert', 'true');
            return `/imagenes/instancias/${{encodeURIComponent(instance.sop_instance_uid)}}/render?${{params.toString()}}`;
        }}

        function updateBufferStatus() {{
            const lookAhead = Math.min(3, Math.max(0, frameCount - state.frame - 1));
            const readyAhead = Array.from({{length: lookAhead}}, (_, offset) => frameUrl(state.frame + offset + 1))
                .filter((url) => frameCache.has(url)).length;
            bufferStatus.textContent = frameCount === 1
                ? t('single_frame')
                : `${{t('buffer')}}: ${{readyAhead}}/${{lookAhead}} ${{t('ready')}}`;
        }}

        function preloadFrame(frame) {{
            if (frame < 0 || frame >= frameCount) return Promise.resolve(null);
            const url = frameUrl(frame);
            if (frameCache.has(url)) return Promise.resolve(frameCache.get(url));
            if (frameLoading.has(url)) return frameLoading.get(url);

            const promise = new Promise((resolve, reject) => {{
                const bufferedImage = new Image();
                bufferedImage.decoding = 'async';
                bufferedImage.onload = async () => {{
                    try {{
                        if (bufferedImage.decode) await bufferedImage.decode();
                    }} catch (error) {{
                        // Algunos navegadores ya consideran decodificada la imagen.
                    }}
                    frameCache.set(url, bufferedImage);
                    frameLoading.delete(url);
                    updateBufferStatus();
                    resolve(bufferedImage);
                }};
                bufferedImage.onerror = () => {{
                    frameLoading.delete(url);
                    reject(new Error(t('frame_error')));
                }};
                bufferedImage.src = url;
            }});
            frameLoading.set(url, promise);
            return promise;
        }}

        function warmFrameBuffer(frame) {{
            // Se priorizan los siguientes frames, que son los que usa el cine.
            [frame + 1, frame + 2, frame + 3, frame - 1].forEach((candidate) => {{
                preloadFrame(candidate).catch(() => {{}});
            }});
            updateBufferStatus();
        }}

        async function showFrame(frame) {{
            const targetFrame = Math.max(0, Math.min(frameCount - 1, Number(frame) || 0));
            state.frame = targetFrame;
            frameLabel.textContent = `Frame ${{targetFrame + 1}}/${{frameCount}}`;
            frameSlider.value = String(targetFrame);
            const sequence = ++renderSequence;
            const url = frameUrl(targetFrame);
            const bufferedImage = await preloadFrame(targetFrame).catch(() => null);
            if (!bufferedImage || sequence !== renderSequence || state.frame !== targetFrame) return false;
            image.src = url;
            image.style.transform = `translate(${{state.panX}}px, ${{state.panY}}px) scaleX(${{state.flipX ? -state.zoom : state.zoom}}) scaleY(${{state.flipY ? -1 : 1}}) rotate(${{state.rotation}}deg)`;
            zoomValue.textContent = `${{Math.round(state.zoom * 100)}}%`;
            warmFrameBuffer(targetFrame);
            return true;
        }}

        function setPlaying(playing) {{
            isPlaying = playing && frameCount > 1;
            window.clearTimeout(playbackTimer);
            playbackTimer = null;
            playButton.classList.toggle('active', isPlaying);
            playButton.textContent = isPlaying ? `❚❚ ${{t('pause')}}` : `▶ ${{t('play')}}`;
            if (isPlaying) playNextFrame();
        }}

        async function playNextFrame() {{
            if (!isPlaying) return;
            const nextFrame = state.frame >= frameCount - 1 ? 0 : state.frame + 1;
            const startedAt = performance.now();
            await showFrame(nextFrame);
            if (!isPlaying) return;
            const frameDuration = 1000 / Number(playbackRate.value || 12);
            playbackTimer = window.setTimeout(playNextFrame, Math.max(16, frameDuration - (performance.now() - startedAt)));
        }}

        function selectFrame(frame) {{
            showFrame(frame);
        }}

        function scheduleRender() {{
            window.clearTimeout(renderTimer);
            renderTimer = window.setTimeout(updateImage, 80);
        }}

        panTool.addEventListener('click', () => setTool('pan'));
        exposureTool.addEventListener('click', () => setTool('window'));
        distanceTool.addEventListener('click', () => setTool('distance'));
        roiTool.addEventListener('click', () => setTool('roi'));
        clearMeasurements.addEventListener('click', () => {{ measurements.length = 0; drawMeasurements(); }});

        measurementOverlay.addEventListener('pointerdown', (event) => {{
            const point = overlayPoint(event);
            if (activeTool === 'window') {{
                drawing = {{type: 'window', start: point, baseCenter: state.center ?? 128, baseWidth: state.width ?? 256}};
            }} else if (activeTool === 'distance' || activeTool === 'roi') {{
                drawing = {{type: activeTool, start: point, end: point}};
            }} else {{
                return;
            }}
            measurementOverlay.setPointerCapture(event.pointerId);
        }});
        measurementOverlay.addEventListener('pointermove', (event) => {{
            if (!drawing) return;
            const point = overlayPoint(event);
            if (drawing.type === 'window') {{
                state.width = Math.max(1, drawing.baseWidth + (point.x - drawing.start.x) * 2);
                state.center = drawing.baseCenter - (point.y - drawing.start.y) * 2;
                centerInput.value = state.center.toFixed(1);
                widthInput.value = state.width.toFixed(1);
                scheduleRender();
                return;
            }}
            drawing.end = point;
            drawMeasurements(drawing);
        }});
        measurementOverlay.addEventListener('pointerup', () => {{
            if (!drawing) return;
            if (drawing.type === 'distance' || drawing.type === 'roi') {{
                const distance = Math.hypot(drawing.end.x - drawing.start.x, drawing.end.y - drawing.start.y);
                if (distance > 3) measurements.push({{type: drawing.type, start: drawing.start, end: drawing.end}});
                drawMeasurements();
            }} else {{
                updateImage();
            }}
            drawing = null;
        }});

        card.appendChild(textElement('p', `${{t('series')}}: ${{instance.series_number || '-'}} · ${{t('instance')}}: ${{instance.instance_number || '-'}} · ${{t('frames')}}: ${{frameCount}}`));
        const link = document.createElement('a');
        link.href = `/imagenes/instancias/${{encodeURIComponent(instance.sop_instance_uid)}}/file`;
        link.textContent = t('download_original');
        card.appendChild(link);

        function updateImage() {{
            showFrame(state.frame);
        }}

        function updateTransform() {{
            image.style.transform = `translate(${{state.panX}}px, ${{state.panY}}px) scaleX(${{state.flipX ? -state.zoom : state.zoom}}) scaleY(${{state.flipY ? -1 : 1}}) rotate(${{state.rotation}}deg)`;
            zoomValue.textContent = `${{Math.round(state.zoom * 100)}}%`;
            drawMeasurements();
        }}

        frameSlider.addEventListener('input', () => {{ selectFrame(Number(frameSlider.value)); }});
        previousFrame.addEventListener('click', () => {{ selectFrame(state.frame - 1); }});
        nextFrame.addEventListener('click', () => {{ selectFrame(state.frame + 1); }});
        playButton.addEventListener('click', () => setPlaying(!isPlaying));
        playbackRate.addEventListener('change', () => {{
            if (isPlaying) {{ setPlaying(false); setPlaying(true); }}
        }});
        viewport.tabIndex = 0;
        viewport.addEventListener('keydown', (event) => {{
            if (event.key === 'ArrowLeft') {{ event.preventDefault(); selectFrame(state.frame - 1); }}
            if (event.key === 'ArrowRight') {{ event.preventDefault(); selectFrame(state.frame + 1); }}
            if (event.key === ' ') {{ event.preventDefault(); setPlaying(!isPlaying); }}
        }});
        applyWindow.addEventListener('click', () => {{
            const center = Number(centerInput.value);
            const width = Number(widthInput.value);
            state.center = Number.isFinite(center) && Number.isFinite(width) && width > 0 ? center : null;
            state.width = Number.isFinite(center) && Number.isFinite(width) && width > 0 ? width : null;
            updateImage();
        }});
        invertInput.addEventListener('change', () => {{ state.invert = invertInput.checked; updateImage(); }});
        zoomOut.addEventListener('click', () => {{ state.zoom = Math.max(.25, state.zoom - .25); updateTransform(); }});
        zoomIn.addEventListener('click', () => {{ state.zoom = Math.min(5, state.zoom + .25); updateTransform(); }});
        rotateLeft.addEventListener('click', () => {{ state.rotation = (state.rotation + 270) % 360; updateTransform(); }});
        rotateRight.addEventListener('click', () => {{ state.rotation = (state.rotation + 90) % 360; updateTransform(); }});
        flipHorizontal.addEventListener('click', () => {{ state.flipX = !state.flipX; updateTransform(); }});
        flipVertical.addEventListener('click', () => {{ state.flipY = !state.flipY; updateTransform(); }});
        reset.addEventListener('click', () => {{
            state.center = initialCenter;
            state.width = initialWidth;
            state.invert = false;
            state.rotation = 0;
            state.zoom = 1;
            state.panX = 0;
            state.panY = 0;
            state.flipX = false;
            state.flipY = false;
            centerInput.value = initialCenter ?? '';
            widthInput.value = initialWidth ?? '';
            invertInput.checked = false;
            updateImage();
        }});
        viewport.addEventListener('wheel', (event) => {{
            event.preventDefault();
            state.zoom = Math.min(5, Math.max(.25, state.zoom + (event.deltaY < 0 ? .1 : -.1)));
            updateTransform();
        }}, {{passive: false}});
        let dragging = false;
        let lastX = 0;
        let lastY = 0;
        viewport.addEventListener('pointerdown', (event) => {{
            if (activeTool !== 'pan') return;
            dragging = true;
            lastX = event.clientX;
            lastY = event.clientY;
            viewport.setPointerCapture(event.pointerId);
        }});
        viewport.addEventListener('pointermove', (event) => {{
            if (!dragging) return;
            state.panX += event.clientX - lastX;
            state.panY += event.clientY - lastY;
            lastX = event.clientX;
            lastY = event.clientY;
            updateTransform();
        }});
        viewport.addEventListener('pointerup', () => {{ dragging = false; }});
        window.addEventListener('resize', resizeMeasurementOverlay);
        image.onload = () => {{ resizeMeasurementOverlay(); }};
        setTool('pan');
        updateImage();
        return card;
    }}

    function renderStudy(data) {{
        currentStudyData = data;
        const received = data.instance_count;
        const total = Math.max(data.expected_instance_count || 0, received);
        const patient = data.patient_name_structured || {{display_name: data.patient_name || t('patient_without_name')}};
        const expectedText = data.expected_instance_count
            ? `${{t('received')}}: ${{received}}/${{data.expected_instance_count}}`
            : `${{t('received')}}: ${{received}} (${{t('total_current')}})`;
        const comments = Array.isArray(data.image_comments)
            ? data.image_comments.join(' | ')
            : data.image_comments;
        const studyDateTime = [data.study_date, data.study_time].filter(Boolean).join(' ');
        summary.replaceChildren(
            textElement('h2', patient.display_name || t('patient_without_name')),
            textElement('p', `${{t('patient_id')}}: ${{data.patient_id || '-'}} · ${{t('date')}}: ${{data.study_date || '-'}} · ${{t('modality')}}: ${{data.modality || '-'}}`),
            compactInfo([
                [t('patient_id'), data.patient_id],
                [t('birth_date'), formatDicomDate(data.patient_birth_date)],
                [t('sex'), data.patient_sex],
                [t('accession_number'), data.accession_number],
                [t('image_comments'), comments],
                [t('study_datetime'), studyDateTime],
                [t('study_description'), data.study_description],
                [t('series_description'), data.series_description],
                [t('institution'), data.institution_name],
                [t('department'), data.institutional_department_name],
                [t('station'), data.station_name],
            ]),
            textElement('p', `${{t('study_description')}}: ${{data.study_description || '-'}} · ${{t('series')}}: ${{data.series_count}} · ${{expectedText}}`),
            textElement('p', `${{t('last_received')}}: ${{new Date(data.last_received_at).toLocaleString()}}`)
        );
        instances.replaceChildren();
        filmstrip.replaceChildren();
        if (selectedIndex >= data.instances.length) selectedIndex = Math.max(0, data.instances.length - 1);
        if (data.instances.length) {{
            instances.appendChild(createImageCard(data.instances[selectedIndex], selectedIndex, total));
        }}
        data.instances.forEach((instance, index) => {{
            const thumbnailButton = document.createElement('button');
            thumbnailButton.className = 'thumbnail' + (index === selectedIndex ? ' selected' : '');
            thumbnailButton.title = `${{t('open_study')}}: ${{t('image')}} ${{index + 1}} ${{t('of')}} ${{data.instances.length}}`;
            const thumbnail = document.createElement('img');
            thumbnail.src = `/imagenes/instancias/${{encodeURIComponent(instance.sop_instance_uid)}}/render?frame=0&v=${{encodeURIComponent(instance.received_at)}}`;
            thumbnail.alt = `${{t('image')}} ${{index + 1}}`;
            thumbnail.loading = 'lazy';
            thumbnailButton.append(thumbnail, textElement('span', String(index + 1)));
            thumbnailButton.addEventListener('click', () => {{
                selectedIndex = index;
                renderStudy(data);
            }});
            filmstrip.appendChild(thumbnailButton);
        }});
        status.textContent = `${{t('manual_updated')}}: ${{new Date().toLocaleTimeString()}}`;
    }}

    async function refreshStudy() {{
        refreshButton.disabled = true;
        try {{
            const response = await fetch(`/imagenes/estudios/${{encodeURIComponent(studyUid)}}/state?ts=${{Date.now()}}`, {{cache: 'no-store'}});
            if (!response.ok) throw new Error('HTTP ' + response.status);
            renderStudy(await response.json());
        }} catch (error) {{
            status.textContent = t('update_failed');
        }} finally {{
            refreshButton.disabled = false;
        }}
    }}

    refreshButton.addEventListener('click', refreshStudy);
    window.addEventListener('pocus-languagechange', () => {{
        if (currentStudyData) renderStudy(currentStudyData);
    }});

    refreshStudy();
    </script>
    """


def _page(title: str, body: str) -> str:
    normalized_title = title.lower()
    if "incompleto" in normalized_title or "reenvío" in normalized_title:
        page_title_en = "Incomplete study: resend required"
    elif "cargando" in normalized_title:
        page_title_en = "Loading study instances"
    elif title == "Estudios DICOM":
        page_title_en = "DICOM Studies"
    elif title == "Visor DICOM":
        page_title_en = "DICOM Viewer"
    else:
        page_title_en = title
    return f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{escape(title)}</title><style>
    :root{{--ink:#172b4d;--muted:#64748b;--muted-strong:#475569;--navy:#0f2942;--teal:#0d9488;--teal-dark:#0f766e;--cyan:#19b5c5;--line:#dbe5ec;--surface:#ffffff;--canvas:#f4f8fa;--danger:#be123c;--shadow:0 12px 34px rgba(15,41,66,.08);--radius:16px}}
    *{{box-sizing:border-box}}
    body{{font-family:"Segoe UI",Inter,ui-sans-serif,system-ui,-apple-system,sans-serif;max-width:none;min-height:100vh;margin:0;padding:0;color:var(--ink);background:radial-gradient(circle at 90% -10%,#dff5f5 0,transparent 34rem),var(--canvas);font-size:15px;line-height:1.5}}
    body::before{{content:"";display:block;height:4px;background:linear-gradient(90deg,var(--navy),var(--teal),var(--cyan))}}
    .app-shell{{max-width:1480px;margin:0 auto;padding:0 34px 42px}}
    .topbar{{min-height:82px;display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid rgba(203,213,225,.75);gap:1rem}}
    .brand{{display:inline-flex;align-items:center;gap:.7rem;text-decoration:none;color:var(--ink)}}
    .brand-mark{{width:40px;height:40px;display:grid;place-items:center;border-radius:12px;color:#fff;background:linear-gradient(145deg,var(--teal),#0a6e84);box-shadow:0 8px 18px rgba(13,148,136,.23);font-size:1.45rem;font-weight:700}}
    .brand-copy{{display:flex;flex-direction:column;line-height:1.05}}
    .brand-name{{font-size:1.05rem;font-weight:800;letter-spacing:-.02em}}
    .brand-name span{{color:var(--teal)}}
    .brand-caption{{color:var(--muted);font-size:.68rem;letter-spacing:.08em;text-transform:uppercase;margin-top:.27rem}}
    .topbar-meta{{display:flex;align-items:center;gap:1.2rem;color:var(--muted);font-size:.78rem}}
    .secure-label{{display:inline-flex;align-items:center;gap:.45rem;white-space:nowrap}}
    .secure-label::before{{content:"";width:7px;height:7px;border-radius:50%;background:#22c55e;box-shadow:0 0 0 4px #dcfce7}}
    .main-content{{padding:42px 0 0}}
    h1,h2,h3,p{{margin-top:0}}
    h1{{margin:0;font-size:clamp(1.8rem,3vw,2.55rem);line-height:1.1;letter-spacing:-.045em;color:var(--navy)}}
    h2{{font-size:1.32rem;letter-spacing:-.025em;color:var(--navy);margin-bottom:.3rem}}
    h3{{font-size:1rem}}
    a{{color:var(--teal-dark);font-weight:650;text-decoration:none}}
    a:hover{{color:#115e59;text-decoration:underline}}
    button,input{{font:inherit}}
    button{{transition:transform .15s ease,box-shadow .15s ease,background .15s ease,border-color .15s ease}}
    button:not(:disabled):hover{{transform:translateY(-1px)}}
    .eyebrow{{display:inline-block;margin-bottom:.5rem;color:var(--teal-dark);font-size:.7rem;font-weight:800;letter-spacing:.12em;text-transform:uppercase}}
    .page-subtitle{{color:var(--muted);margin:.55rem 0 0;font-size:.98rem}}
    .page-head,.viewer-head{{display:flex;align-items:flex-end;justify-content:space-between;gap:2rem;margin-bottom:28px}}
    .live-status,.sync-status{{display:inline-flex;align-items:center;gap:.5rem;color:var(--muted);font-size:.8rem;background:rgba(255,255,255,.75);border:1px solid var(--line);border-radius:999px;padding:.55rem .8rem;box-shadow:0 3px 12px rgba(15,41,66,.04)}}
    .status-dot{{display:inline-block;width:7px;height:7px;border-radius:50%;background:#10b981;box-shadow:0 0 0 4px #d1fae5;flex:0 0 auto}}
    .list-card{{overflow:hidden;background:var(--surface);border:1px solid rgba(215,226,234,.92);border-radius:var(--radius);box-shadow:var(--shadow)}}
    .table-toolbar{{display:flex;align-items:center;justify-content:space-between;gap:1rem;padding:20px 24px;border-bottom:1px solid #edf2f5}}
    .section-title{{display:block;color:var(--navy);font-size:1rem;font-weight:750}}
    .section-caption{{display:block;color:var(--muted);font-size:.78rem;margin-top:.15rem}}
    .record-count{{color:var(--muted);font-size:.78rem;background:#f1f7f8;border:1px solid #d7eceb;border-radius:999px;padding:.35rem .65rem;white-space:nowrap}}
    .table-scroll{{overflow-x:auto}}
    table{{width:100%;border-collapse:collapse;background:var(--surface);min-width:780px}}
    th,td{{padding:15px 20px;border-bottom:1px solid #edf2f5;text-align:left;vertical-align:middle}}
    th{{color:#6b7f8c;background:#f8fbfc;font-size:.68rem;font-weight:800;letter-spacing:.08em;text-transform:uppercase;white-space:nowrap}}
    td{{color:#334e68;font-size:.9rem}}
    tbody tr{{transition:background .15s ease}}
    tbody tr:hover{{background:#f7fbfb}}
    tbody tr:last-child td{{border-bottom:0}}
    td:first-child{{color:var(--muted);font-variant-numeric:tabular-nums}}
    td:nth-child(4){{color:var(--navy);font-weight:700}}
    td:nth-child(5){{font-weight:700;color:var(--teal-dark)}}
    .empty-cell{{text-align:center!important;color:var(--muted)!important;padding:56px 20px!important}}
    .open-disabled{{border:1px solid #d7e0e7;border-radius:8px;background:#f3f6f8;color:#8a9aa6;padding:.45rem .7rem;cursor:not-allowed;font-size:.8rem}}
    .delivery-warning{{display:inline-flex;align-items:center;gap:.3rem;color:#b45309;background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;padding:.42rem .65rem;font-size:.78rem;font-weight:750;white-space:nowrap}}
    td a{{display:inline-flex;align-items:center;gap:.3rem;white-space:nowrap}}
    td a::after{{content:"→";font-size:1rem;transition:transform .15s ease}}
    td a:hover::after{{transform:translateX(3px)}}
    .viewer-nav{{margin-bottom:24px}}
    .back-link{{display:inline-flex;align-items:center;gap:.3rem;color:var(--muted);font-size:.82rem;font-weight:650}}
    .back-link:hover{{color:var(--teal-dark)}}
    .viewer-head{{align-items:flex-end}}
    .viewer-actions{{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:.6rem}}
    button.secondary,button.danger{{border:0;border-radius:9px;padding:.66rem .9rem;color:#fff;cursor:pointer;font-weight:750;font-size:.8rem;box-shadow:0 5px 12px rgba(15,41,66,.12)}}
    button.secondary{{background:var(--teal)}}
    button.secondary:hover{{background:var(--teal-dark);box-shadow:0 7px 16px rgba(13,148,136,.22)}}
    button.danger{{background:#fff;color:var(--danger);border:1px solid #fecdd3;box-shadow:none}}
    button.danger:hover{{background:#fff1f2;border-color:#fda4af}}
    button.secondary:disabled,button.danger:disabled{{opacity:.6;cursor:wait;transform:none}}
    .summary{{background:var(--surface);padding:24px;margin:0 0 18px;border:1px solid rgba(215,226,234,.92);border-radius:var(--radius);box-shadow:var(--shadow)}}
    .summary>p{{color:var(--muted);font-size:.82rem;margin-bottom:.5rem}}
    .compact-info{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:9px;margin:18px 0 12px}}
    .compact-field{{display:flex;flex-direction:column;gap:.25rem;min-width:0;padding:11px 13px;background:#f7fbfc;border:1px solid #e3eef1;border-left:3px solid var(--cyan);border-radius:9px}}
    .compact-label{{font-size:.64rem;color:#78909c;text-transform:uppercase;letter-spacing:.08em;font-weight:750}}
    .compact-field strong{{font-size:.84rem;word-break:break-word;font-weight:700;color:var(--navy)}}
    .single-viewer{{background:linear-gradient(145deg,#122d43,#0c1d2e);border:1px solid #20445a;border-radius:var(--radius) var(--radius) 0 0;padding:20px;box-shadow:0 14px 35px rgba(8,27,43,.2)}}
    .single-viewer .dicom-card{{background:transparent;color:#dbeafe;box-shadow:none;padding:0;margin:0}}
    .single-viewer .dicom-card h3{{margin:0;color:#f8fafc;font-size:1rem}}
    .single-viewer .dicom-card>p{{color:#9fb5c5;font-size:.78rem;margin:.6rem 0}}
    .single-viewer .dicom-card a{{color:#7dd3fc;font-size:.8rem}}
    .image-toolbar{{display:flex;flex-wrap:wrap;gap:.4rem;margin:14px 0 11px;padding-bottom:12px;border-bottom:1px solid rgba(148,163,184,.17)}}
    .image-toolbar button{{border:1px solid #38556a;border-radius:7px;background:#17364d;color:#c9d9e5;padding:.43rem .64rem;cursor:pointer;font-size:.76rem}}
    .image-toolbar button:hover,.image-toolbar button.active{{background:#0f8f96;color:#fff;border-color:#38c9cf;box-shadow:0 4px 10px rgba(25,181,197,.18)}}
    .image-viewport{{height:min(68vh,720px);min-height:420px;position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center;background:#02070b;border:1px solid #2d7181;border-radius:10px;cursor:grab;touch-action:none;box-shadow:inset 0 0 0 1px rgba(255,255,255,.03)}}
    .image-viewport:active{{cursor:grabbing}}
    .measurement-overlay{{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}}
    .image-viewport.measurement-mode{{cursor:crosshair}}
    .dicom-card img.dicom-image{{width:auto;height:auto;max-width:100%;max-height:100%;object-fit:contain;transform-origin:center center;user-select:none}}
    .viewer-controls{{display:flex;flex-wrap:wrap;align-items:end;gap:.55rem;margin:15px 0 0;padding-top:14px;border-top:1px solid rgba(148,163,184,.17)}}
    .viewer-controls button{{border:1px solid #486477;border-radius:7px;background:#19384e;color:#dbeafe;padding:.42rem .58rem;cursor:pointer;font-size:.78rem}}
    .viewer-controls button:hover{{border-color:#7dd3fc;background:#24516b}}
    .viewer-controls button:disabled{{opacity:.4;cursor:not-allowed;transform:none}}
    .viewer-controls .playback-toggle{{min-width:108px;border-color:#2bb8c1;background:#0d6f79;color:#fff;font-weight:750}}
    .viewer-controls .playback-toggle.active{{background:#0faaa5;border-color:#67e8f9;box-shadow:0 0 0 3px rgba(25,181,197,.15)}}
    .viewer-controls .playback-rate select{{min-width:76px;padding:.39rem .45rem;color:#e2e8f0;background:#102b40;border:1px solid #486477;border-radius:7px}}
    .buffer-status{{margin-left:auto;color:#8eb7c5;font-size:.7rem;white-space:nowrap}}
    .control-group{{display:flex;flex-direction:column;gap:.23rem;font-size:.67rem;color:#a9bfce;font-weight:650}}
    .control-group input{{width:88px;padding:.39rem .45rem;color:#e2e8f0;background:#102b40;border:1px solid #486477;border-radius:7px}}
    .control-group input:focus{{outline:2px solid rgba(25,181,197,.35);border-color:#67e8f9}}
    .viewer-controls input[type=range]{{width:100px;accent-color:var(--cyan)}}
    .viewer-controls label:not(.control-group){{display:inline-flex;align-items:center;gap:.3rem;color:#b7cbd7;font-size:.75rem;padding:.45rem .1rem}}
    .control-value{{font-size:.76rem;min-width:44px;text-align:center;color:#cfe1ea}}
    .filmstrip{{display:flex;gap:.7rem;align-items:center;overflow-x:auto;background:#0b1e2f;padding:16px 20px 20px;border-radius:0 0 var(--radius) var(--radius);border:1px solid #20445a;border-top:0}}
    .filmstrip::-webkit-scrollbar{{height:8px}}.filmstrip::-webkit-scrollbar-thumb{{background:#31566b;border-radius:99px}}
    .thumbnail{{position:relative;flex:0 0 104px;height:78px;padding:3px;border:2px solid #36566a;border-radius:8px;background:#050e16;cursor:pointer;transition:border-color .15s ease,box-shadow .15s ease,transform .15s ease}}
    .thumbnail:hover{{transform:translateY(-2px);border-color:#7dd3fc}}
    .thumbnail.selected{{border-color:#38d5dc;box-shadow:0 0 0 2px rgba(25,181,197,.35)}}
    .thumbnail img{{width:100%;height:100%;object-fit:contain;background:#000;border-radius:4px}}
    .thumbnail span{{position:absolute;right:4px;bottom:3px;padding:0 4px;border-radius:4px;background:#06121dd9;color:#fff;font-size:.68rem}}
    .study-loading{{max-width:720px;background:var(--surface);padding:58px 28px;margin:70px auto 0;border:1px solid rgba(215,226,234,.92);border-radius:var(--radius);box-shadow:var(--shadow);text-align:center}}
    .study-loading .eyebrow{{margin-bottom:25px}}
    .study-loading.needs-resend{{border-color:#fed7aa;background:linear-gradient(180deg,#fffaf3,#fff)}}
    .study-loading.needs-resend .loading-spinner{{border-color:#ffedd5;border-top-color:#f59e0b;animation:none}}
    .study-loading h1{{font-size:1.65rem}}
    .study-loading p{{color:var(--muted);font-size:.9rem}}
    .loading-spinner{{width:42px;height:42px;margin:0 auto 22px;border:4px solid #d7f3f1;border-top-color:var(--teal);border-radius:50%;animation:spin 1s linear infinite}}
    @keyframes spin{{to{{transform:rotate(360deg)}}}}
    details summary{{cursor:pointer;color:var(--teal-dark);font-weight:700;padding:.5rem 0}}
    .footer{{padding-top:28px;color:#91a4af;font-size:.72rem;text-align:center}}
    @media (max-width:760px){{
        .app-shell{{padding:0 16px 28px}}.topbar{{min-height:72px}}.topbar-meta{{display:flex;margin-left:auto;gap:0}}.topbar-meta>.secure-label,.topbar-meta>span:nth-child(2){{display:none}}.main-content{{padding-top:28px}}
        .page-head,.viewer-head{{display:block;margin-bottom:22px}}.live-status,.viewer-actions{{margin-top:18px;justify-content:flex-start}}
        .viewer-actions .sync-status{{order:3;width:100%;justify-content:center}}.table-toolbar{{padding:16px}}th,td{{padding:12px 14px}}
        .summary{{padding:18px}}.single-viewer{{padding:14px}}.image-viewport{{min-height:300px;height:56vh}}
        .filmstrip{{padding-left:14px;padding-right:14px}}.viewer-controls{{align-items:stretch}}.buffer-status{{width:100%;margin-left:0}}
    }}
    .language-switch{{display:inline-flex;align-items:center;gap:.2rem;padding:.18rem;border:1px solid var(--line);border-radius:999px;background:rgba(255,255,255,.8);box-shadow:0 3px 12px rgba(15,41,66,.04)}}
    .language-label{{color:var(--muted);font-size:.7rem;padding:0 .35rem 0 .5rem}}
    .language-switch button{{border:0;border-radius:999px;background:transparent;color:var(--muted);padding:.3rem .45rem;font-size:.68rem;font-weight:800;cursor:pointer}}
    .language-switch button:hover,.language-switch button.active{{background:var(--teal);color:#fff}}
    </style>{_LANGUAGE_SCRIPT}</head><body data-page-title-es="{escape(title, quote=True)}" data-page-title-en="{escape(page_title_en, quote=True)}"><div class="app-shell"><header class="topbar"><a class="brand" href="/imagenes"><span class="brand-mark">⌁</span><span class="brand-copy"><span class="brand-name">PIRE</span><span class="brand-caption" data-i18n="platform">Plataforma PIRE</span></span></a><div class="topbar-meta"><span class="secure-label" data-i18n="secure_network">Red clínica segura</span><span data-i18n="dicom_viewer">Visor DICOM</span><div class="language-switch" role="group" aria-label="Idioma"><span class="language-label" data-i18n="language">Idioma</span><button type="button" data-language="es" aria-pressed="true">ES</button><button type="button" data-language="en" aria-pressed="false">EN</button></div></div></header><main class="main-content">{body}</main><footer class="footer" data-i18n="footer">PIRE · Imágenes médicas</footer></div></body></html>"""
