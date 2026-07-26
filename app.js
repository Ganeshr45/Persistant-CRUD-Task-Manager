let currentTaskId = null;
const ioLog = [];

function logIO(type, message) {
  const ts = new Date().toLocaleTimeString();
  ioLog.unshift({ type, message, ts });
  if (ioLog.length > 30) ioLog.pop();
  renderLog();
}

function renderLog() {
  const el = document.getElementById('ioLog');
  if (!el) return;
  el.innerHTML = ioLog.map(e => {
    const cls = e.type === 'ok' ? 'log-ok' : e.type === 'err' ? 'log-err' : 'log-info';
    const sym = e.type === 'ok' ? '✓' : e.type === 'err' ? '✗' : '→';
    return `<div><span style="color:var(--muted2)">${e.ts}</span> <span class="${cls}">${sym}</span> ${e.message}</div>`;
  }).join('');
}

function showToast(msg, type = 'ok') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = `toast ${type} show`;
  setTimeout(() => t.classList.remove('show'), 2800);
}

function switchView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById(`view-${name}`).classList.add('active');
  document.querySelector(`[data-view="${name}"]`)?.classList.add('active');
  if (name === 'tasks') loadTasks();
  if (name === 'dashboard') loadDashboard();
}

document.querySelectorAll('.nav-item').forEach(btn => {
  btn.addEventListener('click', () => switchView(btn.dataset.view));
});

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  });
  const data = await res.json();
  return { data, ok: res.ok };
}

async function loadDashboard() {
  logIO('info', 'READ stats from tasks.txt');
  const { data, ok } = await apiFetch('/stats');
  if (!ok || data.error) {
    logIO('err', data.error || 'Failed to read stats');
    return;
  }
  const s = data.stats;
  document.getElementById('s-total').textContent = s.total;
  document.getElementById('s-pending').textContent = s.pending;
  document.getElementById('s-progress').textContent = s.in_progress;
  document.getElementById('s-done').textContent = s.completed;
  document.getElementById('s-high').textContent = s.high;
  logIO('ok', `Loaded ${s.total} task(s) from file`);

  const total = s.total || 1;
  document.getElementById('priorityBreakdown').innerHTML = `
    <div class="breakdown-item">
      <span class="breakdown-label">High</span>
      <div class="breakdown-bar-wrap"><div class="breakdown-bar bar-high" style="width:${(s.high/total*100).toFixed(0)}%"></div></div>
      <span class="breakdown-count">${s.high}</span>
    </div>
    <div class="breakdown-item">
      <span class="breakdown-label">Medium</span>
      <div class="breakdown-bar-wrap"><div class="breakdown-bar bar-medium" style="width:${(s.medium/total*100).toFixed(0)}%"></div></div>
      <span class="breakdown-count">${s.medium}</span>
    </div>
    <div class="breakdown-item">
      <span class="breakdown-label">Low</span>
      <div class="breakdown-bar-wrap"><div class="breakdown-bar bar-low" style="width:${(s.low/total*100).toFixed(0)}%"></div></div>
      <span class="breakdown-count">${s.low}</span>
    </div>
  `;

  logIO('info', 'READ recent tasks from tasks.txt');
  const { data: td } = await apiFetch('/tasks');
  if (td.tasks) {
    const recent = td.tasks.slice(-5).reverse();
    const list = document.getElementById('recentList');
    if (recent.length === 0) {
      list.innerHTML = '<div style="color:var(--muted);font-size:.82rem;padding:12px 0">No tasks yet.</div>';
    } else {
      list.innerHTML = recent.map(t => `
        <div class="task-row" onclick="openModal('${t.id}')">
          <span class="badge badge-${t.priority}">${t.priority}</span>
          <span class="task-row-title ${t.status === 'completed' ? 'done' : ''}">${esc(t.title)}</span>
          <span class="badge badge-${t.status}">${t.status.replace('_', ' ')}</span>
        </div>
      `).join('');
    }
    logIO('ok', `Loaded ${recent.length} recent task(s)`);
  }
}

async function loadTasks() {
  const search = document.getElementById('searchInput')?.value || '';
  const status = document.getElementById('statusFilter')?.value || 'all';
  const priority = document.getElementById('priorityFilter')?.value || 'all';
  const params = new URLSearchParams({ search, status, priority });

  logIO('info', `READ tasks.txt [status=${status}, priority=${priority}]`);
  const { data, ok } = await apiFetch(`/tasks?${params}`);

  if (!ok || data.error) {
    logIO('err', data.error || 'Failed to load tasks');
    showToast(data.error || 'Failed to load tasks', 'err');
    return;
  }

  const tasks = data.tasks;
  const grid = document.getElementById('taskGrid');
  const empty = document.getElementById('emptyState');

  logIO('ok', `Fetched ${tasks.length} task(s) from file`);

  if (tasks.length === 0) {
    grid.innerHTML = '';
    empty.style.display = 'block';
    return;
  }

  empty.style.display = 'none';
  grid.innerHTML = tasks.map(t => `
    <div class="task-card p-${t.priority}" onclick="openModal('${t.id}')">
      <div class="task-card-top">
        <span class="task-title ${t.status === 'completed' ? 'done' : ''}">${esc(t.title)}</span>
        <span class="badge badge-${t.priority}">${t.priority}</span>
      </div>
      ${t.description ? `<p class="task-desc">${esc(t.description)}</p>` : ''}
      <div class="task-meta">
        <span class="badge badge-${t.status}">${t.status.replace('_', ' ')}</span>
        ${t.due_date ? `<span style="font-size:.72rem;color:var(--muted)">Due ${t.due_date}</span>` : ''}
        <span style="font-size:.68rem;color:var(--muted2);margin-left:auto">${t.created_at?.slice(0,10)}</span>
      </div>
    </div>
  `).join('');
}

async function submitTask() {
  const title = document.getElementById('f-title').value.trim();
  const desc = document.getElementById('f-desc').value.trim();
  const priority = document.getElementById('f-priority').value;
  const due = document.getElementById('f-due').value;
  const errEl = document.getElementById('formErr');

  if (!title) {
    errEl.textContent = 'Title is required.';
    errEl.style.display = 'block';
    return;
  }

  errEl.style.display = 'none';
  logIO('info', `WRITE new task "${title}" to tasks.txt`);

  const { data, ok } = await apiFetch('/tasks', {
    method: 'POST',
    body: JSON.stringify({ title, description: desc, priority, due_date: due })
  });

  if (!ok || data.error) {
    logIO('err', `WRITE failed: ${data.error}`);
    errEl.textContent = data.error;
    errEl.style.display = 'block';
    showToast(data.error, 'err');
    return;
  }

  logIO('ok', `WRITE success — task saved (id: ${data.task.id.slice(0,8)}…)`);
  showToast('Task saved to file.', 'ok');
  clearForm();
  switchView('tasks');
}

function clearForm() {
  document.getElementById('f-title').value = '';
  document.getElementById('f-desc').value = '';
  document.getElementById('f-priority').value = 'medium';
  document.getElementById('f-due').value = '';
  const errEl = document.getElementById('formErr');
  if (errEl) errEl.style.display = 'none';
}

async function openModal(taskId) {
  logIO('info', `READ task ${taskId.slice(0,8)}… from tasks.txt`);
  const { data, ok } = await apiFetch(`/tasks/${taskId}`);

  if (!ok || data.error) {
    logIO('err', data.error || 'Task not found');
    showToast(data.error || 'Task not found', 'err');
    return;
  }

  const t = data.task;
  currentTaskId = t.id;
  logIO('ok', `READ success — "${t.title}"`);

  document.getElementById('modalTitle').textContent = 'Edit Task';
  document.getElementById('m-title').value = t.title;
  document.getElementById('m-desc').value = t.description || '';
  document.getElementById('m-priority').value = t.priority;
  document.getElementById('m-status').value = t.status;
  document.getElementById('m-due').value = t.due_date || '';
  document.getElementById('modalErr').style.display = 'none';

  document.getElementById('modalSaveBtn').onclick = saveModal;
  document.getElementById('modalDeleteBtn').onclick = deleteModal;

  document.getElementById('modalOverlay').classList.add('open');
  document.getElementById('taskModal').classList.add('open');
}

function closeModal() {
  document.getElementById('modalOverlay').classList.remove('open');
  document.getElementById('taskModal').classList.remove('open');
  currentTaskId = null;
}

async function saveModal() {
  const title = document.getElementById('m-title').value.trim();
  const errEl = document.getElementById('modalErr');

  if (!title) {
    errEl.textContent = 'Title is required.';
    errEl.style.display = 'block';
    return;
  }

  const payload = {
    title,
    description: document.getElementById('m-desc').value.trim(),
    priority: document.getElementById('m-priority').value,
    status: document.getElementById('m-status').value,
    due_date: document.getElementById('m-due').value,
  };

  logIO('info', `UPDATE task ${currentTaskId.slice(0,8)}… in tasks.txt`);

  const { data, ok } = await apiFetch(`/tasks/${currentTaskId}`, {
    method: 'PUT',
    body: JSON.stringify(payload)
  });

  if (!ok || data.error) {
    logIO('err', `UPDATE failed: ${data.error}`);
    errEl.textContent = data.error;
    errEl.style.display = 'block';
    showToast(data.error, 'err');
    return;
  }

  logIO('ok', `UPDATE success — "${data.task.title}" saved to file`);
  showToast('Task updated in file.', 'ok');
  closeModal();
  loadTasks();
  loadDashboard();
}

async function deleteModal() {
  if (!confirm('Delete this task from the file permanently?')) return;

  logIO('info', `DELETE task ${currentTaskId.slice(0,8)}… from tasks.txt`);

  const { data, ok } = await apiFetch(`/tasks/${currentTaskId}`, { method: 'DELETE' });

  if (!ok || data.error) {
    logIO('err', `DELETE failed: ${data.error}`);
    showToast(data.error, 'err');
    return;
  }

  logIO('ok', 'DELETE success — task removed from file');
  showToast('Task deleted from file.', 'ok');
  closeModal();
  loadTasks();
  loadDashboard();
}

function esc(str) {
  return String(str || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

logIO('info', 'App initialised — reading tasks.txt');
loadDashboard();
