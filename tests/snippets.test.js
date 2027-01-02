// The browser scripts, run against a simulated site (no network, no account).   Run:  node --test tests/snippets.test.js
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path'), vm = require('vm');
const DIR = path.join(__dirname, '..', 'skills', 'notebooklm-chat-sync', 'scripts');
const ZH = /[\u4e00-\u9fff]/;

function memoryIndexedDB(keyPath) {                       // just the few IndexedDB calls the scripts use
  const rows = new Map(), later = f => setTimeout(f, 0);
  const store = { getAll: () => { const q = {}; later(() => { q.result = [...rows.values()]; q.onsuccess(); }); return q; }, put: v => rows.set(v[keyPath], v) };
  const db = { transaction: () => { const tx = { objectStore: () => store }; later(() => tx.oncomplete && tx.oncomplete()); return tx; }, createObjectStore() {} };
  return { open: () => { const r = { result: db }; later(() => r.onsuccess()); return r; }, rows };
}
function page(site, keyPath, db = memoryIndexedDB(keyPath)) {   // site(url, options) returns the answer: undefined = 404, a number = that HTTP error
  const w = { console: { log() {}, warn() {} }, setTimeout: (f, ms) => setTimeout(f, Math.min(ms, 1)), Date, URLSearchParams, Blob, downloads: [],
    document: { cookie: '', createElement: () => ({ click() { w.downloads.push({ name: this.download, blob: this.href }); } }) }, URL: { createObjectURL: b => b },
    indexedDB: db, fetch: async (url, o) => { const b = site(String(url), o || {}); const bad = b === undefined ? 404 : typeof b === 'number' ? b : 0;
      return { ok: !bad, status: bad || 200, json: async () => b, text: async () => typeof b === 'string' ? b : JSON.stringify(b) }; } };
  w.window = w; return vm.createContext(w);
}
const script = (file, edit = s => s) => '{\n' + edit(fs.readFileSync(path.join(DIR, file), 'utf8')) + '\n}';
async function finish(w, v) { for (let i = 0; i < 500 && !/^(done|error|selftest-passed|paused)/.test(w[v].status); i++) await new Promise(r => setTimeout(r, 5)); return w[v]; }

const known = (snap, ids) => s => s.replace(/const KNOWN = \{[^\n]*\};/, `const KNOWN = {"${snap}": "${ids}"};`);
const autoDownload = s => s.replace('const AUTO_DOWNLOAD = false;', 'const AUTO_DOWNLOAD = true;');
async function downloaded(w) { for (let i = 0; i < 500 && !w.downloads.length; i++) await new Promise(r => setTimeout(r, 5)); assert.strictEqual(w.downloads.length, 1); return JSON.parse(await w.downloads[0].blob.text()); }
const plain = x => JSON.parse(JSON.stringify(x));        // objects made inside the page have another Object.prototype
// What users paste into a public issue must not hold titles, text or IDs of their chats
function assertShareable(w, v, secrets) {
  const r = w[v + 'Report'](), text = r + JSON.stringify(w[v].selftest.checks); assert.ok(JSON.parse(r).checks.length);
  for (const s of secrets) { assert.ok(JSON.stringify([w[v].selftest, w[v].todo, w[v].failed]).includes(s), 'the test itself is wrong: ' + s); assert.ok(!text.includes(s), `the report shows ${s}`); }
  assert.doesNotMatch(text, /[0-9a-f]{8}-[0-9a-f]{4}-|[0-9a-f]{16}/); return JSON.parse(r);
}
const progress = S => [S.todo.length, S.done, S.resumed, S.fetched, S.failed.length];

const U = n => `0000000${n}-0000-4000-8000-000000000000`;
const claudeSite = url => {
  if (url === '/api/organizations') return [{ uuid: U(9), capabilities: ['chat'] }];
  if (url.includes('/chat_conversations?')) return [1, 2].map(n => ({ uuid: U(n), name: n === 1 ? 'First' : '', updated_at: `2026-12-0${n}T00:00:00Z` }));
  if (url.endsWith('/projects')) return [];
  if (url.includes('/chat_conversations/')) return { current_leaf_message_uuid: 'c', chat_messages: [
    { uuid: 'a', sender: 'human', content: [{ type: 'text', text: 'question' }], attachments: [{ file_name: 'f.txt', extracted_content: 'inside' }] },
    { uuid: 'x', parent_message_uuid: 'a', sender: 'assistant', content: [{ type: 'text', text: 'an abandoned branch' }] },
    { uuid: 'c', parent_message_uuid: 'a', sender: 'assistant', content: [{ type: 'text', text: 'answer' }] }] };
};

test('Claude: fetches only what is new, keeps the shown branch, writes both languages', async () => {
  const expected = {
    en: '# First\n- Project: no project\n- Last updated: 2026-12-01\n- Link: https://claude.ai/chat/' + U(1) + '\n\n## 🙋 User\n[Attachment: f.txt]\ninside\nquestion\n\n## 🤖 Claude\nanswer\n',
    'zh-TW': '# First\n- 專案：無專案\n- 最後更新：2026-12-01\n- 連結：https://claude.ai/chat/' + U(1) + '\n\n## 🙋 使用者\n【附件：f.txt】\ninside\nquestion\n\n## 🤖 Claude\nanswer\n' };
  for (const [lang, text] of Object.entries(expected)) {
    const w = page(claudeSite, 'id'); vm.runInContext(script('claude_snippet.js', s => s.replace("const LANG = 'zh-TW'", `const LANG = '${lang}'`)), w);
    const S = await finish(w, '__cl'); assert.strictEqual(S.status, 'done'); assert.strictEqual(w.indexedDB.rows.get(U(1)).text, text); assert.strictEqual(w.indexedDB.rows.size, 2);
  }
  const w = page(claudeSite, 'id');   // chat 1 was uploaded after its last change: only chat 2 is fetched
  vm.runInContext(script('claude_snippet.js', known('2026-12-01T12:00:00Z', '00000001')), w);
  await finish(w, '__cl'); assert.deepStrictEqual([...w.indexedDB.rows.keys()], [U(2)]); assert.deepStrictEqual(progress(w.__cl), [1, 1, 0, 1, 0]);
  const again = page(claudeSite, 'id', w.indexedDB);   // run again without KNOWN: chat 2 is still saved in the browser, chat 1 is fetched now
  vm.runInContext(script('claude_snippet.js', autoDownload), again); await finish(again, '__cl'); assert.deepStrictEqual(progress(again.__cl), [2, 2, 1, 1, 0]);
  assertShareable(again, '__cl', ['First', 'question', 'answer', U(1).slice(0, 8)]);
  assert.strictEqual((await downloaded(again)).length, 2); assert.strictEqual(again.__cl.downloadedChats, 2);
});

test('The report says what changed on a site without showing the content', async () => {
  const run = async site => { const w = page(site, 'id'); vm.runInContext(script('claude_snippet.js'), w); await finish(w, '__cl'); return w.__clReport(); };
  const list = f => url => url.includes('/chat_conversations?') ? f : claudeSite(url);
  assert.match(await run(list({ data: ['My secret'], total: 1 })), /not an array but an object with data, total/);
  let r = await run(list([{ uuid: 'My secret', name: 'x', updated_at: '2026-12-01T00:00:00Z' }])); assert.match(r, /not a UUID but text of 9 characters/); assert.ok(!r.includes('My secret'));
  r = await run(list([{ uuid: U(1), name: 'x', updated_at: 'My secret' }])); assert.match(r, /unexpected time field: text of 9 characters/); assert.ok(!r.includes('My secret'));
  r = await run(url => { if (url.includes('/chat_conversations/')) throw new Error(`Unexpected token 'M', "My secret"... is not valid JSON`); return claudeSite(url); });
  assert.match(r, /tried 2: chat 1: .*not valid JSON/); assert.ok(!r.includes('My secret'));
});

// ---- Gemini: the site answers RPC calls with nested arrays without names; positions copied from the real site ----
const G = n => 'c_' + String(n).padStart(16, '0'), DEC = 1796000000;                       // DEC = 2026-11-30
const at = (o) => { const a = []; for (const [k, v] of Object.entries(o)) a[k] = v; return Array.from(a, x => x === undefined ? null : x); };
const cand = (id, text, more = {}) => at({ 0: id, 1: [text], ...more });
const turn = (time, user, cands, chosen, files) => at({ 2: [at({ 0: user, 4: files && [at({ 4: files.map(f => [0, 0, f]) })] })], 3: at({ 0: cands, 3: chosen }), 4: [time] });
function geminiSite(calls, { brokenCanvas } = {}) {
  const chat = (n, title, ts, gem) => at({ 0: G(n), 1: title, 5: [ts, 500000000], 7: gem });
  const lists = { recent: [[chat(1, 'Long one', DEC + 9)], [chat(2, 'Uploaded', DEC), chat(3, 'Continued', DEC + 5000)]], pinned: [[chat(4, 'Only when pinned', DEC)]], unpinned: [[chat(2, 'Uploaded', DEC), chat(5, 'In a notebook', DEC, 'notebooks/x')]] };
  const canvas = at({ 0: 'page.html', 2: 'My page', 32: [0, 0, '<html><head><style>x{}</style></head><body><h1>Hi</h1><ul><li>one &amp; two</li></ul></body></html>'] });
  const reads = {
    [G(1)]: [[turn(DEC + 8, 'second question', [cand('r2', 'the reply you do not see'), cand('r3', 'see https://googleusercontent.com/immersive_entry_chip/0', {
      12: [{ 57: [[['https://googleusercontent.com/immersive_entry_chip/0'], 'page.html', 0, 'My page']] }], 30: brokenCanvas ? null : [canvas] })], 'r3')],
             [turn(DEC, 'first question', [cand('r1', 'first answer')], 'r1', ['photo.png'])]],
    [G(3)]: [[turn(DEC + 4000, 'and now?', [cand('r1', 'more')], 'r1')]], [G(4)]: [[turn(DEC, 'q', [cand('r1', 'a')], 'r1')]] };
  return (url, o) => {
    if (!url.startsWith('/_/BardChatUi/data/batchexecute?')) return undefined;
    const [[[id, payload]]] = JSON.parse(o.body.get('f.req')), p = JSON.parse(payload); let r;
    if (id === 'MaZiqc') { const f = p[2], L = lists[f[9] ? 'recent' : f[0] ? 'pinned' : 'unpinned'], i = Number(p[1] || 0); r = [null, i + 1 < L.length ? String(i + 1) : null, L[i]]; }
    else { calls.push(p[0]); const L = reads[p[0]], i = Number(p[2] || 0); if (!L) return 400; r = [L[i], i + 1 < L.length ? String(i + 1) : null]; }
    return ")]}'\n\n99\n" + JSON.stringify([['wrb.fr', id, JSON.stringify(r), null, null, null, 'generic']]) + '\n';
  };
}
const geminiPage = (site, db) => { const w = page(site, 'id', db); w.WIZ_global_data = { SNlM0e: 'a', cfb2h: 'b', FdrFJe: 'c' }; return w; };

test('Gemini: merges the lists, reads every page, keeps the shown reply and Canvas, skips what is uploaded', async () => {
  const calls = [], w = geminiPage(geminiSite(calls)); const iso = s => new Date(s * 1000 + 500).toISOString();
  const edit = s => autoDownload(known(iso(DEC), `${G(2)} ${G(3)}`)(s));
  vm.runInContext(script('gemini_snippet.js', edit), w); const S = await finish(w, '__gem');
  assert.strictEqual(S.status, 'done', JSON.stringify(S.selftest)); assert.strictEqual(S.total, 5); assert.deepStrictEqual(plain(S.skipped_notebook), ['In a notebook']);
  assert.deepStrictEqual(plain(S.todo).sort(), [[G(1), 'Long one', 'NEW'], [G(3), 'Continued', 'CHANGED'], [G(4), 'Only when pinned', 'NEW']]);
  assert.deepStrictEqual(progress(S), [3, 3, 0, 3, 0]); assert.ok(!calls.includes(G(2)) && !calls.includes(G(5)));
  const file = await downloaded(w); assert.match(w.downloads[0].name, /^gemini_sync_\d{8}\.json$/); assert.strictEqual(file.total, 3); assert.strictEqual(S.downloadedChats, 3);
  assertShareable(w, '__gem', ['Long one', 'Continued', 'first question', 'first answer', G(1)]);
  assert.deepStrictEqual(file.data.find(c => c.id === G(1)).turns, [
    { time: DEC, user: 'first question', files: ['photo.png'], reply: 'first answer', chips: [], canv: [] },
    { time: DEC + 8, user: 'second question', files: [], reply: 'see https://googleusercontent.com/immersive_entry_chip/0',
      chips: [{ url: 'https://googleusercontent.com/immersive_entry_chip/0', file: 'page.html', title: 'My page' }], canv: [{ file: 'page.html', title: 'My page', content: '# Hi\n- one & two', plain: true }] }]);
  w.indexedDB.rows.delete(G(4)); const again = geminiPage(geminiSite(calls), w.indexedDB);   // run again: two are still saved in the browser
  vm.runInContext(script('gemini_snippet.js', edit), again); assert.strictEqual((await finish(again, '__gem')).status, 'done');
  assert.deepStrictEqual(progress(again.__gem), [3, 3, 2, 1, 0]); assert.strictEqual((await downloaded(again)).total, 3);
});

test('Gemini: stops instead of dropping a Canvas it cannot read', async () => {
  const w = geminiPage(geminiSite([], { brokenCanvas: true })); vm.runInContext(script('gemini_snippet.js', autoDownload), w);
  assert.match((await finish(w, '__gem')).status, /^error/); await new Promise(r => setTimeout(r, 30)); assert.strictEqual(w.downloads.length, 0);
});

// ---- ChatGPT ----
const T0 = 1796000000;
function chatgptSite({ limited = 0, broken = [] } = {}, count = 3) {
  const chats = Array.from({ length: count }, (_, i) => ({ id: U(i + 1), title: 'Chat ' + (i + 1), update_time: i === 1 ? new Date((T0 + 5) * 1000).toISOString() : T0 + 5, gizmo_id: i === 2 ? 'g-p-1' : null }));
  const msg = (role, text, more = {}) => ({ author: { role }, recipient: 'all', create_time: T0, content: { content_type: 'text', parts: [text] }, metadata: {}, ...more });
  const hits = {};
  return url => {
    if (url === '/api/auth/session') return { accessToken: 'x' };
    if (url.startsWith('/backend-api/conversations?')) return { items: chats, total: chats.length };
    if (url.startsWith('/backend-api/gizmos/snorlax/sidebar')) return { items: [{ gizmo: { gizmo: { id: 'g-p-1', display: { name: 'My project' } } } }] };
    if (url.startsWith('/backend-api/gizmos/g-p-1/conversations')) return { items: chats.slice(2, 3), cursor: null };
    const c = chats.find(x => url === '/backend-api/conversation/' + x.id); if (!c) return undefined;
    hits[c.id] = (hits[c.id] || 0) + 1; if (hits[c.id] > (c === chats[0] ? 1 : 0) && hits[c.id] <= limited + (c === chats[0] ? 1 : 0)) return 429;   // the self-test reads chat 1 first
    if (broken.includes(c.id) && hits[c.id] > 1 - (c === chats[0] ? 0 : 1)) return { ...c, mapping: null };
    return { ...c, conversation_id: c.id, create_time: T0, current_node: 'e', mapping: {
      a: { parent: null, message: msg('system', 'hidden', { metadata: { is_visually_hidden_from_conversation: true } }) }, b: { parent: 'a', message: msg('user', 'question', { metadata: { attachments: [{ name: 'f.pdf', id: 'secret' }] } }) },
      x: { parent: 'b', message: msg('assistant', 'an abandoned branch') }, d: { parent: 'b', message: msg('assistant', 'thinking', { content: { content_type: 'thoughts', parts: ['hmm'] } }) },
      e: { parent: 'd', message: msg('assistant', 'answer') } } };
  };
}

test('ChatGPT: keeps the shown branch, slims it, knows projects, downloads only this run', async () => {
  const w = page(chatgptSite(), 'conversation_id'); w.indexedDB.rows.set(U(9), { conversation_id: U(9), _list_update_ms: 1, _packed: null });   // left from an earlier run
  vm.runInContext(script('chatgpt_snippet.js', s => autoDownload(known(new Date((T0 + 60) * 1000).toISOString(), U(1).slice(0, 8))(s))), w); const S = await finish(w, '__gpt');
  assert.strictEqual(S.status, 'done', JSON.stringify(S.selftest)); assert.deepStrictEqual(progress(S), [2, 2, 0, 2, 0]);
  const file = await downloaded(w); assert.deepStrictEqual(file.map(c => c.conversation_id).sort(), [U(2), U(3)]); assert.strictEqual(S.downloadedChats, 2);
  assertShareable(w, '__gpt', ['Chat 2', 'Chat 3', 'question', U(2).slice(0, 8)]);
  const c = file.find(x => x.conversation_id === U(3)); assert.strictEqual(c._project_name, 'My project');
  assert.deepStrictEqual(Object.keys(c.mapping).sort(), ['a', 'b', 'd', 'e']); assert.strictEqual(c.mapping.a.message, null); assert.strictEqual(c.mapping.d.message, null);
  assert.deepStrictEqual(c.mapping.b.message.metadata, { attachments: [{ name: 'f.pdf' }] }); assert.deepStrictEqual(c.mapping.e.message.content.parts, ['answer']);
});

test('ChatGPT: rests when rate-limited, then fetches what was refused; the counts still add up', async () => {
  const w = page(chatgptSite({ limited: 6 }, 7), 'conversation_id'); vm.runInContext(script('chatgpt_snippet.js'), w); const S = await finish(w, '__gpt');
  assert.strictEqual(S.status, 'done'); assert.ok(S.cooldowns >= 1); assert.strictEqual(w.indexedDB.rows.size + S.failed.length, 7); assert.deepStrictEqual(progress(S), [7, 7, 0, w.indexedDB.rows.size, S.failed.length]);
  assert.ok(w.indexedDB.rows.size >= 5);
});

test('ChatGPT: does not download when chats cannot be read', async () => {
  const w = page(chatgptSite({ broken: [U(1), U(2)] }), 'conversation_id'); vm.runInContext(script('chatgpt_snippet.js', autoDownload), w);
  assert.match((await finish(w, '__gpt')).status, /^error: the structure of 2 chats/); const r = assertShareable(w, '__gpt', ['Chat 1', 'Chat 2']); assert.strictEqual(r.counts.failed, 2); assert.strictEqual(Object.values(r.failures).reduce((a, b) => a + b), 2); await new Promise(r => setTimeout(r, 30)); assert.strictEqual(w.downloads.length, 0);
});

for (const [file, v, key] of [['claude_snippet.js', '__cl', 'id'], ['chatgpt_snippet.js', '__gpt', 'conversation_id'], ['gemini_snippet.js', '__gem', 'id']]) {
  test(`${file}: reports its version, stops when the site does not match, speaks English`, async () => {
    const version = fs.readFileSync(path.join(DIR, file), 'utf8').match(/^const VERSION = '([\d.]+)'/m)[1];
    const w = page(() => undefined, key); const started = vm.runInContext(script(file), w);
    assert.ok(started.startsWith(`started v${version}`)); assert.doesNotMatch(started, ZH);
    const S = await finish(w, v); assert.match(S.status, /^error: self-test failed/); assert.strictEqual(S.selftest.version, version);
    assert.doesNotMatch(JSON.stringify([S.status, S.log, S.selftest]), ZH); assert.strictEqual(w.indexedDB.rows.size, 0);
  });
  test(`${file}: no Chinese in any message (labels written for zh-TW users aside)`, () => {
    const code = fs.readFileSync(path.join(DIR, file), 'utf8').split(/\r?\n/).map(l => l.replace(/\/\*.*?\*\//g, '').replace(/(^|[\s;,)])\/\/.*$/, '')).join('\n')
      .replace(/^ *: \{\n *untitled: '（[\s\S]*?^ *\};/m, '').split('\n');       // the block of labels for zh-TW users
    assert.deepStrictEqual(code.filter(l => ZH.test(l)), []);
  });
}
