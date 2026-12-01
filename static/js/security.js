'use strict';
let csrfToken = '';
let allLogs = [];
let logsLoaded = false;

function showMessage(text, isError = false) {
  const element = document.getElementById('message');
  element.textContent = text;
  element.className = isError ? 'message error' : 'message';
  if (isError) UI.toast(text, 'error');
}

function cell(value) {
  const td = document.createElement('td');
  td.textContent = value === null || value === undefined || value === '' ? '—' : String(value);
  return td;
}

function renderLogs() {
  if (!logsLoaded) return;
  const query = document.getElementById('searchLogs').value.trim().toLocaleLowerCase('vi-VN');
  const outcome = document.getElementById('filterOutcome').value;
  const action = document.getElementById('filterAction').value;
  const rows = allLogs.filter(log => {
    if (outcome && log.outcome !== outcome) return false;
    if (action && log.action !== action) return false;
    if (!query) return true;
    return [log.username, log.action, log.record_id, log.reason_code]
      .some(value => String(value || '').toLocaleLowerCase('vi-VN').includes(query));
  });
  const tbody = document.getElementById('logRows');
  tbody.replaceChildren();
  if (!rows.length) {
    const tr = document.createElement('tr');
    const td = cell('Không có sự kiện phù hợp.');
    td.colSpan = 6;
    tr.appendChild(td);
    tbody.appendChild(tr);
  }
  for (const log of rows) {
    const tr = document.createElement('tr');
    let when = '—';
    if (log.created_at) {
      const parsed = new Date(log.created_at);
      if (!Number.isNaN(parsed.getTime())) when = parsed.toLocaleString('vi-VN', {timeZone:'Asia/Ho_Chi_Minh'});
    }
    tr.appendChild(cell(when));
    tr.appendChild(cell(log.username));
    tr.appendChild(cell(log.action));
    const outcomeTd = document.createElement('td');
    const badge = document.createElement('span');
    badge.textContent = log.outcome || '—';
    badge.className = 'security-pill ' + (['SUCCESS', 'FAILED', 'DENIED'].includes(log.outcome) ? log.outcome : '');
    outcomeTd.appendChild(badge);
    tr.appendChild(outcomeTd);
    tr.appendChild(cell(log.record_id));
    tr.appendChild(cell(log.reason_code));
    tbody.appendChild(tr);
  }
  document.getElementById('visibleCount').textContent =
    'Đang hiển thị ' + rows.length + '/' + allLogs.length + ' sự kiện đã tải.';
}

function updateSummary() {
  document.getElementById('eventTotal').textContent = allLogs.length;
  document.getElementById('successTotal').textContent = allLogs.filter(log => log.outcome === 'SUCCESS').length;
  document.getElementById('failedLoginTotal').textContent = allLogs.filter(log => log.action === 'LOGIN' && log.outcome === 'FAILED').length;
  document.getElementById('deniedTotal').textContent = allLogs.filter(log => log.outcome === 'DENIED').length;
  const actionSelect = document.getElementById('filterAction');
  const current = actionSelect.value;
  actionSelect.replaceChildren();
  const first = document.createElement('option');
  first.value = '';
  first.textContent = 'Tất cả hoạt động';
  actionSelect.appendChild(first);
  for (const action of [...new Set(allLogs.map(log => log.action).filter(Boolean))].sort()) {
    const option = document.createElement('option');
    option.value = action;
    option.textContent = action;
    actionSelect.appendChild(option);
  }
  actionSelect.value = [...actionSelect.options].some(option => option.value === current) ? current : '';
}

async function loadLogs() {
  const button = document.getElementById('refreshBtn');
  UI.busy(button, true);
  UI.tableState(document.getElementById('logRows'), 6, 'Đang tải nhật ký…', 'loading');
  button.textContent = 'Đang tải...';
  try {
    const response = await fetch('/api/audit-logs', {credentials:'same-origin',cache:'no-store'});
    if (response.status === 401) {
      window.location.replace('/');
      return;
    }
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(typeof payload.detail === 'string' ? payload.detail : 'Không thể tải nhật ký.');
    }
    if (!Array.isArray(payload.logs)) throw new Error('Định dạng nhật ký không hợp lệ.');
    allLogs = payload.logs;
    logsLoaded = true;
    updateSummary();
    renderLogs();
    showMessage('Đã tải thành công nhật ký bảo mật từ PostgreSQL.');
  } catch (error) {
    allLogs = [];
    logsLoaded = false;
    ['eventTotal','successTotal','failedLoginTotal','deniedTotal'].forEach(id => { document.getElementById(id).textContent = '—'; });
    UI.tableState(document.getElementById('logRows'), 6, 'Không tải được nhật ký. Vui lòng làm mới để thử lại.', 'error');
    document.getElementById('visibleCount').textContent = 'Chưa tải được dữ liệu.';
    showMessage(error.message || 'Không thể tải nhật ký.', true);
  } finally {
    UI.busy(button, false);
    button.textContent = 'Làm mới nhật ký';
  }
}

async function initialize() {
  try {
    const response = await fetch('/api/auth/me', {credentials:'same-origin',cache:'no-store'});
    if (response.status === 401) {
      window.location.replace('/');
      return;
    }
    if (!response.ok) throw new Error('Không thể xác thực tài khoản.');
    const user = await response.json();
    if (user.role !== 'admin') {
      showMessage('Tài khoản không có quyền truy cập trang này.', true);
      return;
    }
    csrfToken = user.csrf_token || '';
    UI.session(user);
    await loadLogs();
  } catch (error) {
    showMessage(error.message || 'Lỗi xác thực.', true);
    UI.tableState(document.getElementById('logRows'), 6, 'Không thể xác thực quyền truy cập.', 'error');
  }
}

document.getElementById('refreshBtn').addEventListener('click', loadLogs);
document.getElementById('searchLogs').addEventListener('input', renderLogs);
document.getElementById('filterOutcome').addEventListener('change', renderLogs);
document.getElementById('filterAction').addEventListener('change', renderLogs);
document.getElementById('logoutBtn').addEventListener('click', async () => {
  try {
    const response = await fetch('/api/auth/logout', {
      method:'POST',credentials:'same-origin',headers:{'X-CSRF-Token':csrfToken}
    });
    if (!response.ok) throw new Error('Không thể đăng xuất.');
    window.location.replace('/');
  } catch (error) {
    showMessage(error.message || 'Không thể đăng xuất.', true);
  }
});
initialize();
