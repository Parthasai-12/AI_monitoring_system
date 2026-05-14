/* ── Historical Data Page Logic ────────────────────── */

(function () {
    let timelineChart = null;
    let currentPage = 0;
    const PAGE_SIZE = 20;
    let allReports = [];

    // ── Filter Bar ──────────────────────────────────
    document.querySelectorAll('#page-historical .segmented-control .seg-btn').forEach(btn => {
        btn.addEventListener('click', function () {
            this.parentElement.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
        });
    });

    document.getElementById('hist-filter-btn')?.addEventListener('click', loadData);
    document.getElementById('hist-prev')?.addEventListener('click', () => {
        if (currentPage > 0) { currentPage--; renderTable(); }
    });
    document.getElementById('hist-next')?.addEventListener('click', () => {
        if ((currentPage + 1) * PAGE_SIZE < allReports.length) { currentPage++; renderTable(); }
    });

    // ── Load Data ───────────────────────────────────
    async function loadData() {
        try {
            const structureType = document.querySelector('#page-historical .segmented-control .seg-btn.active')?.dataset.type;
            const params = new URLSearchParams({ limit: 500 });
            if (structureType && structureType !== 'All') params.append('structure_type', structureType);

            const res = await fetch(`/api/reports?${params}`);
            const data = await res.json();
            allReports = data.reports || [];
            currentPage = 0;
            renderTable();
            renderTimeline();
        } catch (e) {
            console.error('Failed to load historical data:', e);
        }
    }

    // ── Render Timeline Chart ───────────────────────
    function renderTimeline() {
        const ctx = document.getElementById('timeline-chart');
        if (!ctx) return;

        if (timelineChart) timelineChart.destroy();

        const sorted = [...allReports].reverse();

        timelineChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: sorted.map(r => new Date(r.timestamp).toLocaleString()),
                datasets: [
                    {
                        label: 'Amplitude (mm)',
                        data: sorted.map(r => r.amplitude),
                        borderColor: '#00ffc8',
                        backgroundColor: 'rgba(0,255,200,0.05)',
                        borderWidth: 1.5,
                        fill: true,
                        tension: 0.3,
                        pointRadius: 2,
                        yAxisID: 'y',
                    },
                    {
                        label: 'Frequency (Hz)',
                        data: sorted.map(r => r.frequency),
                        borderColor: '#00d4ff',
                        backgroundColor: 'rgba(0,212,255,0.05)',
                        borderWidth: 1.5,
                        fill: true,
                        tension: 0.3,
                        pointRadius: 2,
                        yAxisID: 'y1',
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: {
                    legend: { display: true, labels: { font: { family: "'JetBrains Mono', monospace", size: 10 }, boxWidth: 12 } },
                },
                scales: {
                    x: { display: true, grid: { display: false }, ticks: { maxTicksLimit: 8 } },
                    y: { display: true, position: 'left', grid: { color: 'rgba(255,255,255,0.03)' }, title: { display: true, text: 'Amplitude (mm)' } },
                    y1: { display: true, position: 'right', grid: { display: false }, title: { display: true, text: 'Frequency (Hz)' } },
                }
            }
        });
    }

    // ── Render Table ────────────────────────────────
    function renderTable() {
        const tbody = document.getElementById('hist-tbody');
        if (!tbody) return;

        const start = currentPage * PAGE_SIZE;
        const page = allReports.slice(start, start + PAGE_SIZE);

        if (page.length === 0) {
            tbody.innerHTML = `<tr><td colspan="9" class="text-dim text-xs mono" style="text-align:center;padding:40px;">NO RECORDS</td></tr>`;
            return;
        }

        tbody.innerHTML = page.map((r, i) => {
            const isDanger = r.threat_level === 'DANGER';
            return `
                <tr class="${isDanger ? 'danger-row' : ''}">
                    <td>${new Date(r.timestamp).toLocaleString()}</td>
                    <td>${r.structure_id || '—'}</td>
                    <td>${r.frequency?.toFixed(2) || '—'} Hz</td>
                    <td>${r.amplitude?.toFixed(4) || '—'} mm</td>
                    <td>${Math.round(r.health_score) || '—'}</td>
                    <td><span class="badge ${(r.threat_level || '').toLowerCase()}">${r.threat_level || '—'}</span></td>
                    <td>${(r.confidence * 100)?.toFixed(1) || '—'}%</td>
                    <td>${r.snapshot_url ? '📸' : '—'}</td>
                    <td><button class="expand-btn" onclick="toggleExpandRow(this, '${r.snapshot_url || ''}')">▶</button></td>
                </tr>
            `;
        }).join('');

        document.getElementById('hist-page-info').textContent = `PAGE ${currentPage + 1} / ${Math.ceil(allReports.length / PAGE_SIZE) || 1}`;
    }

    // ── Expand Row ──────────────────────────────────
    window.toggleExpandRow = function (btn, snapshotUrl) {
        const row = btn.closest('tr');
        const next = row.nextElementSibling;

        if (next && next.classList.contains('expanded-row')) {
            next.remove();
            btn.textContent = '▶';
            return;
        }

        const expandedRow = document.createElement('tr');
        expandedRow.className = 'expanded-row';
        expandedRow.innerHTML = `<td colspan="9">${snapshotUrl ? `<img src="${snapshotUrl}" alt="Danger snapshot">` : '<span class="text-dim">No snapshot available</span>'}</td>`;
        row.after(expandedRow);
        btn.textContent = '▼';
    };

    // ── Page Change Handler ─────────────────────────
    window.addEventListener('page-change', (e) => {
        if (e.detail.page === 'historical') loadData();
    });

    // Initial load
    loadData();
})();
