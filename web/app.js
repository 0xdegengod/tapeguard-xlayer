const $ = (id) => document.getElementById(id);
const state = { health: null };

const esc = (value) => String(value ?? '').replace(/[&<>"]/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const short = (value, n = 42) => value && value.length > n ? value.slice(0, n - 1) + '…' : value;
const bits = (arr) => (arr || []).join('');

async function api(path) {
  const res = await fetch(path, { cache: 'no-store' });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

function renderJson(el, value) {
  el.innerHTML = `<pre>${esc(JSON.stringify(value, null, 2))}</pre>`;
}

function renderResolution(data) {
  const rows = [
    ['status', data.status],
    ['name', data.name || '—'],
    ['processor', data.processor || '—'],
    ['container', data.container || '—'],
    ['holder', data.holder || '—'],
    ['opened', data.opened == null ? '—' : String(data.opened)],
    ['paid', data.paid == null ? '—' : String(data.paid)],
    ['paid by name/container', `${data.paid_by_name ?? '—'} / ${data.paid_by_container ?? '—'}`],
    ['path', data.path || '/'],
  ];
  $('resolveOut').innerHTML = `<table>${rows.map(([k,v]) => `<tr><th>${esc(k)}</th><td class="mono">${esc(v)}</td></tr>`).join('')}</table>`;
}

function renderCircuit(data) {
  const cls = data.verdict === 'verified' ? 'ok' : 'bad';
  const summary = `
    <p><span class="${cls}">${esc(data.verdict.toUpperCase())}</span> · processor ${esc(short(data.processor_name || data.processor))} · circuit #${esc(data.circuit_id)}</p>
    <p>${esc(data.n_in)} inputs → ${esc(data.n_out)} outputs · ${esc(data.gate_count)} gates · netlist ${esc(data.netlist_bytes)} bytes · ${esc(data.rows_checked)} rows checked (${data.exhaustive ? 'exhaustive' : 'sampled'}) · SHA-256 ${esc(short(data.netlist_sha256, 30))}</p>
    ${data.mismatches?.length ? `<p class="bad">mismatches: ${esc(JSON.stringify(data.mismatches.slice(0, 3)))}</p>` : '<p class="ok">local NAND simulation matched live processor.eval on every checked row.</p>'}
    <table><tr><th>inputs</th><th>outputs</th></tr>${(data.sample_rows || []).map(r => `<tr><td class="mono">${esc(bits(r.inputs))}</td><td class="mono">${esc(bits(r.outputs))}</td></tr>`).join('')}</table>`;
  $('circuitOut').innerHTML = summary;
}

function renderPolicy(data) {
  const cls = data.allow ? 'ok' : 'bad';
  const labels = data.input_labels || [];
  $('policyOut').innerHTML = `
    <p><span class="${cls}">${esc(data.verdict.toUpperCase())}</span> · preset ${esc(data.preset)} · processor ${esc(short(data.processor))} · circuit #${esc(data.circuit_id)}</p>
    <p>${(data.signals || []).map((s, i) => `${esc(labels[i] || 'signal_' + i)}=${s ? 1 : 0}`).join(' · ')}</p>
    <p>local outputs ${esc(bits(data.local_outputs))} · chain outputs ${esc(bits(data.chain_outputs))} · reference ${esc(data.reference_allow)}</p>`;
}

function renderAudit(data) {
  const res = data.resolution || {};
  const storeRows = (data.stores || []).map(s => `<tr><td class="mono">${esc(short(s.proxy))}</td><td class="mono">${esc(s.implementation)}</td><td>${s.ok ? '<span class="ok">ok</span>' : '<span class="warn">changed</span>'}</td></tr>`).join('');
  const fileRows = (data.files || []).map(f => `<tr>
    <td class="mono">${esc(f.path)}</td><td>${esc(f.size ?? '')}</td><td>${esc(f.content_type || '')}</td>
    <td><span class="${f.status === 'ok' ? 'ok' : (f.status === 'mismatch' || f.status === 'incomplete' ? 'bad' : 'warn')}">${esc(f.status)}</span></td>
    <td class="mono">${esc(short(f.actual_sha256 || f.declared_sha256 || '', 24))}</td></tr>`).join('');
  $('auditOut').innerHTML = `
    <p><span class="${data.verdict === 'verified' ? 'ok' : 'warn'}">${esc((data.verdict || 'review').toUpperCase())}</span> · container ${esc(short(data.container))} · block ${esc(data.block)}</p>
    <p>audit coverage ${esc(data.files_audited)}/${esc(data.files_total_paths)} files · manifest ${esc(data.manifest_paths_read)}/${esc(data.path_count)} paths${data.manifest_truncated ? ' · truncated' : ''} · resolution status ${esc(res.status || '—')} · paid ${esc(res.paid ?? '—')} · stores ${storeRows ? 'checked' : '—'}</p>
    <table><tr><th>path</th><th>size</th><th>type</th><th>status</th><th>sha256</th></tr>${fileRows}</table>
    ${storeRows ? `<table><tr><th>proxy</th><th>implementation</th><th>pinned</th></tr>${storeRows}</table>` : ''}`;
}

function buildPolicyInputs() {
  const labels = ['UI hash known', 'Within limit', 'Destination allowed'];
  $('policyInputs').innerHTML = labels.map((label, i) => `
    <label class="check" id="check${i}">
      <input type="checkbox" data-index="${i}" ${i < 2 ? 'checked' : ''} />
      <span>${esc(label)}</span>
    </label>`).join('');
  document.querySelectorAll('#policyInputs input').forEach(input => {
    input.addEventListener('change', () => {
      input.closest('.check').classList.toggle('on', input.checked);
      document.querySelectorAll('#policyInputs .check').forEach(c => c.classList.toggle('on', c.querySelector('input').checked));
    });
  });
  document.querySelectorAll('#policyInputs .check').forEach(c => c.classList.toggle('on', c.querySelector('input').checked));
}

function currentSignals() {
  return [...document.querySelectorAll('#policyInputs input')].map(i => i.checked);
}

async function refreshHealth() {
  try {
    const h = await api('/api/health');
    state.health = h;
    $('health').textContent = `block ${h.block} · ${h.endpoints} endpoints`;
  } catch (e) {
    $('health').textContent = 'RPC error';
  }
}

$('resolveBtn').addEventListener('click', async () => {
  $('resolveOut').textContent = 'Resolving…';
  try { renderResolution(await api(`/api/resolve?input=${encodeURIComponent($('target').value)}`)); }
  catch (e) { $('resolveOut').innerHTML = `<p class="bad">${esc(e.message)}</p>`; }
});

$('auditBtn').addEventListener('click', async () => {
  $('auditOut').textContent = 'Auditing SiteRegistry and reading file hashes…';
  try { renderAudit(await api(`/api/audit?input=${encodeURIComponent($('target').value)}&files=20`)); }
  catch (e) { $('auditOut').innerHTML = `<p class="bad">${esc(e.message)}</p>`; }
});

$('verifyBtn').addEventListener('click', async () => {
  $('circuitOut').textContent = 'Fetching netlist and checking live eval…';
  try {
    const q = new URLSearchParams({ processor: $('processor').value, id: $('circuitId').value, rows: $('rows').value });
    renderCircuit(await api('/api/circuit?' + q.toString()));
  } catch (e) { $('circuitOut').innerHTML = `<p class="bad">${esc(e.message)}</p>`; }
});

$('policyBtn').addEventListener('click', async () => {
  $('policyOut').textContent = 'Evaluating policy circuit on X Layer…';
  try {
    const q = new URLSearchParams({ preset: 'majority-3', signals: currentSignals().map(Number).join(',') });
    renderPolicy(await api('/api/policy?' + q.toString()));
  } catch (e) { $('policyOut').innerHTML = `<p class="bad">${esc(e.message)}</p>`; }
});

buildPolicyInputs();
refreshHealth();
setInterval(refreshHealth, 30000);
