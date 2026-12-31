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
function page(site, keyPath) {
  const w = { console: { log() {}, warn() {} }, setTimeout: (f, ms) => setTimeout(f, Math.min(ms, 1)), Date, URLSearchParams, document: { cookie: '' },
    indexedDB: memoryIndexedDB(keyPath), fetch: async url => { const b = site(String(url)); return { ok: b !== undefined, status: b === undefined ? 404 : 200, json: async () => b, text: async () => JSON.stringify(b) }; } };
  w.window = w; return vm.createContext(w);
}
const script = (file, edit = s => s) => '{\n' + edit(fs.readFileSync(path.join(DIR, file), 'utf8')) + '\n}';
async function finish(w, v) { for (let i = 0; i < 500 && !/^(done|error|selftest-passed|paused)/.test(w[v].status); i++) await new Promise(r => setTimeout(r, 5)); return w[v]; }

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
    const w = page(claudeSite, 'id'); vm.runInContext(script('export_snippet.js', s => s.replace("const LANG = 'zh-TW'", `const LANG = '${lang}'`)), w);
    const S = await finish(w, '__cl'); assert.strictEqual(S.status, 'done'); assert.strictEqual(w.indexedDB.rows.get(U(1)).text, text); assert.strictEqual(w.indexedDB.rows.size, 2);
  }
  const w = page(claudeSite, 'id');   // chat 1 was uploaded after its last change: only chat 2 is fetched
  vm.runInContext(script('export_snippet.js', s => s.replace(/const KNOWN = \{[^\n]*\};/, `const KNOWN = {"2026-12-01T12:00:00Z": "00000001"};`)), w);
  await finish(w, '__cl'); assert.deepStrictEqual([...w.indexedDB.rows.keys()], [U(2)]);
});

for (const [file, v, key] of [['export_snippet.js', '__cl', 'id'], ['chatgpt_snippet.js', '__gpt', 'conversation_id'], ['gemini_snippet.js', '__gem', 'id']]) {
  test(`${file}: reports its version, stops when the site does not match, speaks English`, async () => {
    const version = fs.readFileSync(path.join(DIR, file), 'utf8').match(/^const VERSION = '([\d.]+)'/m)[1];
    const w = page(() => undefined, key); const started = vm.runInContext(script(file), w);
    assert.ok(started.startsWith(`started v${version}`)); assert.doesNotMatch(started, ZH);
    const S = await finish(w, v); assert.match(S.status, /^error: self-test failed/); assert.strictEqual(S.selftest.version, version);
    assert.doesNotMatch(JSON.stringify([S.status, S.log, S.selftest]), ZH); assert.strictEqual(w.indexedDB.rows.size, 0);
  });
  test(`${file}: no Chinese in any message (labels written for zh-TW users aside)`, () => {
    const code = fs.readFileSync(path.join(DIR, file), 'utf8').split(/\r?\n/).map(l => l.replace(/\/\*.*?\*\//g, '').replace(/(^|[\s;,)])\/\/.*$/, '')).filter(l => !l.includes("untitled: '（"));
    assert.deepStrictEqual(code.filter(l => ZH.test(l)), []);
  });
}
