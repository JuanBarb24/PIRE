const NUS_SERVICE_UUID = '6e400001-b5a3-f393-e0a9-e50e24dcca9d';
const NUS_TX_UUID = '6e400003-b5a3-f393-e0a9-e50e24dcca9d';

let bluetoothDevice = null;
let gattServer = null;
let txCharacteristic = null;

// --- Monitoreo automatico (RF12-15) ------------------------------------
// Solo se activa cuando el formulario trae data-frecuencia distinto de
// 'manual' (ver diligenciar_observacion_t800.html) y existe el panel
// #autoSaveCard (Combined Vitals). El guardado periodico reutiliza el
// mismo formulario y endpoint que el guardado manual, marcando auto_save=1
// para que el backend responda con JSON en vez de redirigir y no cierre
// la sesion de captura (ver app.py, diligenciar_observacion()).
const COMBINED_VITALS_FIELDS = ['hr_bpm', 'spo2_percent', 'bp_systolic_mmhg', 'bp_diastolic_mmhg'];
let autoSaveIntervalId = null;
let autoSaveDebounceId = null;
let autoSaveInFlight = false;
let lastAutoSavedValues = null;
let autoSaveCount = 0;
// Un guardado programado que falla (red caida, servidor reiniciandose) se
// reintenta a los 2 minutos, hasta 3 veces, en vez de esperar al siguiente
// ciclo completo (1 h o 6 h) y perder esa lectura.
const AUTO_SAVE_RETRY_MS = 2 * 60 * 1000;
const AUTO_SAVE_MAX_RETRIES = 3;
let autoSaveRetryId = null;
let autoSaveRetries = 0;

function getEl(id) {
  return document.getElementById(id);
}

function setText(id, text) {
  const el = getEl(id);
  if (el) {
    el.textContent = text;
  }
}

function setFieldValue(fieldId, value) {
  const element = getEl(fieldId);
  if (element) {
    element.value = value;
  }
}

function setCaptureButtons(isConnected) {
  const connectButton = getEl('connectButton');
  const disconnectButton = getEl('disconnectButton');

  if (connectButton) connectButton.disabled = isConnected;
  if (disconnectButton) disconnectButton.disabled = !isConnected;
}

function toHex(dataView) {
  const bytes = new Uint8Array(
    dataView.buffer,
    dataView.byteOffset,
    dataView.byteLength
  );

  return Array.from(bytes)
    .map(byte => byte.toString(16).padStart(2, '0').toUpperCase())
    .join('-');
}

function decodePacket0E(bytes) {
  if (bytes.length !== 20 || bytes[5] !== 0x0E) {
    return null;
  }

  const result = {};
  const spo2 = bytes[16];
  const diastolic = bytes[17];
  const systolic = bytes[18];
  const hr = bytes[19];

  if (spo2 >= 85 && spo2 <= 100) {
    result.spo2_percent = spo2;
  }

  if (diastolic >= 40 && diastolic <= 130 && systolic >= 70 && systolic <= 200) {
    result.bp_diastolic_mmhg = diastolic;
    result.bp_systolic_mmhg = systolic;
  }

  if (hr >= 40 && hr <= 220) {
    result.hr_bpm = hr;
  }

  return Object.keys(result).length ? result : null;
}

function decodePacket13(bytes) {
  if (bytes.length !== 9 || bytes[5] !== 0x13) {
    return null;
  }

  const rawHr = bytes[8];
  if (rawHr >= 40 && rawHr <= 220) {
    return { ecg_hr_bpm: rawHr };
  }

  return null;
}

function applyDecodedData(data) {
  if (!data) return;

  if (data.hr_bpm !== undefined) setFieldValue('hr_bpm', data.hr_bpm);
  if (data.spo2_percent !== undefined) setFieldValue('spo2_percent', data.spo2_percent);
  if (data.bp_systolic_mmhg !== undefined) setFieldValue('bp_systolic_mmhg', data.bp_systolic_mmhg);
  if (data.bp_diastolic_mmhg !== undefined) setFieldValue('bp_diastolic_mmhg', data.bp_diastolic_mmhg);
  if (data.ecg_hr_bpm !== undefined) setFieldValue('ecg_hr_bpm', data.ecg_hr_bpm);

  scheduleRealTimeAutoSaveIfReady();
}

function handleNotification(event) {
  const value = event.target.value;
  const bytes = new Uint8Array(value.buffer, value.byteOffset, value.byteLength);
  const packetType = bytes.length > 5 ? bytes[5] : 0x00;

  setText('lastPacket', toHex(value));

  if (packetType === 0x0E) {
    applyDecodedData(decodePacket0E(bytes));
  } else if (packetType === 0x13) {
    applyDecodedData(decodePacket13(bytes));
  }
}

async function connectT800() {
  try {
    if (!window.isSecureContext) {
      setText("connectionStatus", "Open PIRE over HTTPS to use Web Bluetooth.");
      return;
    }

    if (!navigator.bluetooth) {
      setText("connectionStatus", "Web Bluetooth is not available in this browser.");
      return;
    }

    setText("connectionStatus", "Select the T800 watch from the Bluetooth list...");

    const device = await navigator.bluetooth.requestDevice({
      acceptAllDevices: true,
      optionalServices: [NUS_SERVICE_UUID]
    });

    await connectToDeviceWithValidation(device);

  } catch (error) {
    setText("connectionStatus", "Error: " + error.message);
    setCaptureButtons(false);
  }
}

async function connectToDeviceWithValidation(device) {
  bluetoothDevice = device;
  bluetoothDevice.addEventListener("gattserverdisconnected", onDisconnected);

  setText("connectionStatus", `Connecting with ${device.name || "BLE device"}...`);
  gattServer = await bluetoothDevice.gatt.connect();

  let service;
  try {
    service = await gattServer.getPrimaryService(NUS_SERVICE_UUID);
  } catch (e) {
    if (bluetoothDevice?.gatt?.connected) bluetoothDevice.gatt.disconnect();
    setText(
      "connectionStatus",
      `The selected device (${device.name || "no name"}) does not expose the expected BLE service.`
    );
    setCaptureButtons(false);
    return;
  }

  txCharacteristic = await service.getCharacteristic(NUS_TX_UUID);
  txCharacteristic.removeEventListener("characteristicvaluechanged", handleNotification);
  await txCharacteristic.startNotifications();
  txCharacteristic.addEventListener("characteristicvaluechanged", handleNotification);

  setText(
    "connectionStatus",
    `Connected to ${device.name || "dispositivo BLE"}. Waiting for measurements...`
  );
  setCaptureButtons(true);
  startScheduledAutoSaveIfNeeded();
}

function onDisconnected() {
  setText('connectionStatus', 'Device disconnected.');
  gattServer = null;
  txCharacteristic = null;
  setCaptureButtons(false);
  stopAutoSave('Device disconnected.');
}

async function disconnectT800() {
  try {
    if (txCharacteristic) {
      txCharacteristic.removeEventListener('characteristicvaluechanged', handleNotification);
      try {
        await txCharacteristic.stopNotifications();
      } catch (e) {}
    }

    if (bluetoothDevice?.gatt?.connected) {
      bluetoothDevice.gatt.disconnect();
    }

    setText('connectionStatus', 'Capture Paused.');
    gattServer = null;
    txCharacteristic = null;
    setCaptureButtons(false);
    stopAutoSave('Capture paused.');
  } catch (error) {
    setText('connectionStatus', `Disconnect error: ${error.message}`);
  }
}

// --- Guardado automatico -------------------------------------------------

function getAutoSaveForm() {
  return getEl('formT800Observation');
}

function getFrecuenciaMonitoreo() {
  const form = getAutoSaveForm();
  return form ? (form.dataset.frecuencia || 'manual') : 'manual';
}

function getCombinedVitalsValues() {
  const values = {};
  for (const field of COMBINED_VITALS_FIELDS) {
    const el = getEl(field);
    const value = el ? el.value.trim() : '';
    if (!value) return null;
    values[field] = value;
  }
  return values;
}

function valuesEqual(a, b) {
  if (!a || !b) return false;
  return COMBINED_VITALS_FIELDS.every(field => a[field] === b[field]);
}

function scheduleRealTimeAutoSaveIfReady() {
  if (getFrecuenciaMonitoreo() !== 'tiempo_real' || !getEl('autoSaveCard')) return;

  if (autoSaveDebounceId) clearTimeout(autoSaveDebounceId);
  autoSaveDebounceId = setTimeout(() => {
    const values = getCombinedVitalsValues();
    if (values && !valuesEqual(values, lastAutoSavedValues)) {
      performAutoSave();
    }
  }, 1500);
}

function startScheduledAutoSaveIfNeeded() {
  const frecuencia = getFrecuenciaMonitoreo();
  if (!getEl('autoSaveCard') || frecuencia === 'manual' || frecuencia === 'tiempo_real') return;

  const intervalMs = frecuencia === 'cada_hora' ? 60 * 60 * 1000 : 6 * 60 * 60 * 1000;
  setText('autoSaveStatus', 'Connected — waiting for the next scheduled snapshot.');
  if (autoSaveIntervalId) clearInterval(autoSaveIntervalId);
  autoSaveIntervalId = setInterval(performAutoSave, intervalMs);
}

function scheduleAutoSaveRetry(message) {
  const frecuencia = getFrecuenciaMonitoreo();
  const scheduled = frecuencia === 'cada_hora' || frecuencia === 'cada_6_horas';
  if (!scheduled || !autoSaveIntervalId || autoSaveRetries >= AUTO_SAVE_MAX_RETRIES) {
    autoSaveRetries = 0;
    setText('autoSaveStatus', `Last snapshot failed: ${message}. Retrying on the next cycle.`);
    return;
  }
  autoSaveRetries += 1;
  setText('autoSaveStatus', `Last snapshot failed: ${message}. Retrying in 2 minutes (attempt ${autoSaveRetries} of ${AUTO_SAVE_MAX_RETRIES}).`);
  if (autoSaveRetryId) clearTimeout(autoSaveRetryId);
  autoSaveRetryId = setTimeout(() => {
    autoSaveRetryId = null;
    performAutoSave();
  }, AUTO_SAVE_RETRY_MS);
}

function stopAutoSave(reason) {
  if (autoSaveRetryId) {
    clearTimeout(autoSaveRetryId);
    autoSaveRetryId = null;
  }
  autoSaveRetries = 0;
  if (autoSaveIntervalId) {
    clearInterval(autoSaveIntervalId);
    autoSaveIntervalId = null;
  }
  if (autoSaveDebounceId) {
    clearTimeout(autoSaveDebounceId);
    autoSaveDebounceId = null;
  }
  if (getEl('autoSaveCard') && reason) {
    setText('autoSaveStatus', reason);
  }
}

async function performAutoSave() {
  const form = getAutoSaveForm();
  if (!form || autoSaveInFlight) return;

  const values = getCombinedVitalsValues();
  if (!values) {
    setText('autoSaveStatus', 'Waiting for a complete reading from the device...');
    return;
  }

  const metodo = getEl('metodo');
  const sitio = getEl('sitiomedicion');
  const notas = getEl('notas');
  if (!metodo?.value || !sitio?.value || !notas?.value.trim()) {
    setText('autoSaveStatus', 'Fill in Method, Measurement Site and Notes to enable automatic saving.');
    return;
  }

  autoSaveInFlight = true;
  setText('autoSaveStatus', 'Saving snapshot...');

  try {
    const formData = new FormData(form);
    formData.set('auto_save', '1');

    const response = await fetch(window.location.href, {
      method: 'POST',
      body: formData,
      headers: { 'X-Requested-With': 'XMLHttpRequest' }
    });

    const result = await response.json().catch(() => null);

    if (!response.ok || !result || result.status !== 'ok') {
      const message = result?.message || `HTTP ${response.status}`;
      scheduleAutoSaveRetry(message);
      return;
    }

    autoSaveRetries = 0;
    lastAutoSavedValues = values;
    autoSaveCount += 1;
    setText('autoSaveCount', String(autoSaveCount));
    setText('autoSaveStatus', 'Connected — monitoring active.');

    const log = getEl('autoSaveLog');
    if (log) {
      const item = document.createElement('li');
      const time = new Date().toLocaleTimeString();
      item.textContent = `${time} — HR ${values.hr_bpm} bpm, SpO2 ${values.spo2_percent}%, BP ${values.bp_systolic_mmhg}/${values.bp_diastolic_mmhg} mmHg`;
      log.prepend(item);
    }
  } catch (error) {
    scheduleAutoSaveRetry(error.message);
  } finally {
    autoSaveInFlight = false;
  }
}

document.addEventListener('DOMContentLoaded', function () {
  const connectButton = getEl('connectButton');
  const disconnectButton = getEl('disconnectButton');
  const form = getEl('formT800Observation');

  if (connectButton) {
    connectButton.addEventListener('click', connectT800);
  }

  if (disconnectButton) {
    disconnectButton.addEventListener('click', disconnectT800);
  }

  if (form) {
    form.addEventListener('submit', async function (event) {
      const confirmed = window.confirm(
        'Are you sure you want to save this observation? Please check the values before continuing.'
      );

      if (!confirmed) {
        event.preventDefault();
        return;
      }

      stopAutoSave(null);

      try {
        await disconnectT800();
      } catch (e) {}
    });
  }
});
