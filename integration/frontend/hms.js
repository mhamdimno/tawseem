// Shared by the HIMS pages: the glass appbar (brand + user chip + pill nav) and a helper to call the
// HIMS API (which reads/writes the database). Frontend only — the backend contract is unchanged.
const rs = (n) => (n === '' || n == null ? '' : Number(n).toLocaleString('en-US'));
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
const param = (k) => new URLSearchParams(location.search).get(k);

async function api(path, body) {
  const options = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {};
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

// Glass appbar: brand, signed-in user chip and a pill nav (current page highlighted), then the breadcrumb.
const page = location.pathname.split('/').pop() || 'patients.html';
const links = [['patients.html', 'Patients'], ['claims.html', 'Insurance Claims'],
  ['reconcile.html', 'Claim Reconciliation <sup class="new">NEW</sup>'],
  ['dashboard.html', 'Operations Dashboard <sup class="new">NEW</sup>'], ['login.html', 'Logout']];
const hms = document.getElementById('hms');
hms.innerHTML = `
  <div class="appbar">
    <div class="appbar-inner">
      <a class="brand" href="index.html">
        <span class="brand-mark">✚</span>
        <span class="brand-text"><b>ANMG HIMS v5.0</b><small>Hospital Information Management System · Tawseem</small></span>
      </a>
      <div class="userchip">
        <span class="dot"></span>SAH-002 · Claims &amp; Reconciliation
        <span class="sep"></span>${new Date().toLocaleDateString('en-GB')}
      </div>
    </div>
    <nav class="appnav">
      ${links.map(([href, text]) => `<a href="${href}"${href === page ? ' class="on"' : ''}>${text}</a>`).join('')}
    </nav>
  </div>
  <div class="crumb">${hms.dataset.crumb}</div>`;
