/* PHLS demo: the real dashboard (index.html = phls_assets/dash.html) with sample data.
   This file is loaded before the dashboard and answers its requests itself:
   - dash_<profile>.json / .h.json: the sample data in data/, every time moved so the newest run is "just now";
   - api/settings: the profile list, the settings, the countdown; changes are kept in this browser only.
   Made by tools/demo/build.sh. */
(function () {
    'use strict';
    const PROFILES = ['unbound', 'dnscrypt-proxy', 'multi-upstream'];
    const EVERY = 10;                       // minutes between runs, as in the sample history
    const AGO = 95;                         // the newest run was this many seconds ago when the page opened
    const INSTALL = 'https://github.com/panoc/pihole-latency-stats#-install';
    const KEY = 'phls_demo_values';          // settings "saved" in this browser
    const realFetch = window.fetch.bind(window);

    // open on the Unbound profile when no profile is asked for
    const url = new URL(location.href);
    if (!PROFILES.includes(url.searchParams.get('p'))) { url.searchParams.set('p', 'unbound'); history.replaceState(null, '', url); }

    const pad = (n) => String(n).padStart(2, '0');
    const fmt = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
    const parse = (s) => { const m = /^(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)$/.exec(s || ''); return m ? new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]) : null; };
    const openedAt = Date.now();
    const lastRun = () => openedAt - AGO * 1000 + Math.floor((Date.now() - openedAt) / (EVERY * 60000)) * EVERY * 60000;   // "runs" keep coming every 10 min
    const shiftOf = {};                     // per profile: ms to add to the sample's times

    const json = (o, status) => new Response(JSON.stringify(o), { status: status || 200, headers: { 'Content-Type': 'application/json' } });
    const saved = () => { try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { return {}; } };
    const keep = (p, vals) => { const all = saved(); all[p] = Object.assign(all[p] || {}, vals); try { localStorage.setItem(KEY, JSON.stringify(all)); } catch (e) {} };
    let settingsData = null;
    const settings = async () => settingsData || (settingsData = await (await realFetch('data/settings.json', { cache: 'no-cache' })).json());

    async function snapshot(p) {
        const d = await (await realFetch(`data/dash_${p}.json`, { cache: 'no-cache' })).json();
        const t = parse(d.date), now = new Date(lastRun());
        shiftOf[p] = t ? now - t : 0;
        d.date = fmt(now); d.epoch = Math.floor(now / 1000); d.hostname = 'demo';
        return d;
    }
    async function historyOf(p) {
        if (shiftOf[p] === undefined) await snapshot(p);
        const h = await (await realFetch(`data/dash_${p}.h.json`, { cache: 'no-cache' })).json();
        const s = shiftOf[p];
        h.forEach(e => { const t = parse(e.date); if (t) e.date = fmt(new Date(+t + s)); });
        return h;
    }
    const runInfo = () => ({ epoch: Math.floor(lastRun() / 1000), seconds: 1.4, ok: true });
    const NOPE = { ok: false, error: 'Demo: there is no Pi behind this page, so nothing runs or changes. Install PHLS to try it for real.' };

    async function api(input, init) {
        const u = new URL(typeof input === 'string' ? input : input.url, location.href);
        const method = (init && init.method) || 'GET';
        if (method === 'POST') {
            const body = new URLSearchParams((init && init.body) || '');
            if (body.get('action') !== 'save') return json(NOPE);
            const vals = {}; body.forEach((v, k) => { if (k.startsWith('set_')) vals[k.slice(4)] = v; });
            keep(body.get('p'), vals);
            const layoutOnly = Object.keys(vals).length === 1 && 'DASH_LAYOUT' in vals;
            return json({ ok: true, changed: 0, message: layoutOnly ? 'Demo: layout kept in this browser.'
                : 'Demo: kept in this browser only. The sample data stays the same.' });
        }
        const action = u.searchParams.get('action'), p = u.searchParams.get('p');
        if (action === 'overview') {
            return json({ ok: true, version: 'demo', build: '', latest: null, update_available: false, auth: 'none', action: null, pending: false,
                profiles: PROFILES.map(n => ({ name: n, type: 'dashboard', every: String(EVERY), filter: '', last_run: runInfo(), report_time: null, running: false })) });
        }
        if (action === 'sched') {
            const now = Math.floor(Date.now() / 1000), next = Math.floor(lastRun() / 1000) + EVERY * 60;
            const v = (saved()[p] || {});
            return json({ ok: true, type: 'dashboard', now, next, every: String(EVERY), running: false, last_run: runInfo(), layout: v.DASH_LAYOUT || '' });
        }
        if (action === 'report') return json({ ok: false, error: 'No report in the demo.' });
        // a profile's settings
        const s = await settings(), name = PROFILES.includes(p) ? p : PROFILES[0];
        const values = Object.assign({}, s.values[name] || {}, saved()[name] || {});
        return json({ ok: true, profile: name, profile_type: 'dashboard', profiles: PROFILES, types: Object.fromEntries(PROFILES.map(n => [n, 'dashboard'])),
            auth: 'none', pending: false, status: null, schema: s.schema, values });
    }

    window.fetch = async function (input, init) {
        const raw = typeof input === 'string' ? input : (input && input.url) || '';
        const path = new URL(raw, location.href).pathname.split('/').pop();
        let m;
        try {
            if ((m = /^dash_(.+)\.h\.json$/.exec(path))) return json(await historyOf(decodeURIComponent(m[1])));
            if ((m = /^dash_(.+)\.json$/.exec(path))) return json(await snapshot(decodeURIComponent(m[1])));
            if (path === 'version') return new Response('s=0.0.0\nd=0.0.0\n');   // never "update available"
            if (raw.includes('api/settings')) return await api(input, init);
        } catch (e) { return json({ ok: false, error: 'Demo: ' + e.message }, 500); }
        return realFetch(input, init);
    };

    // banner, and the settings' password note in demo words
    const css = `#demoBar{background:#1d6fa5;color:#fff;text-align:center;font:600 14px/1.4 system-ui,sans-serif;padding:7px 10px;position:relative;z-index:10}
        #demoBar a{color:#fff;text-decoration:underline;margin-left:6px;white-space:nowrap}`;
    document.addEventListener('DOMContentLoaded', () => {
        const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
        const bar = document.createElement('div'); bar.id = 'demoBar';
        bar.innerHTML = `Demo with sample data · <a href="${INSTALL}" target="_blank" rel="noopener">Install PHLS →</a>`;
        document.body.prepend(bar);
        new MutationObserver(() => {
            document.querySelectorAll('.set-note, .set-msg, #setAuthNote').forEach(el => {
                if (/no password set/i.test(el.textContent)) el.textContent = 'Demo: you can change anything here; it is kept in this browser only.';
            });
        }).observe(document.body, { childList: true, subtree: true });
    });
})();
