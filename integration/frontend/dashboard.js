// Operations Dashboard: KPIs, branch/payer breakdowns, the denial & recovery worklist and the audit trail.
const $ = (id) => document.getElementById(id);
const pct = (n) => (n == null ? 'n/a' : `${Math.round(Number(n) * 100)}%`);

function kpi(label, value, note) {
  return `<div class="kpi"><div class="kpi-label">${label}</div>
    <div class="kpi-value">${value}</div><div class="kpi-note">${note || ''}</div></div>`;
}

async function load() {
  const d = await (await fetch('/api/dashboard')).json();
  $('updated').textContent = `Last updated ${d.updated_at}.`;
  const acc = d.automation_accuracy || {};
  $('kpis').innerHTML =
    kpi('Total claims', d.total_claims, 'in the register') +
    kpi('Awaiting reconciliation', d.awaiting_reconciliation, 'still SUBMITTED') +
    kpi('Settled', `${d.settled} <span class="small">(${d.auto_reconciled} auto)</span>`, 'auto = posted by Tawseem') +
    kpi('Claims with a deduction', d.deducted_claims, `${rs(d.total_deducted)} SAR deducted in total`) +
    kpi('Disputed deductions', d.disputed, `${d.contractual} contractual (no action)`) +
    kpi('Potential recovery', `SAR ${rs(d.potential_recovery)}`, `${d.recoverable_claims} recoverable claim(s) — demo heuristic`) +
    kpi('Average reconciliation time', d.avg_reconciliation_days == null ? 'n/a' : `${d.avg_reconciliation_days} days`, 'submission → settlement') +
    kpi('Human-review workload', pct(d.human_review_rate), 'share of settled claims needing a human action') +
    kpi('Automation accuracy', acc.classification_accuracy == null && acc.extraction_accuracy == null ? 'n/a'
        : pct(acc.extraction_accuracy ?? acc.classification_accuracy),
        acc.extraction_accuracy != null ? 'LLM extraction (synthetic eval)' : 'deterministic rules (synthetic eval)');
  renderTable('branches', ['Branch', 'Claims', 'Billed (SAR)', 'Paid (SAR)', 'Deducted (SAR)', 'Est. recovery (SAR)'], d.by_branch);
  renderTable('payers', ['Payer', 'Claims', 'Billed (SAR)', 'Paid (SAR)', 'Deducted (SAR)', 'Est. recovery (SAR)'], d.by_payer);
  $('mix').innerHTML = '<tr><th>Denial code</th><th class="num">Count</th></tr>' +
    Object.entries(d.denial_mix).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v}</td></tr>`).join('');
  if (!Object.keys(d.denial_mix).length) $('mix').innerHTML += '<tr><td colspan="2" class="small">No deductions yet — run the Claim Reconciliation tab.</td></tr>';
}

function renderTable(id, header, data) {
  const rows = Object.entries(data || {});
  $(id).innerHTML = `<tr>${header.map((h) => `<th>${h}</th>`).join('')}</tr>` + rows.map(([name, c]) =>
    `<tr><td>${esc(name)}</td><td class="num">${c.claims}</td><td class="num">${rs(c.billed)}</td>
     <td class="num">${rs(c.paid)}</td><td class="num">${rs(c.deducted)}</td><td class="num"><b>${rs(c.recovery)}</b></td></tr>`).join('');
}

async function loadDenials() {
  const d = await (await fetch('/api/denials')).json();
  $('denials').innerHTML = d.denials.map((x) => `<tr>
    <td>${esc(x.claim_id)}</td><td>${esc(x.patient_name)}</td><td>${esc(x.branch)}</td><td>${esc(x.payer)}</td>
    <td class="num">${rs(x.cut)}</td><td>${esc(x.reason || '')}</td><td>${esc(x.code)}</td>
    <td>${esc(x.recoverability)}</td><td>${esc(x.action)}</td><td class="num"><b>${rs(x.expected_recovery)}</b></td>
    <td>${esc(x.appeal_deadline || '-')}</td></tr>`).join('')
    || '<tr><td colspan="11" class="small">No deductions yet.</td></tr>';
}

async function loadAudit() {
  const a = await (await fetch('/api/audit')).json();
  $('audit').innerHTML = a.audit.map((x) => `<tr><td>${esc(x.at)}</td><td>${esc(x.actor)}</td>
    <td>${esc(x.action)}</td><td>${esc(x.claim_id || '')}</td><td>${esc(x.detail || '')}</td></tr>`).join('')
    || '<tr><td colspan="5" class="small">No audit entries yet.</td></tr>';
}

load(); loadDenials(); loadAudit();
