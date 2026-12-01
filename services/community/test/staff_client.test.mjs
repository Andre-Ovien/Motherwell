import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import test from 'node:test';

const source = await readFile(new URL('../staff/app.js', import.meta.url), 'utf8');
const actor = '00000000-0000-4000-8000-000000000001';
const firstId = '00000000-0000-4000-8000-000000000002';
const secondId = '00000000-0000-4000-8000-000000000003';
const binding = 'a'.repeat(64), csrf = 'c'.repeat(64);
const prefix = '/staff/api/v1/community/';
const settle = async () => { for (let i = 0; i < 12; i++) await new Promise(setImmediate); };

class Element {
  constructor(tag, text = '') { this.tagName = tag.toUpperCase(); this.textContent = text; this.children = []; this.listeners = {}; this.dataset = {}; this.disabled = false; this.hidden = false; this.value = ''; this.id = ''; }
  set innerHTML(_value) { throw new Error('Untrusted Community content must use text nodes.'); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  addEventListener(event, callback) { (this.listeners[event] ??= []).push(callback); }
  setAttribute(name, value) { this[name] = value; }
  focus() {}
  async fire(event = 'click') { for (const callback of this.listeners[event] ?? []) await callback(); await settle(); }
  async click() { if (!this.disabled) await this.fire(); }
}
const descendants = (element) => [element, ...element.children.flatMap(descendants)];
class Document {
  constructor() {
    this.body = new Element('body'); this.body.dataset = { actor, binding, csrf };
    this.ids = new Map();
    for (const [id, tag, text] of [
      ['status', 'p', ''], ['items', 'div', ''], ['detail', 'section', ''], ['pending', 'div', ''],
      ['filter', 'select', ''], ['posts', 'button', 'Posts'], ['reports', 'button', 'Reports'],
      ['refresh', 'button', 'Refresh'], ['next', 'button', 'More records'], ['retry', 'button', 'Retry'],
      ['abandon', 'button', 'Stop retrying'], ['reload', 'button', 'Reload'],
    ]) { const el = new Element(tag, text); el.id = id; this.ids.set(id, el); this.body.append(el); }
    this.ids.get('pending').hidden = true; this.ids.get('reload').hidden = true;
  }
  createElement(tag) { return new Element(tag); }
  getElementById(id) { return this.ids.get(id); }
  querySelectorAll(selector) {
    const excluded = [...selector.matchAll(/:not\(#([^)]*)\)/g)].map((match) => match[1]);
    return descendants(this.body).filter((el) => ['BUTTON', 'SELECT'].includes(el.tagName) && !excluded.includes(el.id));
  }
}
const reply = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } });
function find(document, text) { return descendants(document.body).find((el) => el.tagName === 'BUTTON' && el.textContent === text); }
async function harness(handler = () => undefined, initialQueue = 'posts') {
  const document = new Document(), calls = [];
  document.body.dataset.queue = initialQueue;
  const records = [firstId, secondId].map((id, index) => ({ id, author_id: actor, author_display_name: `Chosen alias ${index + 1}`, body: index ? 'Second post' : '<img src=x onerror=privateAction()>', status: 'visible', version: 1, created_at: '2026-11-20T10:00:00Z' }));
  const fetch = async (path, options) => {
    calls.push({ path, options });
    const controlled = await handler(path, options, records);
    if (controlled !== undefined) return controlled;
    if (path === prefix + 'staff/bootstrap/') return reply({ actor_id: actor, browser_binding: binding, csrf_token: csrf });
    if (path === prefix + 'moderation/posts/') return reply({ results: records, next: null, previous: null });
    if (path === prefix + 'moderation/reports/') return reply({ results: [], next: null, previous: null });
    const record = records.find((row) => path === `${prefix}moderation/posts/${row.id}/`);
    if (record) return reply(record);
    throw new Error('Unexpected controlled request: ' + path);
  };
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
  await new AsyncFunction('document', 'fetch', 'location', 'crypto', 'AbortSignal', 'URL', source)(document, fetch, { origin: 'http://127.0.0.1:8020', reload() {} }, { randomUUID }, AbortSignal, URL);
  await settle();
  return { document, calls, records };
}

test('staff uses its frozen original binding and renders Community text without HTML', async () => {
  const h = await harness();
  assert.equal(h.document.getElementById('items').children.length, 2);
  await h.document.getElementById('items').children[0].click();
  assert.ok(descendants(h.document.getElementById('detail')).some((el) => el.textContent === h.records[0].body));
  assert.equal(descendants(h.document.body).filter((el) => el.tagName === 'IMG').length, 0);
  for (const call of h.calls) {
    assert.ok(call.path.startsWith(prefix)); assert.equal(call.options.credentials, 'same-origin');
    assert.equal(call.options.headers['X-Community-Browser-Binding'], binding);
    assert.equal(call.options.headers['X-Community-CSRF'], csrf);
  }
});

test('staff reads attached photos through its bound API and accepts only inline JPEG data', async () => {
  const h = await harness((path, _options, records) => {
    if (path === `${prefix}moderation/posts/${firstId}/image/`) return reply({ image: '/9j/2Q==' });
    if (path === `${prefix}moderation/posts/${secondId}/image/`) return reply({ image: 'https://example.test/remote-image.jpg' });
    for (const record of records) { record.body = ''; record.has_image = true; }
  });
  const queue = h.document.getElementById('items');
  assert.ok(descendants(queue).some((el) => el.textContent === 'Photo attached'));
  await queue.children[0].click();
  const fetchPhoto = h.calls.find((call) => call.path === `${prefix}moderation/posts/${firstId}/image/`);
  assert.equal(fetchPhoto.options.headers['X-Community-Browser-Binding'], binding);
  assert.equal(fetchPhoto.options.credentials, 'same-origin');
  assert.equal(descendants(h.document.body).find((el) => el.tagName === 'IMG').src, 'data:image/jpeg;base64,/9j/2Q==');
  await queue.children[1].click();
  assert.ok(descendants(h.document.body).some((el) => el.textContent === 'The post photo could not be loaded.'));
  assert.equal(descendants(h.document.body).filter((el) => el.tagName === 'IMG').length, 0);
});

test('a timed-out moderation action freezes navigation and retries exactly once with the same body and key', async () => {
  let attempts = 0;
  const h = await harness((path, options, records) => {
    if (options.method !== 'POST') return;
    attempts++;
    if (attempts === 1) throw new Error('Controlled connection failure');
    records[0].status = 'removed'; records[0].version++;
    return reply({ id: firstId, status: 'removed', version: 2 });
  });
  await h.document.getElementById('items').children[0].click();
  descendants(h.document.getElementById('detail')).find((el) => el.tagName === 'TEXTAREA').value = 'Synthetic moderation reason';
  await find(h.document, 'Remove content').click();
  assert.equal(h.document.getElementById('pending').hidden, false);
  assert.equal(h.document.getElementById('reports').disabled, true);
  await h.document.getElementById('retry').click();
  const sends = h.calls.filter((call) => call.options.method === 'POST');
  assert.equal(sends.length, 2);
  assert.equal(sends[0].options.body, sends[1].options.body);
  assert.equal(sends[0].options.headers['Idempotency-Key'], sends[1].options.headers['Idempotency-Key']);
  assert.equal(h.document.getElementById('pending').hidden, true);
  assert.ok(find(h.document, 'Restore content'));
});

test('selecting another record removes old action controls and fences even a detached old form', async () => {
  let release;
  const h = await harness((path) => path === `${prefix}moderation/posts/${secondId}/` ? new Promise((resolve) => { release = resolve; }) : undefined);
  await h.document.getElementById('items').children[0].click();
  const oldAction = find(h.document, 'Remove content');
  descendants(h.document.getElementById('detail')).find((el) => el.tagName === 'TEXTAREA').value = 'Old record reason';
  await h.document.getElementById('items').children[1].click();
  assert.equal(find(h.document, 'Remove content'), undefined);
  await oldAction.fire();
  assert.equal(h.calls.filter((call) => call.options.method === 'POST').length, 0);
  release(reply(h.records[1])); await settle();
  assert.ok(find(h.document, 'Remove content'));
});

test('changing queue type cannot route an old post as a report while the next queue loads', async () => {
  let release;
  const h = await harness((path) => path === prefix + 'moderation/reports/' ? new Promise((resolve) => { release = resolve; }) : undefined);
  const oldPost = h.document.getElementById('items').children[0];
  await h.document.getElementById('reports').click();
  assert.equal(h.document.getElementById('items').children.length, 0);
  await oldPost.fire();
  assert.ok(!h.calls.some((call) => call.path === `${prefix}moderation/reports/${firstId}/`));
  release(reply({ results: [], next: null })); await settle();
});

test('expired or replaced staff access clears private content and never bootstraps a replacement session automatically', async () => {
  const h = await harness((path) => path === `${prefix}moderation/posts/${firstId}/` ? reply({ code: 'session_changed' }, 401) : undefined);
  await h.document.getElementById('items').children[0].click();
  assert.equal(h.document.getElementById('items').children.length, 0);
  assert.equal(h.document.getElementById('reload').hidden, false);
  assert.equal(h.document.getElementById('posts').disabled, true);
  assert.equal(h.calls.filter((call) => call.path === prefix + 'staff/bootstrap/').length, 1);
  assert.equal(descendants(h.document.getElementById('detail')).filter((el) => el.tagName === 'TEXTAREA').length, 0);
});

test('a Reports launch opens Reports after the original browser binding is checked', async () => {
  const h = await harness(undefined, 'reports');
  assert.ok(h.calls.some((call) => call.path === prefix + 'moderation/reports/'));
  assert.ok(!h.calls.some((call) => call.path === prefix + 'moderation/posts/'));
  assert.equal(h.document.getElementById('reports')['aria-pressed'], 'true');
});

test('public pagination links are rewritten beneath the staff cookie path on the current origin', async () => {
  const h = await harness((path, options, records) => {
    if (path === prefix + 'moderation/posts/') return reply({results: [records[0]], next: 'http://192.168.1.114:8020/api/v1/community/moderation/posts/?page_size=20&cursor=opaque'});
    if (path === prefix + 'moderation/posts/?page_size=20&cursor=opaque') return reply({results: [records[1]], next: null});
  });
  await h.document.getElementById('next').click();
  assert.ok(h.calls.some((call) => call.path === prefix + 'moderation/posts/?page_size=20&cursor=opaque'));
  assert.equal(h.document.getElementById('items').children.length, 2);
});
