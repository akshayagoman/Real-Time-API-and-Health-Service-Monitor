const $ = (selector) => document.querySelector(selector);
const modal = $('#monitor-modal');
const escapeHtml = (value) => String(value ?? '').replace(/[&<>'"]/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));
const formatTime = (date) => date ? new Intl.DateTimeFormat(undefined, {hour:'2-digit', minute:'2-digit', second:'2-digit'}).format(new Date(date + 'Z')) : 'Not checked';

function statusLabel(monitor) { return monitor.is_active ? monitor.current_status : 'paused'; }
function display(monitors) {
  const area = $('#monitors'); area.innerHTML = '';
  if (!monitors.length) { area.append($('#empty-state').content.cloneNode(true)); return; }
  monitors.forEach(m => {
    const current = statusLabel(m); const result = m.latest_result;
    const row = document.createElement('article'); row.className = 'monitor';
    row.innerHTML = `<div><div class="status ${current}"><i></i>${escapeHtml(current)}</div><div class="monitor-name">${escapeHtml(m.name)}</div><span class="url">${escapeHtml(m.url)}</span></div>
      <div><div class="label">Response</div><div class="value">${result?.response_time_ms != null ? `${result.response_time_ms} ms` : '—'}</div></div>
      <div><div class="label">Uptime</div><div class="value">${m.uptime_percentage != null ? `${m.uptime_percentage}%` : '—'}</div></div>
      <div><div class="label">Last check</div><div class="value">${formatTime(m.last_checked_at)}</div></div>
      <div class="actions"><button class="action" data-check="${m.id}" ${!m.is_active ? 'disabled' : ''}>Check now</button><button class="action" data-toggle="${m.id}">${m.is_active ? 'Pause' : 'Resume'}</button><button class="action" data-delete="${m.id}">Delete</button></div>`;
    area.append(row);
  });
}
async function load() {
  const [summary, monitors] = await Promise.all([fetch('/api/summary').then(r=>r.json()), fetch('/api/monitors').then(r=>r.json())]);
  $('#summary').innerHTML = [['total','Total'],['healthy','Healthy'],['degraded','Degraded'],['down','Down'],['paused','Paused']].map(([key,label]) => `<div class="metric ${key}"><b>${summary[key]}</b><span>${label}</span></div>`).join('');
  display(monitors); $('#updated').textContent = `Updated ${new Date().toLocaleTimeString()}`;
}
$('#open-modal').onclick = () => modal.showModal(); $('#close-modal').onclick = () => modal.close();
$('#monitor-form').onsubmit = async (event) => { event.preventDefault(); const form = Object.fromEntries(new FormData(event.target)); ['expected_status','interval_seconds','timeout_seconds'].forEach(key => form[key] = Number(form[key])); const response = await fetch('/api/monitors',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(form)}); if (!response.ok) { $('#form-error').textContent = (await response.json()).detail?.[0]?.msg || 'Could not create monitor.'; return; } event.target.reset(); modal.close(); load(); };
$('#monitors').onclick = async (event) => { const button = event.target.closest('button'); if (!button) return; const id = button.dataset.check || button.dataset.toggle || button.dataset.delete; let path = button.dataset.check ? `/api/monitors/${id}/check` : button.dataset.toggle ? `/api/monitors/${id}/toggle` : `/api/monitors/${id}`; if (button.dataset.delete && !confirm('Delete this monitor and its check history?')) return; button.disabled = true; await fetch(path,{method:button.dataset.delete ? 'DELETE' : button.dataset.toggle ? 'PATCH' : 'POST'}); load(); };
load(); setInterval(load, 10000);

