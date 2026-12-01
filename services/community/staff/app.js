const publicBase = '/api/v1/community/';
const base = '/staff/api/v1/community/';
const initialQueue = document.body.dataset.queue === 'reports' ? 'reports' : 'posts';
const actor = document.body.dataset.actor;
const binding = document.body.dataset.binding;
const csrf = document.body.dataset.csrf;
const byId = (id) => document.getElementById(id);
const status = (message) => { byId('status').textContent = message; };
const state = { mode: 'posts', next: null, selected: null, pending: null, locked: false, busy: false, epoch: 0, queueEpoch: 0 };
const label = (value) => String(value ?? '').replaceAll('_', ' ');
const date = (value) => value ? new Date(value).toLocaleString() : 'Not recorded';
function node(tag, text, className) {
  const result = document.createElement(tag);
  if (text !== undefined) result.textContent = text;
  if (className) result.className = className;
  return result;
}
function button(text, action, parent, className) {
  const result = node('button', text, className);
  result.type = 'button';
  result.addEventListener('click', () => { if (!state.busy && !state.locked && !state.pending) action(); });
  parent.append(result);
  return result;
}
function lock() {
  state.locked = true; state.pending = null; state.selected = null; state.epoch++; state.queueEpoch++;
  byId('items').replaceChildren(); byId('detail').replaceChildren(node('h2', 'Session unavailable'));
  byId('pending').hidden = true; byId('reload').hidden = false;
  document.querySelectorAll('button:not(#reload),select').forEach((item) => { item.disabled = true; });
  status('Reload and sign in again before reviewing Community records.');
}
function refreshControls() {
  document.querySelectorAll('button:not(#reload):not(#retry):not(#abandon),select').forEach((item) => { item.disabled = state.busy || state.locked || Boolean(state.pending); });
  byId('pending').hidden = !state.pending;
  byId('retry').disabled = byId('abandon').disabled = state.busy;
}
function ownedPath(raw) {
  const url = new URL(raw, location.origin);
  if (url.pathname.startsWith(publicBase)) url.pathname = base + url.pathname.slice(publicBase.length);
  if (!url.pathname.startsWith(base) || url.username || url.password || url.hash) throw new Error('Unsupported queue link.');
  // Keep staff cookies and CSRF on the current host even when a service's
  // published member origin differs from its loopback staff origin.
  return url.pathname + url.search;
}
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(ownedPath(path), {
      method: options.method ?? 'GET', credentials: 'same-origin', redirect: 'error',
      signal: AbortSignal.timeout(15000),
      headers: { Accept: 'application/json', 'X-Community-Browser-Binding': binding, 'X-Community-CSRF': csrf,
        ...(options.body ? { 'Content-Type': 'application/json', 'Idempotency-Key': options.key } : {}) },
      ...(options.body ? { body: options.body } : {}),
    });
  } catch { throw Object.assign(new Error('The request could not be confirmed. Try again.'), { ambiguous: true }); }
  if (response.status === 401 || response.status === 403) { lock(); throw new Error('Staff access is unavailable.'); }
  if (!response.ok) throw Object.assign(new Error(response.status === 409 ? 'This record changed. Refresh before taking another action.' : 'The record could not be loaded or updated.'), { ambiguous: response.status >= 500 });
  try { return await response.json(); }
  catch { throw Object.assign(new Error('The response could not be confirmed.'), { ambiguous: true }); }
}
async function loadQueue(append = false) {
  if (state.pending || state.locked) return;
  const epoch = ++state.queueEpoch;
  const queueMode = state.mode;
  const filter = byId('filter').value;
  const path = append ? state.next : `${base}moderation/${state.mode}/${filter ? `?status=${encodeURIComponent(filter)}` : ''}`;
  if (!path) return;
  if (!append) byId('items').replaceChildren();
  status('Loading records…');
  try {
    const page = await api(path);
    if (state.locked || epoch !== state.queueEpoch) return;
    if (!Array.isArray(page.results)) throw new Error('The queue response is unavailable.');
    if (!append) byId('items').replaceChildren();
    state.next = page.next; byId('next').hidden = !page.next;
    for (const row of page.results) {
      const item = node('button', undefined, 'record'); item.type = 'button';
      item.append(node('strong', state.mode === 'posts' ? row.author_display_name : `Report · ${label(row.target_type)}`), node('small', `${label(row.status)} · ${date(row.created_at)}`));
      if (state.mode === 'posts') item.append(node('p', row.body || (row.has_image === true ? 'Photo attached' : '')));
      item.addEventListener('click', () => { if (!state.pending && !state.busy && state.mode === queueMode) void openRecord(queueMode, row.id); });
      byId('items').append(item);
    }
    if (!byId('items').children.length) byId('items').append(node('p', 'No records in this queue.', 'empty'));
    status('Queue is up to date.');
  } catch (error) { if (!state.locked && epoch === state.queueEpoch) status(error.message); }
  refreshControls();
}
function noteForm(parent, actions) {
  const recordEpoch = state.epoch;
  const selected = state.selected;
  const form = node('section'); const title = node('label', 'Private moderation note');
  const note = node('textarea'); note.maxLength = 4000; note.setAttribute('aria-label', 'Private moderation note');
  form.append(title, note); const group = node('div', undefined, 'actions'); form.append(group); parent.append(form);
  for (const action of actions) button(action.label, () => {
    if (recordEpoch !== state.epoch || selected !== state.selected) return;
    if (!note.value.trim()) { status('Add a moderation note before continuing.'); note.focus(); return; }
    void mutate(action.path, { ...action.body, note: note.value });
  }, group, action.danger ? 'danger' : undefined);
}
async function mutate(path, input) {
  if (state.busy || state.locked) return;
  state.pending ??= { path, body: JSON.stringify(input), key: crypto.randomUUID() };
  state.busy = true; refreshControls(); status('Saving the moderation action…');
  try {
    const pending = state.pending; await api(pending.path, { method: 'POST', body: pending.body, key: pending.key });
    if (state.locked) return;
    state.pending = null; status('Action saved.');
    const selected = state.selected;
    state.busy = false;
    if (selected) await openRecord(selected.mode, selected.id);
    await loadQueue();
  } catch (error) {
    if (!state.locked) { if (!error.ambiguous) state.pending = null; status(error.message); }
  } finally { state.busy = false; refreshControls(); }
}
async function postPhoto(container, id, epoch) {
  try {
    const { image } = await api(`${base}moderation/posts/${id}/image/`);
    if (state.locked || epoch !== state.epoch) return;
    if (typeof image !== 'string' || image.length > 349528 || image.length % 4 !== 0 || !/^\/9j\/[A-Za-z0-9+/]+={0,2}$/.test(image)) throw new Error();
    const photo = node('img', undefined, 'post-photo');
    photo.alt = 'Photo attached to this Community post';
    photo.src = `data:image/jpeg;base64,${image}`;
    container.replaceChildren(photo);
  } catch {
    if (!state.locked && epoch === state.epoch) container.replaceChildren(node('p', 'The post photo could not be loaded.'));
  }
}
function contentCard(parent, record, kind) {
  const section = node('section'); section.append(node('h3', record.author_display_name ?? 'Member'), node('small', `${label(record.status)} · ${date(record.created_at)}`));
  if (kind === 'post' && record.has_image === true) {
    const photo = node('div'); photo.append(node('p', 'Loading post photo…'));
    section.append(photo);
    void postPhoto(photo, record.id, state.epoch);
  }
  if (record.body) section.append(node('p', record.body));
  noteForm(section, [{ label: record.status === 'removed' ? 'Restore content' : 'Remove content', danger: record.status !== 'removed', path: `${base}moderation/content/${kind}/${record.id}/`, body: { expected_version: record.version, action: record.status === 'removed' ? 'restore' : 'remove' } }]);
  parent.append(section);
}
async function openRecord(mode, id) {
  if (state.pending || state.locked) return;
  const epoch = ++state.epoch; state.selected = { mode, id };
  byId('detail').replaceChildren(node('h2', 'Loading record…'));
  status('Loading the selected record…');
  try {
    const record = await api(`${base}moderation/${mode}/${id}/`);
    if (state.locked || epoch !== state.epoch) return;
    const pane = byId('detail'); pane.replaceChildren(node('h2', mode === 'posts' ? 'Post review' : 'Report review'));
    if (mode === 'posts') {
      contentCard(pane, record, 'post');
      const controls = node('div', undefined, 'actions');
      button('Review comments', () => void comments(record.id, pane), controls);
      button('Member access', () => void memberAccess(record.author_id, record.author_display_name, pane), controls);
      button('History', () => void history('communitypost', record.id, pane), controls); pane.append(controls);
    } else {
      pane.append(node('small', `${label(record.status)} · ${date(record.created_at)}`), node('h3', 'Report statement'), node('p', record.statement?.statement ?? ''));
      if (record.statement?.reason_code) pane.append(node('p', `Reason: ${label(record.statement.reason_code)}`));
      if (record.snapshot) { pane.append(node('h3', 'Saved report evidence')); for (const field of ['body', 'display_name', 'status', 'target_type']) if (record.snapshot[field]) pane.append(node('p', `${label(field)}: ${record.snapshot[field]}`)); }
      const actions = [];
      if (record.status === 'open') actions.push({ label: 'Start review', path: `${base}moderation/reports/${id}/actions/`, body: { expected_version: record.version, action: 'start' } });
      if (record.status !== 'resolved') for (const [code, title] of [['action_taken', 'Resolve · action taken'], ['dismissed', 'Resolve · dismissed'], ['escalated', 'Resolve · escalated']]) actions.push({ label: title, path: `${base}moderation/reports/${id}/actions/`, body: { expected_version: record.version, action: 'resolve', resolution_code: code } });
      else actions.push({ label: 'Reopen report', path: `${base}moderation/reports/${id}/actions/`, body: { expected_version: record.version, action: 'reopen' } });
      noteForm(pane, actions); const controls = node('div', undefined, 'actions');
      button('History', () => void history('communityreport', id, pane), controls);
      if (record.target_type === 'post') button('Review reported post', () => void openRecord('posts', record.target_id), controls);
      if (record.target_type === 'member') button('Member access', () => void memberAccess(record.target_id, 'Member', pane), controls);
      pane.append(controls);
    }
    status('Review the record before taking an action.'); refreshControls();
  } catch (error) { if (!state.locked && epoch === state.epoch) status(error.message); }
}
async function comments(id, parent, next) {
  const epoch = state.epoch;
  try { const page = await api(next ?? `${base}moderation/posts/${id}/comments/`); if (state.locked || epoch !== state.epoch) return;
    const section = node('section'); section.append(node('h3', 'Comments')); for (const row of page.results) contentCard(section, row, 'comment');
    if (!page.results.length) section.append(node('p', 'No comments recorded.'));
    if (page.next) button('More comments', () => void comments(id, parent, page.next), section);
    parent.append(section); refreshControls();
  } catch (error) { if (!state.locked) status(error.message); }
}
async function history(kind, id, parent, next) {
  const epoch = state.epoch;
  try { const page = await api(next ?? `${base}moderation/history/${kind}/${id}/`); if (state.locked || epoch !== state.epoch) return;
    const section = node('section'); section.append(node('h3', 'Moderation history'));
    for (const row of page.results) section.append(node('h3', label(row.action)), node('small', date(row.created_at)), node('p', row.note ?? ''));
    if (!page.results.length) section.append(node('p', 'No actions recorded.'));
    if (page.next) button('More history', () => void history(kind, id, parent, page.next), section);
    parent.append(section); refreshControls();
  } catch (error) { if (!state.locked) status(error.message); }
}
async function memberAccess(id, alias, parent) {
  const epoch = state.epoch;
  try { const record = await api(`${base}moderation/members/${id}/`); if (state.locked || epoch !== state.epoch) return;
    const section = node('section'); section.append(node('h3', `Community access · ${alias}`), node('p', record.is_suspended ? 'Community participation is restricted.' : 'Community participation is not restricted.'));
    noteForm(section, [{ label: record.is_suspended ? 'Restore participation' : 'Suspend participation', danger: !record.is_suspended, path: `${base}moderation/members/${id}/`, body: { expected_version: record.version, is_suspended: !record.is_suspended } }]); parent.append(section); refreshControls();
  } catch (error) { if (!state.locked) status(error.message); }
}
function queue(mode) {
  if (state.pending || state.busy || state.locked) return;
  state.mode = mode; state.selected = null; state.epoch++;
  byId('items').replaceChildren(); byId('detail').replaceChildren(node('h2', 'Select a record'));
  for (const name of ['posts', 'reports']) byId(name).setAttribute('aria-pressed', String(name === mode));
  byId('filter').replaceChildren(...(mode === 'posts' ? ['', 'visible', 'removed'] : ['', 'open', 'in_review', 'resolved']).map((value) => { const option = node('option', value ? label(value) : 'All'); option.value = value; return option; }));
  void loadQueue();
}
byId('posts').addEventListener('click', () => queue('posts')); byId('reports').addEventListener('click', () => queue('reports'));
byId('filter').addEventListener('change', () => void loadQueue());
byId('refresh').addEventListener('click', async () => {
  if (state.busy || state.pending || state.locked) return;
  const selected = state.selected;
  await loadQueue();
  if (selected && selected === state.selected) await openRecord(selected.mode, selected.id);
});
byId('next').addEventListener('click', () => void loadQueue(true)); byId('reload').addEventListener('click', () => location.reload());
byId('retry').addEventListener('click', () => { if (state.pending) void mutate(state.pending.path, JSON.parse(state.pending.body)); });
byId('abandon').addEventListener('click', () => { if (!state.busy) { state.pending = null; refreshControls(); const selected = state.selected; if (selected) void openRecord(selected.mode, selected.id); void loadQueue(); } });
try {
  const bootstrap = await api(`${base}staff/bootstrap/`);
  if (bootstrap.actor_id !== actor || bootstrap.browser_binding !== binding || bootstrap.csrf_token !== csrf) lock();
  else queue(initialQueue);
} catch (error) { if (!state.locked) { status(error.message); byId('reload').hidden = false; } }
