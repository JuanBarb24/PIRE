function getEl(id) {
  return document.getElementById(id);
}

function setText(id, text) {
  const el = getEl(id);
  if (el) {
    el.textContent = text;
  }
}

function setHiddenValue(id, value) {
  const el = getEl(id);
  if (el) {
    el.value = value;
  }
}

function disableCaptureButtons() {
  const connectButton = getEl('connectButton');
  const disconnectButton = getEl('disconnectButton');

  if (connectButton) connectButton.disabled = true;
  if (disconnectButton) disconnectButton.disabled = true;
}

function enableInitialCaptureState() {
  const connectButton = getEl('connectButton');
  const disconnectButton = getEl('disconnectButton');

  if (connectButton) connectButton.disabled = false;
  if (disconnectButton) disconnectButton.disabled = true;
}

function detectPlatformLabel() {
  const ua = navigator.userAgent || '';

  if (/Android/i.test(ua)) return 'Android';
  if (/Windows/i.test(ua)) return 'Windows PC';
  if (/Macintosh|Mac OS X/i.test(ua)) return 'Mac PC';
  if (/Linux/i.test(ua) && !/Android/i.test(ua)) return 'Linux PC';
  if (/iPhone|iPad|iPod/i.test(ua)) return 'iOS/iPadOS';
  return 'Unknown device';
}

function evaluateT800Support() {
  const platform = detectPlatformLabel();
  const secure = window.isSecureContext;
  const bluetoothAvailable = typeof navigator.bluetooth !== 'undefined';

  setText('deviceType', platform);

  if (!secure) {
    setHiddenValue('captureMode', 'unsupported');
    setText('captureModeLabel', 'Unsupported');
    setText(
      'connectionStatus',
      'PIRE requires HTTPS to use Web Bluetooth with the T800.'
    );
    disableCaptureButtons();
    return;
  }

  if (!bluetoothAvailable) {
    setHiddenValue('captureMode', 'unsupported');
    setText('captureModeLabel', 'Unsupported');
    setText(
      'connectionStatus',
      'This browser or device is not compatible with Web Bluetooth for the T800.'
    );
    disableCaptureButtons();
    return;
  }

  setHiddenValue('captureMode', 'web-bluetooth');
  setText('captureModeLabel', 'Web Bluetooth');
  setText(
    'connectionStatus',
    'Compatible device. Click “Start Live Capture” to connect the T800.'
  );
  enableInitialCaptureState();
}

document.addEventListener('DOMContentLoaded', evaluateT800Support);
