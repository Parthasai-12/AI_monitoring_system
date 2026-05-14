/* ── Live Feed Page Logic ─────────────────────────── */

(function () {
    const sessionStart = Date.now();
    const confidenceHistory = [];
    const MAX_SPARK = 60;
    let sparkCtx = null;

    // ── Source Toggle (Live Feed page) ──────────────
    document.querySelectorAll('#page-livefeed .source-toggle .seg-btn').forEach(btn => {
        btn.addEventListener('click', function () {
            this.parentElement.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            fetch('/api/source', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ type: this.dataset.source })
            });
        });
    });

    // ── Sparkline ───────────────────────────────────
    function initSparkline() {
        const canvas = document.getElementById('lf-sparkline');
        if (canvas) sparkCtx = canvas.getContext('2d');
    }

    function drawSparkline() {
        if (!sparkCtx) return;
        const c = sparkCtx;
        const w = 140, h = 40;
        c.clearRect(0, 0, w, h);

        if (confidenceHistory.length < 2) return;

        const max = Math.max(...confidenceHistory, 1);
        c.beginPath();
        c.strokeStyle = '#00ffc8';
        c.lineWidth = 1.5;

        confidenceHistory.forEach((val, i) => {
            const x = (i / (MAX_SPARK - 1)) * w;
            const y = h - (val / max) * (h - 4) - 2;
            if (i === 0) c.moveTo(x, y);
            else c.lineTo(x, y);
        });
        c.stroke();

        // Fill
        c.lineTo((confidenceHistory.length - 1) / (MAX_SPARK - 1) * w, h);
        c.lineTo(0, h);
        c.closePath();
        c.fillStyle = 'rgba(0,255,200,0.05)';
        c.fill();
    }

    // ── WebSocket Data Handler (Live Feed) ──────────
    ws.on('frame', (data) => {
        // Render camera on live feed page canvas
        lfCamera.renderFrame(data);

        // Update data strip
        const el = (id) => document.getElementById(id);
        el('lf-freq').textContent = (data.frequency || 0).toFixed(2);
        el('lf-amp').textContent = (data.amplitude || 0).toFixed(2);
        el('lf-joints').textContent = data.joint_count || 0;
        el('lf-health').textContent = Math.round(data.health_score || 0);

        const threatEl = el('lf-threat');
        if (threatEl) {
            threatEl.textContent = data.threat_level || 'NORMAL';
            threatEl.className = {
                'NORMAL': 'text-accent',
                'WARNING': 'text-amber',
                'DANGER': 'text-danger'
            }[data.threat_level] || 'text-accent';
        }

        // Clock
        const elapsed = Math.floor((Date.now() - sessionStart) / 1000);
        const hrs = String(Math.floor(elapsed / 3600)).padStart(2, '0');
        const mins = String(Math.floor((elapsed % 3600) / 60)).padStart(2, '0');
        const secs = String(elapsed % 60).padStart(2, '0');
        el('lf-clock').textContent = `${hrs}:${mins}:${secs}`;

        // Frames odometer
        el('lf-frames').textContent = String(data.total_frames || 0).padStart(6, '0');

        // Sparkline
        confidenceHistory.push(data.confidence || 0);
        if (confidenceHistory.length > MAX_SPARK) confidenceHistory.shift();
        drawSparkline();
    });

    initSparkline();
})();
