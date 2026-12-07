// Shared by the HIMS pages: the header + menu, and a helper to call the HIMS API (which reads/writes the database).
const rs = (n) => (n === '' || n == null ? '' : Number(n).toLocaleString('en-US'));  // SAR: international grouping
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
const param = (k) => new URLSearchParams(location.search).get(k);

async function api(path, body) {
  const options = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {};
  const res = await fetch(path, options);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

// Header: blue title bar, grey menu (current page highlighted), breadcrumb from the page's data-crumb
const page = location.pathname.split('/').pop() || 'patients.html';
const links = [['patients.html', 'Patients'], ['claims.html', 'Insurance Claims'], ['login.html', 'Logout']];
const hms = document.getElementById('hms');
hms.innerHTML = `<div class="hms-top"><b>ANMG HIMS v4.2 &middot; Hospital Information Management System</b>
  <span>User: SAH-002 (Billing &amp; Insurance) | ${new Date().toLocaleDateString('en-GB')}</span></div>
  <div class="hms-menu">${links.map(([href, text]) => `<a href="${href}"${href === page ? ' class="on"' : ''}>${text}</a>`).join(' | ')}</div>
  <div class="crumb">${hms.dataset.crumb}</div>`;
