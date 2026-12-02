// Recuadro de firma dibujada con el mouse (o el dedo, en pantalla táctil)
// para anexos que firma directamente el profesional autenticado (no pasa
// por el flujo de OTP por correo que usa el paciente). Antes de enviar el
// formulario, exige que se haya dibujado algo y vuelca el canvas a un
// input oculto como PNG en base64 (data URL) — salvo que se pase
// opcional=true (p.ej. la firma del estudiante en formación en el cierre
// de la historia clínica, que puede quedar en blanco), en cuyo caso un
// canvas vacío simplemente se guarda como cadena vacía, sin bloquear el
// envío del formulario.
function inicializarFirmaCanvas(canvasId, hiddenInputId, limpiarBtnId, opcional) {
    const canvas = document.getElementById(canvasId);
    const hiddenInput = document.getElementById(hiddenInputId);
    if (!canvas || !hiddenInput) return;

    const ctx = canvas.getContext('2d');
    ctx.strokeStyle = '#1a1a2e';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    let dibujando = false;
    let firmaDibujada = false;

    function posicion(evento) {
        const rect = canvas.getBoundingClientRect();
        const punto = evento.touches && evento.touches.length ? evento.touches[0] : evento;
        return {
            x: (punto.clientX - rect.left) * (canvas.width / rect.width),
            y: (punto.clientY - rect.top) * (canvas.height / rect.height),
        };
    }

    function empezar(evento) {
        evento.preventDefault();
        dibujando = true;
        const p = posicion(evento);
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
    }

    function mover(evento) {
        if (!dibujando) return;
        evento.preventDefault();
        const p = posicion(evento);
        ctx.lineTo(p.x, p.y);
        ctx.stroke();
        firmaDibujada = true;
    }

    function terminar() {
        dibujando = false;
    }

    canvas.addEventListener('mousedown', empezar);
    canvas.addEventListener('mousemove', mover);
    window.addEventListener('mouseup', terminar);
    canvas.addEventListener('touchstart', empezar, { passive: false });
    canvas.addEventListener('touchmove', mover, { passive: false });
    canvas.addEventListener('touchend', terminar);

    const limpiarBtn = document.getElementById(limpiarBtnId);
    if (limpiarBtn) {
        limpiarBtn.addEventListener('click', function () {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            firmaDibujada = false;
        });
    }

    const form = canvas.closest('form');
    if (form) {
        form.addEventListener('submit', function (evento) {
            if (!firmaDibujada) {
                if (opcional) {
                    hiddenInput.value = '';
                    return;
                }
                evento.preventDefault();
                alert('Por favor dibuje su firma en el recuadro antes de guardar.');
                return false;
            }
            hiddenInput.value = canvas.toDataURL('image/png');
        });
    }
}
