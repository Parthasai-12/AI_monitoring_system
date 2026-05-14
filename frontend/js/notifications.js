/* ── Notifications Page Logic ──────────────────────── */

(function () {

    // ── Load Alert Log ──────────────────────────────
    async function loadAlerts() {
        try {
            const res = await fetch('/api/alerts');
            const data = await res.json();
            const container = document.getElementById('alert-log');

            if (!data.alerts || data.alerts.length === 0) {
                container.innerHTML = `<div class="notif-empty"><span class="led green pulse"></span><span class="mono text-xs"> ALL SYSTEMS NOMINAL</span></div>`;
                return;
            }

            container.innerHTML = data.alerts.map(a => {
                const isTest = a.status === 'TEST';
                const cls = isTest ? '' : (a.status === 'FIRED' ? 'danger' : 'warning');
                return `
                    <div class="alert-entry ${cls}">
                        <div class="ae-info">
                            <span class="ae-ts">${new Date(a.timestamp).toLocaleString()}</span>
                            <span class="ae-name">${a.contact_name || 'System'}</span>
                            <span class="ae-detail">${a.role || ''} · ${a.email || ''}</span>
                        </div>
                        <span class="badge ${isTest ? 'normal' : 'danger'}">${a.status}</span>
                    </div>
                `;
            }).join('');
        } catch (e) {
            console.error('Failed to load alerts:', e);
        }
    }

    // ── Load Contacts ───────────────────────────────
    async function loadContacts() {
        try {
            const res = await fetch('/api/contacts');
            const data = await res.json();
            const container = document.getElementById('contacts-list');

            if (!data.contacts || data.contacts.length === 0) {
                container.innerHTML = `<div class="text-dim text-xs mono" style="padding:16px;text-align:center;">NO CONTACTS CONFIGURED</div>`;
                return;
            }

            container.innerHTML = data.contacts.map(c => `
                <div class="contact-card" data-id="${c.id}">
                    <div class="cc-info">
                        <div class="cc-name">${c.name}</div>
                        <div class="cc-role">${c.role}</div>
                        <div class="cc-email">${c.email || ''} ${c.phone ? '· ' + c.phone : ''}</div>
                    </div>
                    <div class="cc-actions">
                        <label class="toggle-switch">
                            <input type="checkbox" ${c.enabled ? 'checked' : ''} onchange="toggleContact('${c.id}', this.checked)">
                            <span class="toggle-slider"></span>
                        </label>
                        <button class="skeuo-btn" style="padding:6px 10px;font-size:9px;" onclick="testAlert('${c.id}', '${c.name}', '${c.role}', '${c.email || ''}')">TEST</button>
                        <button class="skeuo-btn danger" style="padding:6px 10px;font-size:9px;" onclick="deleteContactById('${c.id}')">✕</button>
                    </div>
                </div>
            `).join('');
        } catch (e) {
            console.error('Failed to load contacts:', e);
        }
    }

    // ── Add Contact ─────────────────────────────────
    document.getElementById('add-contact-btn')?.addEventListener('click', async () => {
        const name = document.getElementById('c-name').value.trim();
        const role = document.getElementById('c-role').value;
        const email = document.getElementById('c-email').value.trim();
        const phone = document.getElementById('c-phone').value.trim();

        if (!name) return;

        await fetch('/api/contacts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, role, email, phone, enabled: true })
        });

        document.getElementById('c-name').value = '';
        document.getElementById('c-email').value = '';
        document.getElementById('c-phone').value = '';
        loadContacts();
    });

    // ── Toggle Contact ──────────────────────────────
    window.toggleContact = async function (id, enabled) {
        await fetch('/api/contacts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id, enabled })
        });
    };

    // ── Delete Contact ──────────────────────────────
    window.deleteContactById = async function (id) {
        await fetch(`/api/contacts/${id}`, { method: 'DELETE' });
        loadContacts();
    };

    // ── Test Alert ──────────────────────────────────
    window.testAlert = async function (id, name, role, email) {
        const res = await fetch('/api/notifications/test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, role, email })
        });

        if (res.ok) {
            // Flash green on button
            const btn = document.querySelector(`[data-id="${id}"] .skeuo-btn:not(.danger)`);
            if (btn) {
                btn.style.borderColor = 'var(--success)';
                btn.style.color = 'var(--success)';
                btn.textContent = '✓ SENT';
                setTimeout(() => {
                    btn.style.borderColor = '';
                    btn.style.color = '';
                    btn.textContent = 'TEST';
                }, 2000);
            }

            // Show toast
            const toast = document.getElementById('alert-toast');
            const msg = document.getElementById('toast-message');
            msg.textContent = `TEST ALERT LOGGED → ${name} · ${role} · ${new Date().toLocaleTimeString()}`;
            toast.classList.add('visible');
            toast.querySelector('.toast-bar').style.borderColor = 'rgba(0,255,136,0.3)';
            toast.querySelector('.toast-bar').style.color = 'var(--success)';
            setTimeout(() => {
                toast.classList.remove('visible');
                toast.querySelector('.toast-bar').style.borderColor = '';
                toast.querySelector('.toast-bar').style.color = '';
            }, 3000);

            loadAlerts();
        }
    };

    // ── Notification Threshold ──────────────────────
    document.querySelectorAll('#notif-threshold .seg-btn').forEach(btn => {
        btn.addEventListener('click', async function () {
            this.parentElement.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ notification_threshold: this.dataset.val })
            });
        });
    });

    // ── Alert WS event → refresh ────────────────────
    ws.on('alert', () => {
        setTimeout(loadAlerts, 500);
    });

    // ── Page Change Handler ─────────────────────────
    window.addEventListener('page-change', (e) => {
        if (e.detail.page === 'notifications') {
            loadAlerts();
            loadContacts();
        }
    });

    // Init
    loadAlerts();
    loadContacts();
})();
