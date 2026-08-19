// =============================================================================
// GRAFICAS DE TENDENCIA — observaciones de un paciente a lo largo del tiempo
// -----------------------------------------------------------------------------
// Lee los datos embebidos en <script type="application/json" id="trend-data">
// (uno por tipo de senal LOINC: frecuencia cardiaca, respiratoria, etc.) y
// dibuja, por cada uno, una linea SVG con marcadores coloreados segun la
// interpretacion clinica (Normal / Alto-Bajo / Critico), mas un crosshair con
// tooltip que sigue al mouse o al foco de teclado.
// =============================================================================

(function () {
    'use strict';

    var STATUS_COLOR = { N: 'var(--trend-good)', L: 'var(--trend-warning)', H: 'var(--trend-warning)', HH: 'var(--trend-critical)' };
    var STATUS_LABEL = { N: 'Normal', L: 'Bajo', H: 'Alto', HH: 'Crítico' };

    function parseDate(iso) {
        var d = new Date(iso);
        return isNaN(d.getTime()) ? null : d;
    }

    function formatDate(d) {
        return d.toLocaleDateString('es-CO', { day: '2-digit', month: 'short', year: 'numeric' });
    }

    function buildChart(container, series) {
        var points = series.points
            .map(function (p) { return { date: parseDate(p.date), value: Number(p.value), code: p.interpretation_code, label: p.interpretation_display }; })
            .filter(function (p) { return p.date !== null && !isNaN(p.value); });

        if (points.length === 0) return;

        var width = container.clientWidth || 480;
        var height = 200;
        var margin = { top: 16, right: 16, bottom: 28, left: 44 };
        var innerW = width - margin.left - margin.right;
        var innerH = height - margin.top - margin.bottom;

        var minDate = points[0].date.getTime();
        var maxDate = points[points.length - 1].date.getTime();
        var dateSpan = Math.max(maxDate - minDate, 1);

        var values = points.map(function (p) { return p.value; });
        var minVal = Math.min.apply(null, values);
        var maxVal = Math.max.apply(null, values);
        if (minVal === maxVal) { minVal -= 1; maxVal += 1; }
        var pad = (maxVal - minVal) * 0.1;
        minVal -= pad; maxVal += pad;

        function x(d) { return margin.left + ((d.getTime() - minDate) / dateSpan) * innerW; }
        function y(v) { return margin.top + innerH - ((v - minVal) / (maxVal - minVal)) * innerH; }

        var svgNS = 'http://www.w3.org/2000/svg';
        var svg = document.createElementNS(svgNS, 'svg');
        svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
        svg.setAttribute('class', 'trend-svg');
        svg.setAttribute('role', 'img');
        svg.setAttribute('aria-label', 'Tendencia de ' + series.type);

        // Gridlines (horizontal, hairline, recessive) — 3 reference lines.
        for (var g = 0; g <= 2; g++) {
            var gv = minVal + ((maxVal - minVal) * g / 2);
            var gy = y(gv);
            var line = document.createElementNS(svgNS, 'line');
            line.setAttribute('x1', margin.left); line.setAttribute('x2', width - margin.right);
            line.setAttribute('y1', gy); line.setAttribute('y2', gy);
            line.setAttribute('class', 'trend-grid');
            svg.appendChild(line);
            var label = document.createElementNS(svgNS, 'text');
            label.setAttribute('x', margin.left - 8); label.setAttribute('y', gy + 3);
            label.setAttribute('class', 'trend-axis-label'); label.setAttribute('text-anchor', 'end');
            label.textContent = Math.round(gv * 10) / 10;
            svg.appendChild(label);
        }

        // Line (2px, round join/cap).
        var pathD = points.map(function (p, i) {
            return (i === 0 ? 'M' : 'L') + x(p.date) + ',' + y(p.value);
        }).join(' ');
        var path = document.createElementNS(svgNS, 'path');
        path.setAttribute('d', pathD);
        path.setAttribute('class', 'trend-line');
        svg.appendChild(path);

        // Markers (>=8px, status color, 2px surface ring).
        var markerGroup = document.createElementNS(svgNS, 'g');
        points.forEach(function (p) {
            var dot = document.createElementNS(svgNS, 'circle');
            dot.setAttribute('cx', x(p.date)); dot.setAttribute('cy', y(p.value));
            dot.setAttribute('r', 5);
            dot.setAttribute('class', 'trend-dot');
            dot.style.fill = STATUS_COLOR[p.code] || 'var(--trend-muted)';
            markerGroup.appendChild(dot);
        });
        svg.appendChild(markerGroup);

        // Crosshair (hidden until hover/focus).
        var crosshair = document.createElementNS(svgNS, 'line');
        crosshair.setAttribute('y1', margin.top); crosshair.setAttribute('y2', height - margin.bottom);
        crosshair.setAttribute('class', 'trend-crosshair'); crosshair.style.display = 'none';
        svg.appendChild(crosshair);

        // Transparent hit layer >= 24px tall, tracks pointer, snaps to nearest point.
        var hitLayer = document.createElementNS(svgNS, 'rect');
        hitLayer.setAttribute('x', margin.left); hitLayer.setAttribute('y', 0);
        hitLayer.setAttribute('width', innerW); hitLayer.setAttribute('height', height);
        hitLayer.setAttribute('fill', 'transparent');
        hitLayer.setAttribute('tabindex', '0');
        svg.appendChild(hitLayer);

        var tooltip = document.createElement('div');
        tooltip.className = 'trend-tooltip';
        tooltip.style.display = 'none';
        container.style.position = 'relative';

        function nearestPoint(px) {
            var best = points[0], bestDist = Infinity;
            points.forEach(function (p) {
                var d = Math.abs(x(p.date) - px);
                if (d < bestDist) { bestDist = d; best = p; }
            });
            return best;
        }

        function showTooltip(p) {
            crosshair.style.display = 'block';
            crosshair.setAttribute('x1', x(p.date)); crosshair.setAttribute('x2', x(p.date));
            tooltip.style.display = 'block';
            tooltip.innerHTML = '';
            var valueEl = document.createElement('div');
            valueEl.className = 'trend-tooltip-value';
            valueEl.textContent = p.value + ' ' + series.unit;
            var dateEl = document.createElement('div');
            dateEl.className = 'trend-tooltip-date';
            dateEl.textContent = formatDate(p.date);
            var statusEl = document.createElement('div');
            statusEl.className = 'trend-tooltip-status';
            statusEl.textContent = STATUS_LABEL[p.code] || p.label || '';
            tooltip.appendChild(valueEl); tooltip.appendChild(dateEl); tooltip.appendChild(statusEl);

            var relX = x(p.date);
            tooltip.style.left = Math.min(Math.max(relX - 50, 4), width - 104) + 'px';
            tooltip.style.top = (y(p.value) - 64) + 'px';
        }

        function hideTooltip() {
            crosshair.style.display = 'none';
            tooltip.style.display = 'none';
        }

        var currentFocused = null;

        hitLayer.addEventListener('pointermove', function (evt) {
            var rect = svg.getBoundingClientRect();
            var px = ((evt.clientX - rect.left) / rect.width) * width;
            showTooltip(nearestPoint(px));
        });
        hitLayer.addEventListener('pointerleave', hideTooltip);
        hitLayer.addEventListener('focus', function () { showTooltip(points[points.length - 1]); });
        hitLayer.addEventListener('blur', hideTooltip);
        hitLayer.addEventListener('keydown', function (evt) {
            var idx = points.indexOf(currentFocused || points[points.length - 1]);
            if (evt.key === 'ArrowLeft' && idx > 0) { currentFocused = points[idx - 1]; showTooltip(currentFocused); }
            if (evt.key === 'ArrowRight' && idx < points.length - 1) { currentFocused = points[idx + 1]; showTooltip(currentFocused); }
        });

        container.appendChild(svg);
        container.appendChild(tooltip);
    }

    document.addEventListener('DOMContentLoaded', function () {
        var dataEl = document.getElementById('trend-data');
        if (!dataEl) return;
        var series = JSON.parse(dataEl.textContent || '[]');
        series.forEach(function (s) {
            var container = document.querySelector('.trend-chart[data-code="' + s.code + '"]');
            if (container) buildChart(container, s);
        });
    });
})();
