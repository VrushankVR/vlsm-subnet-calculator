/**
 * app.js — VLSM Subnet Calculator frontend logic
 *
 * Responsibilities:
 *  - Dynamic subnet row management (add/remove)
 *  - POST /calculate and render results
 *  - CSV export
 *  - Copy-to-clipboard
 *  - Quick-fill examples
 */

/* ------------------------------------------------------------------ */
/*  DOM References                                                      */
/* ------------------------------------------------------------------ */
const networkInput    = document.getElementById('network-input');
const subnetList      = document.getElementById('subnet-list');
const addRowBtn       = document.getElementById('add-row-btn');
const clearAllBtn     = document.getElementById('clear-all-btn');
const calcBtn         = document.getElementById('calc-btn');
const errorBanner     = document.getElementById('error-banner');
const errorMsg        = document.getElementById('error-msg');
const resultsSection  = document.getElementById('results-section');
const statSubnets     = document.getElementById('stat-subnets');
const statTotal       = document.getElementById('stat-total');
const statAllocated   = document.getElementById('stat-allocated');
const statRemaining   = document.getElementById('stat-remaining');
const resultsBody     = document.getElementById('results-body');
const unallocatedSec  = document.getElementById('unallocated-section');
const unallocatedList = document.getElementById('unallocated-list');
const exportCsvBtn    = document.getElementById('export-csv-btn');
const copyJsonBtn     = document.getElementById('copy-json-btn');
const toast           = document.getElementById('toast');

/* ------------------------------------------------------------------ */
/*  State                                                               */
/* ------------------------------------------------------------------ */
let rowCounter = 0;      // monotonic counter for unique IDs
let lastResult = null;   // cache last API response for export

/* ------------------------------------------------------------------ */
/*  Row management                                                      */
/* ------------------------------------------------------------------ */

function addSubnetRow(name = '', hosts = '') {
  rowCounter++;
  const id = `row-${rowCounter}`;

  const row = document.createElement('div');
  row.className = 'subnet-row';
  row.id = id;
  row.innerHTML = `
    <input
      type="text"
      placeholder="Subnet name (e.g. Engineering)"
      value="${escHtml(name)}"
      aria-label="Subnet name"
      id="name-${rowCounter}"
    />
    <input
      type="number"
      placeholder="Hosts"
      value="${escHtml(String(hosts))}"
      min="1"
      max="16777214"
      aria-label="Required hosts"
      id="hosts-${rowCounter}"
    />
    <button class="remove-btn" onclick="removeRow('${id}')" title="Remove row">✕</button>
  `;
  subnetList.appendChild(row);
  subnetList.scrollTop = subnetList.scrollHeight;

  // Focus host input if name was pre-filled, else name input
  if (name) {
    row.querySelector('input[type="number"]').focus();
  } else {
    row.querySelector('input[type="text"]').focus();
  }

  updateRowNumbers();
}

function removeRow(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.style.animation = 'none';
  el.style.opacity = '0';
  el.style.transform = 'translateX(10px)';
  el.style.transition = 'opacity 0.18s ease, transform 0.18s ease';
  setTimeout(() => {
    el.remove();
    updateRowNumbers();
  }, 180);
}

function updateRowNumbers() {
  // Re-number visible rows
  const rows = subnetList.querySelectorAll('.subnet-row');
  rows.forEach((r, i) => {
    const num = r.querySelector('.subnet-row-num');
    if (num) num.textContent = i + 1;
  });
}

function clearAll() {
  subnetList.innerHTML = '';
  networkInput.value = '';
  hideResults();
  hideError();
  // Always keep at least one row
  addSubnetRow();
}

/* ------------------------------------------------------------------ */
/*  Data collection                                                     */
/* ------------------------------------------------------------------ */

function collectInputs() {
  const network = networkInput.value.trim();
  const rows = subnetList.querySelectorAll('.subnet-row');
  const subnets = [];

  rows.forEach(row => {
    const nameEl  = row.querySelector('input[type="text"]');
    const hostsEl = row.querySelector('input[type="number"]');
    if (!nameEl || !hostsEl) return;
    const name  = nameEl.value.trim();
    const hosts = parseInt(hostsEl.value.trim(), 10);
    if (name || !isNaN(hosts)) {
      subnets.push({
        name:  name || `Subnet-${subnets.length + 1}`,
        hosts: isNaN(hosts) ? 0 : hosts,
      });
    }
  });

  return { network, subnets };
}

/* ------------------------------------------------------------------ */
/*  API call                                                            */
/* ------------------------------------------------------------------ */

async function calculate() {
  hideError();
  const { network, subnets } = collectInputs();

  if (!network) { showError('Please enter a base network (e.g. 192.168.10.0/24).'); return; }
  if (subnets.length === 0) { showError('Add at least one subnet requirement.'); return; }

  setLoading(true);

  try {
    const res  = await fetch('/calculate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ network, subnets }),
    });
    const data = await res.json();

    if (!data.success) {
      showError(data.error || 'Unknown server error.');
      hideResults();
    } else {
      lastResult = data;
      renderResults(data);
    }
  } catch (err) {
    showError('Could not reach the server. Is Flask running?');
  } finally {
    setLoading(false);
  }
}

/* ------------------------------------------------------------------ */
/*  Rendering                                                           */
/* ------------------------------------------------------------------ */

function renderResults(data) {
  // Stats
  statSubnets.textContent   = data.subnets.length;
  statTotal.textContent     = fmtNum(data.total_addresses);
  statAllocated.textContent = fmtNum(data.addresses_allocated);
  statRemaining.textContent = fmtNum(data.addresses_remaining);

  // Table body
  resultsBody.innerHTML = '';
  data.subnets.forEach((s, idx) => {
    const efficiency = ((s.hosts_required / s.hosts_usable) * 100).toFixed(1);
    const effClass = efficiency >= 80 ? 'eff-high' : efficiency >= 50 ? 'eff-mid' : 'eff-low';

    const tr = document.createElement('tr');
    tr.style.animationDelay = `${idx * 40}ms`;
    tr.style.animation = 'fade-in 0.3s ease both';
    tr.innerHTML = `
      <td class="td-name" title="${escHtml(s.name)}">${escHtml(s.name)}</td>
      <td><span class="cidr-badge">${escHtml(s.cidr_notation)}</span></td>
      <td class="mono">${escHtml(s.subnet_mask)}</td>
      <td class="mono">${escHtml(s.wildcard_mask)}</td>
      <td><span class="hosts-badge">${fmtNum(s.hosts_usable)}</span></td>
      <td class="mono">${escHtml(s.first_host)}</td>
      <td class="mono">${escHtml(s.last_host)}</td>
      <td class="mono">${escHtml(s.broadcast_address)}</td>
      <td class="mono ${effClass}">${efficiency}%</td>
    `;
    resultsBody.appendChild(tr);
  });

  // Unallocated blocks
  if (data.unallocated_blocks && data.unallocated_blocks.length > 0) {
    unallocatedList.innerHTML = data.unallocated_blocks
      .map(b => `<span class="unallocated-chip">${escHtml(b)}</span>`)
      .join('');
    unallocatedSec.style.display = 'block';
  } else {
    unallocatedSec.style.display = 'none';
  }

  // Show results with animation
  resultsSection.style.display = 'block';
  requestAnimationFrame(() => {
    resultsSection.classList.add('visible');
    resultsSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });
}

function hideResults() {
  resultsSection.classList.remove('visible');
  setTimeout(() => { resultsSection.style.display = 'none'; }, 350);
}

/* ------------------------------------------------------------------ */
/*  Error / loading state                                               */
/* ------------------------------------------------------------------ */

function showError(msg) {
  errorMsg.textContent = msg;
  errorBanner.classList.add('show');
}

function hideError() {
  errorBanner.classList.remove('show');
}

function setLoading(loading) {
  calcBtn.classList.toggle('loading', loading);
  calcBtn.disabled = loading;
}

/* ------------------------------------------------------------------ */
/*  Export                                                              */
/* ------------------------------------------------------------------ */

function exportCsv() {
  if (!lastResult) return;

  const headers = [
    'Name','CIDR','Subnet Mask','Wildcard','Hosts Required',
    'Hosts Usable','First Host','Last Host','Broadcast','Block Size'
  ];

  const rows = lastResult.subnets.map(s => [
    s.name, s.cidr_notation, s.subnet_mask, s.wildcard_mask,
    s.hosts_required, s.hosts_usable, s.first_host, s.last_host,
    s.broadcast_address, s.block_size,
  ]);

  const csv = [headers, ...rows]
    .map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(','))
    .join('\r\n');

  const blob = new Blob([csv], { type: 'text/csv' });
  const url  = URL.createObjectURL(blob);
  const a    = Object.assign(document.createElement('a'), {
    href: url,
    download: `vlsm_${lastResult.base_network.replace(/\//g,'_')}.csv`,
  });
  a.click();
  URL.revokeObjectURL(url);
  showToast('CSV exported ✓');
}

function copyJson() {
  if (!lastResult) return;
  navigator.clipboard.writeText(JSON.stringify(lastResult, null, 2))
    .then(() => showToast('JSON copied to clipboard ✓'))
    .catch(() => showToast('Copy failed — try manually.'));
}

/* ------------------------------------------------------------------ */
/*  Toast notification                                                  */
/* ------------------------------------------------------------------ */

let toastTimer;
function showToast(msg) {
  toast.textContent = msg;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 2800);
}

/* ------------------------------------------------------------------ */
/*  Quick-fill examples                                                 */
/* ------------------------------------------------------------------ */

const EXAMPLES = [
  {
    label: '192.168.1.0/24',
    network: '192.168.1.0/24',
    subnets: [
      { name: 'Engineering',  hosts: 100 },
      { name: 'Management',   hosts: 50  },
      { name: 'Servers',      hosts: 25  },
      { name: 'Point-to-Point', hosts: 2 },
    ],
  },
  {
    label: '10.0.0.0/16',
    network: '10.0.0.0/16',
    subnets: [
      { name: 'Data Center',  hosts: 1000 },
      { name: 'Corporate',    hosts: 500  },
      { name: 'HR',           hosts: 120  },
      { name: 'Guest WiFi',   hosts: 60   },
      { name: 'IoT',          hosts: 30   },
    ],
  },
  {
    label: '172.16.0.0/20',
    network: '172.16.0.0/20',
    subnets: [
      { name: 'Production',   hosts: 500 },
      { name: 'Staging',      hosts: 200 },
      { name: 'Dev',          hosts: 100 },
      { name: 'Monitoring',   hosts: 20  },
    ],
  },
];

function loadExample(idx) {
  const ex = EXAMPLES[idx];
  if (!ex) return;
  networkInput.value = ex.network;
  subnetList.innerHTML = '';
  rowCounter = 0;
  ex.subnets.forEach(s => addSubnetRow(s.name, s.hosts));
  hideResults();
  hideError();
}

/* ------------------------------------------------------------------ */
/*  Utility helpers                                                     */
/* ------------------------------------------------------------------ */

function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function fmtNum(n) {
  return Number(n).toLocaleString();
}

/* ------------------------------------------------------------------ */
/*  Event wiring                                                        */
/* ------------------------------------------------------------------ */

addRowBtn.addEventListener('click', () => addSubnetRow());
clearAllBtn.addEventListener('click', clearAll);
calcBtn.addEventListener('click', calculate);
exportCsvBtn.addEventListener('click', exportCsv);
copyJsonBtn.addEventListener('click', copyJson);

// Enter key on any input triggers calculation
document.addEventListener('keydown', e => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) calculate();
});

// Quick-fill buttons
document.querySelectorAll('[data-example]').forEach(btn => {
  btn.addEventListener('click', () => loadExample(parseInt(btn.dataset.example, 10)));
});

/* ------------------------------------------------------------------ */
/*  Init — seed one empty row                                           */
/* ------------------------------------------------------------------ */
addSubnetRow();
