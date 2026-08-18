// Cada fila de la lista navega a la ficha del paciente al hacer clic (la
// fila es un <div>, no un <a>, para poder anidar el botón de copiar sin
// meter un elemento interactivo dentro de otro).
document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.fila-paciente').forEach(function (fila) {
        fila.addEventListener('click', function () {
            window.location.href = fila.dataset.href;
        });
    });

    // Botón para copiar el número de documento sin tener que entrar a la
    // ficha — hay que evitar que el clic también dispare la navegación de
    // la fila.
    document.querySelectorAll('.btn-copiar-documento').forEach(function (boton) {
        boton.addEventListener('click', function (evento) {
            evento.preventDefault();
            evento.stopPropagation();

            const documento = boton.dataset.documento;
            const icono = boton.querySelector('i');

            navigator.clipboard.writeText(documento).then(function () {
                icono.classList.remove('bi-clipboard');
                icono.classList.add('bi-clipboard-check');
                boton.classList.add('btn-success');
                boton.classList.remove('btn-outline-secondary');

                setTimeout(function () {
                    icono.classList.remove('bi-clipboard-check');
                    icono.classList.add('bi-clipboard');
                    boton.classList.remove('btn-success');
                    boton.classList.add('btn-outline-secondary');
                }, 1500);
            });
        });
    });
});
