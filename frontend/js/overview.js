/* ── Overview Page Logic ──────────────────────────── */

(function () {
    let resonanceChart = null;
    let fftChart = null;
    const sessionStart = Date.now();
    const resonanceData = [];
    const MAX_POINTS = 120;

    // ── Source Toggle ────────────────────────────────
    document.querySelectorAll('.source-toggle .seg-btn').forEach(btn => {
        btn.addEventListener('click', function () {
            this.parentElement.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');

            const source = this.dataset.source;
            const videoBar = document.getElementById('video-input-bar');

            if (source === 'video') {
                videoBar.style.display = 'flex';
            } else {
                videoBar.style.display = 'none';
                fetch('/api/source', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ type: 'webcam' })
                });
            }
        });
    });

    // Video file input handler
    const videoInput = document.getElementById('video-file-input');
    if (videoInput) {
        videoInput.addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            const reader = new FileReader();
            reader.onload = async () => {
                await fetch('/api/source', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        type: 'video',
                        video_data: reader.result
                    })
                });
            };
            reader.readAsDataURL(file);
        });
    }

    // ── Init Charts ─────────────────────────────────
    function initCharts() {
        const resCtx = document.getElementById('resonance-chart');
        const fftCtx = document.getElementById('fft-chart');

        if (!resCtx || !fftCtx) return;

        Chart.defaults.color = '#555568';
        Chart.defaults.borderColor = 'rgba(255,255,255,0.04)';
        Chart.defaults.font.family = "'JetBrains Mono', monospace";
        Chart.defaults.font.size = 10;

        resonanceChart = new Chart(resCtx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Global Resonance',
                    data: [],
                    borderColor: '#00ffc8',
                    backgroundColor: 'rgba(0,255,200,0.05)',
                    borderWidth: 1.5,
                    fill: true,
                    tension: 0.3,
                    pointRadius: 0,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 0 },
                plugins: { legend: { display: false } },
                scales: {
                    x: { display: true, grid: { display: false }, ticks: { maxTicksLimit: 6 } },
                    y: { display: true, grid: { color: 'rgba(255,255,255,0.03)' }, min: 0 }
                }
            }
        });

        fftChart = new Chart(fftCtx, {
            type: 'bar',
            data: {
                labels: [],
                datasets: [{
                    label: 'Magnitude',
                    data: [],
                    backgroundColor: 'rgba(0,212,255,0.4)',
                    borderColor: '#00d4ff',
                    borderWidth: 1,
                    borderRadius: 2,
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 0 },
                plugins: { legend: { display: false } },
                scales: {
                    x: { display: true, grid: { display: false }, title: { display: true, text: 'Hz', color: '#555568' } },
                    y: { display: true, grid: { color: 'rgba(255,255,255,0.03)' }, min: 0, max: 1 }
                }
            }
        });
    }

    // ── WebSocket Data Handler ───────────────────────
    ws.on('frame', (data) => {
        // Render camera feed with overlay
        mainCamera.renderFrame(data);

        // Update gauges
        healthGauge.draw(data.health_score || 0);
        updateThreatMeter(data.threat_level || 'NORMAL');
        updateVUMeter(data.amplitude || 0);

        // Update stat tiles
        document.getElementById('stat-freq').innerHTML = `${(data.frequency || 0).toFixed(2)}<span class="text-dim text-sm">Hz</span>`;
        document.getElementById('stat-amp').innerHTML = `${(data.amplitude || 0).toFixed(4)}<span class="text-dim text-sm">mm</span>`;
        document.getElementById('stat-joints').textContent = data.joint_count || 0;

        // Uptime
        const elapsed = Math.floor((Date.now() - sessionStart) / 1000);
        const hrs = String(Math.floor(elapsed / 3600)).padStart(2, '0');
        const mins = String(Math.floor((elapsed % 3600) / 60)).padStart(2, '0');
        const secs = String(elapsed % 60).padStart(2, '0');
        document.getElementById('stat-uptime').textContent = `${hrs}:${mins}:${secs}`;

        // System status updates
        if (data.detected) {
            document.getElementById('ss-target').textContent = (data.class_name || 'STRUCTURE').toUpperCase();
            document.getElementById('ss-target').closest('.status-line').querySelector('.led').className = 'led green pulse';
        } else {
            document.getElementById('ss-target').textContent = 'SCANNING...';
            document.getElementById('ss-target').closest('.status-line').querySelector('.led').className = 'led amber pulse';
        }

        // Update resonance chart
        if (resonanceChart) {
            const now = new Date().toLocaleTimeString();
            resonanceChart.data.labels.push(now);
            resonanceChart.data.datasets[0].data.push(data.amplitude || 0);

            if (resonanceChart.data.labels.length > MAX_POINTS) {
                resonanceChart.data.labels.shift();
                resonanceChart.data.datasets[0].data.shift();
            }
            resonanceChart.update('none');
        }

        // Update FFT chart
        if (fftChart && data.fft_spectrum && data.fft_spectrum.length > 0) {
            fftChart.data.labels = data.fft_spectrum.map(d => d.frequency.toFixed(1));
            fftChart.data.datasets[0].data = data.fft_spectrum.map(d => d.magnitude);

            // Highlight peak
            const maxIdx = data.fft_spectrum.reduce((mi, d, i, arr) => d.magnitude > arr[mi].magnitude ? i : mi, 0);
            fftChart.data.datasets[0].backgroundColor = data.fft_spectrum.map((_, i) =>
                i === maxIdx ? 'rgba(0,255,200,0.7)' : 'rgba(0,212,255,0.3)'
            );
            fftChart.update('none');
        }
    });

    // ── Load Incident Reports ───────────────────────
    async function loadIncidents() {
        try {
            const res = await fetch('/api/reports?limit=10');
            const data = await res.json();
            const list = document.getElementById('incident-list');

            if (!data.reports || data.reports.length === 0) {
                list.innerHTML = `<div class="incident-empty"><span class="led green pulse"></span><span class="mono text-xs">ALL SYSTEMS NOMINAL — NO INCIDENTS</span></div>`;
                return;
            }

            list.innerHTML = data.reports.map(r => `
                <div class="incident-card">
                    <img class="ic-thumb" src="${r.snapshot_url || ''}" alt="snapshot" onerror="this.style.display='none'">
                    <div class="ic-info">
                        <span class="ic-ts">${new Date(r.timestamp).toLocaleString()}</span>
                        <span class="ic-struct">${r.structure_id || 'Unknown'}</span>
                        <span class="ic-amp">Peak: ${r.amplitude?.toFixed(4) || '0'}mm</span>
                        <span class="badge ${(r.threat_level || '').toLowerCase()}">${r.threat_level || 'UNKNOWN'}</span>
                    </div>
                </div>
            `).join('');
        } catch (e) {
            console.error('Failed to load incidents:', e);
        }
    }

    // ── Alert Event → Refresh Incidents ─────────────
    ws.on('alert', () => {
        setTimeout(loadIncidents, 1000);
    });

    // Initialize
    initCharts();
    loadIncidents();
    setInterval(loadIncidents, 30000);
})();
