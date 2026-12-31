// 在 claude.ai 頁面執行（內建瀏覽器或 Claude in Chrome 的 javascript 工具），整段包在 { } 裡送出。版本見下方 const VERSION（自我檢查和啟動訊息都用它）。訊息一律英文（給各國使用者和 agent 看）
// 只抓 NEW + CHANGED 的 Claude 對話，輸出 claude_sync.py plan 吃的標準格式。
// v2.0：背景執行（不再卡住 javascript 工具的 45 秒上限）、每篇存進 IndexedDB（clSync）、正式抓之前先自我檢查、
//       打包分段回傳（內建瀏覽器不能下載）；用 Chrome 時也可以改呼叫 window.__clDownload() 直接下載。
// v2.1：最後一段太短會補 '#PAD###…'，確保工具把它存成檔案（collect_chunks.py 1.2 會切掉）。
// 用的是 claude.ai 網頁自己的 API（不是公開 API），改版可能失效。欄位有名字，比 Gemini 的位置陣列穩（推論），但一樣要自我檢查。
// 把 SELFTEST_ONLY 改成 true，就只跑自我檢查，不抓資料。

const VERSION = '2.5'; // 唯一的版本號：自我檢查回報的 version、最後的 started 訊息都從這裡來
const LANG = 'zh-TW'; // v2.3：寫進來源的標籤用哪種語言（zh-TW / en），claude_sync.py snippet 會照 policy.json 填
const SELFTEST_ONLY = false;
// v2.2：AUTO_DOWNLOAD = true 時，跑完會自己把結果下載成檔案（存到瀏覽器的下載資料夾）。
// 給「不能分段回傳」的平台（Antigravity、ChatGPT Work…）或使用者自己貼到 DevTools Console 時用。
// claude_sync.py snippet <來源> --auto-download 會產生填好 KNOWN、打開這個開關的版本。
const AUTO_DOWNLOAD = false;
const KNOWN = {/* 用 python claude_sync.py snippet <來源> 產生填好的版本；手動時貼上 python claude_sync.py known 的輸出 */};

// ===== 改版時只改這一區（實測 2026-12-03 / 12-08）=====
const CFG = {
  ORGS: '/api/organizations',
  orgOk: (o) => (o.capabilities || []).includes('chat'),
  orgId: (o) => o.uuid,
  LIST: (org, off) => `/api/organizations/${org}/chat_conversations?limit=100&offset=${off}`,
  PROJECTS: (org) => `/api/organizations/${org}/projects`,
  READ: (org, id) => `/api/organizations/${org}/chat_conversations/${id}?tree=True&rendering_mode=messages&render_all_tools=true`,
  list: { id: (c) => c.uuid, name: (c) => c.name, updated: (c) => c.updated_at, project: (c) => c.project_uuid },
  project: { id: (p) => p.uuid, name: (p) => p.name },
  read: {
    messages: (d) => d.chat_messages,
    leaf: (d) => d.current_leaf_message_uuid, // 只收目前顯示的那條分支：從 leaf 往上找 parent
    mid: (m) => m.uuid,
    parent: (m) => m.parent_message_uuid,
    sender: (m) => m.sender, // sender：human / assistant
    text: (m) =>
      (m.content || [])
        .filter((x) => x.type === 'text')
        .map((x) => x.text)
        .join('\n'),
    attachments: (m) => m.attachments || [],
    attName: (a) => a.file_name || '',
    attText: (a) => a.extracted_content || '',
  },
  HUMAN: 'human',
  BOT: 'assistant',
  ID_RE: /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
  MIN_TIME: Date.UTC(2023, 0, 1),
  MIN_RATIO: 0.5, // 清單篇數 < 已上傳篇數 × 0.5 就停
  PROBE_CHATS: 5, // 自我檢查最多試讀幾篇
};
// ===== 以上 =====

const idb = () =>
  new Promise((ok, no) => {
    const r = indexedDB.open('clSync', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('chats', { keyPath: 'id' });
    r.onsuccess = () => ok(r.result);
    r.onerror = () => no(r.error);
  });
const idbAll = async () => {
  const db = await idb();
  return new Promise((ok) => {
    const q = db.transaction('chats').objectStore('chats').getAll();
    q.onsuccess = () => ok(q.result);
  });
};
const idbPut = async (v) => {
  const db = await idb();
  return new Promise((ok, no) => {
    const tx = db.transaction('chats', 'readwrite');
    tx.objectStore('chats').put(v);
    tx.oncomplete = ok;
    tx.onerror = () => no(tx.error);
  });
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const okTime = (s) => {
  const t = Date.parse(s);
  return !Number.isNaN(t) && t >= CFG.MIN_TIME && t <= Date.now() + 2 * 86400e3;
};
const get = async (url, log) => {
  for (let i = 0; i < 5; i++) {
    const r = await fetch(url);
    if (r.status === 429 || r.status >= 500) {
      log && log.push(`${r.status} retrying ${url}`);
      await sleep(10000 * (i + 1));
      continue;
    }
    if (!r.ok) throw new Error(`HTTP ${r.status} ${url}(not signed in, or the site changed)`);
    return r.json();
  }
  throw new Error('retries used up: ' + url);
};
const R = CFG.read;
// 把一篇整理成：目前顯示的那條分支（由舊到新）＋ 健康度
const chainOf = (d) => {
  const msgs = R.messages(d);
  if (!Array.isArray(msgs)) return { ok: false, why: 'chat_messages is not an array', chain: [] };
  const byId = Object.fromEntries(msgs.map((m) => [R.mid(m), m]));
  const leaf = R.leaf(d);
  if (msgs.length && !byId[leaf]) return { ok: false, why: 'cannot find the currently shown branch (leaf)', chain: [] };
  const chain = [];
  let cur = byId[leaf],
    guard = 0;
  while (cur && guard++ < 5000) {
    chain.unshift(cur);
    cur = byId[R.parent(cur)];
  }
  const human = chain.filter((m) => R.sender(m) === CFG.HUMAN),
    bot = chain.filter((m) => R.sender(m) === CFG.BOT);
  return {
    ok: true,
    chain,
    human,
    bot,
    humanText: human.some((m) => R.text(m).trim() || R.attachments(m).length),
    botText: bot.some((m) => R.text(m).trim()),
  };
};
const L =
  LANG === 'en'
    ? {
        untitled: '(untitled chat)',
        project: '- Project: ',
        updated: '- Last updated: ',
        link: '- Link: ',
        att: (n) => `[Attachment: ${n}]`,
        user: '🙋 User',
        none: 'no project',
      }
    : {
        untitled: '（未命名對話）',
        project: '- 專案：',
        updated: '- 最後更新：',
        link: '- 連結：',
        att: (n) => `【附件：${n}】`,
        user: '🙋 使用者',
        none: '無專案',
      };
const toRecord = (c, d, chain, projName) => {
  const name = CFG.list.name(c) || L.untitled,
    upd = CFG.list.updated(c),
    id = CFG.list.id(c);
  let t = `# ${name}\n${L.project}${projName}\n${L.updated}${upd.slice(0, 10)}\n${L.link}https://claude.ai/chat/${id}\n`;
  for (const m of chain) {
    const att = R.attachments(m)
      .map((a) => `${L.att(R.attName(a))}\n${R.attText(a)}`)
      .join('\n');
    t += `\n## ${R.sender(m) === CFG.HUMAN ? L.user : '🤖 Claude'}\n${att ? att + '\n' : ''}${R.text(m)}\n`;
  }
  return { id, name, updated_at: upd, project: projName, msgs: chain.length, text: t };
};

// 自我檢查的 checks 和 report 會被貼到公開的 Issue：不放對話標題、內容、帳號或對話 ID，只說形狀（sample 才有真的內容，只給使用者自己核對）
const scrub = (s) =>
  String(s)
    .replace(/,? *"[\s\S]*"(\.\.\.)? is not valid JSON/g, ' (not valid JSON)') // Chrome 會把內容的開頭寫進錯誤訊息
    .replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f-]{20,}/gi, '<id>')
    .replace(/(c_|g-p-)?\b[0-9a-f]{16,}\b|c_[0-9a-f]{16}/gi, '<id>');
const shape = (v) => {
  if (v === null || v === undefined) return String(v);
  if (Array.isArray(v)) return `an array of ${v.length}`;
  if (typeof v === 'object') return `an object with ${Object.keys(v).slice(0, 12).join(', ') || 'nothing in it'}`;
  return typeof v === 'string' ? `text of ${v.length} characters` : `${typeof v} ${v}`;
};
const report = (script, S) => {
  const why = {};
  for (const f of S.failed || []) why[scrub(f[2])] = (why[scrub(f[2])] || 0) + 1;
  const t = S.selftest || {};
  const nav = typeof navigator === 'undefined' ? {} : navigator;
  return JSON.stringify(
    {
      script,
      version: VERSION,
      status: scrub(S.status),
      browser: nav.userAgent,
      language: nav.language,
      counts: { listed: S.total, todo: (S.todo || []).length, fetched: S.fetched, failed: (S.failed || []).length },
      failures: why,
      checks: t.checks,
    },
    null,
    1,
  );
};

// ===== 自我檢查 =====
window.__clSelfTest = async () => {
  const checks = [];
  const add = (name, ok, detail, warn) => {
    checks.push({ name, ok: !!ok, detail: scrub(detail), level: warn ? 'warn' : 'stop' });
    return !!ok;
  };
  const out = () => ({ ok: checks.every((c) => c.ok || c.level === 'warn'), version: VERSION, org, checks, sample });
  let sample = null,
    org = null;
  try {
    const orgs = await get(CFG.ORGS);
    const o = Array.isArray(orgs) ? orgs.find(CFG.orgOk) : null;
    org = o && CFG.orgId(o);
  } catch (e) {
    add('1 account (organization)', false, e.message);
    return out();
  }
  if (
    !add(
      '1 account (organization)',
      CFG.ID_RE.test(String(org)),
      org ? 'found' : 'no account with chat found (not signed in, or the site changed)',
    )
  )
    return out();
  let items;
  try {
    items = await get(CFG.LIST(org, 0));
  } catch (e) {
    add('2 list API answers', false, e.message);
    return out();
  }
  if (
    !add(
      '2 first list page has chats',
      Array.isArray(items) && items.length > 0,
      Array.isArray(items) ? `${items.length} chats` : `not an array but ${shape(items)}`,
    )
  )
    return out();
  const head = items.slice(0, 5);
  const badId = head.filter((c) => !CFG.ID_RE.test(String(CFG.list.id(c))));
  add('3 chat ID format', !badId.length, badId.length ? `not a UUID but ${shape(CFG.list.id(badId[0]))}` : 'UUID');
  const badName = head.filter((c) => !['string', 'undefined'].includes(typeof CFG.list.name(c)) && CFG.list.name(c) !== null);
  add(
    '4 title field',
    !badName.length,
    badName.length ? `not text but ${shape(CFG.list.name(badName[0]))}` : shape(CFG.list.name(head[0])),
  );
  const badTime = head.filter((c) => !okTime(CFG.list.updated(c)));
  add(
    '5 update time is plausible',
    !badTime.length,
    badTime.length ? `unexpected time field: ${shape(CFG.list.updated(badTime[0]))}` : CFG.list.updated(head[0]),
  );
  if (badId.length || badTime.length) return out();
  try {
    const ps = await get(CFG.PROJECTS(org));
    add(
      '6 project list (only affects project names)',
      Array.isArray(ps),
      Array.isArray(ps) ? `${ps.length} projects` : 'not an array; chats will show no project name',
      true,
    );
  } catch (e) {
    add('6 project list (only affects project names)', false, e.message + '; chats will show no project name', true);
  }
  // 7：前幾篇逐篇試讀，找到 1 篇「分支接得起來、有使用者內容、有 Claude 回答文字」就算過（最新一篇可能剛好是空白對話）
  const tried = []; // 「chat 1」= 清單上的第 1 篇，不寫標題
  let good = null;
  for (const c of items.slice(0, CFG.PROBE_CHATS)) {
    let x;
    try {
      x = chainOf(await get(CFG.READ(org, CFG.list.id(c))));
    } catch (e) {
      tried.push(`chat ${tried.length + 1}: ${e.message}`);
      continue;
    }
    const why = [];
    if (!x.ok) why.push(x.why);
    else {
      if (!x.chain.length) why.push('0 messages');
      if (!x.humanText) why.push('no user content');
      if (!x.botText) why.push('no Claude reply text');
    }
    tried.push(`chat ${tried.length + 1}: ${why.length ? why.join(', ') : 'OK'}`);
    if (!why.length) {
      good = { c, x };
      break;
    }
  }
  add('7 one chat reads back complete', !!good, `tried ${tried.length}: ${tried.join(' | ')}`.slice(0, 400));
  if (good)
    sample = {
      id: String(CFG.list.id(good.c)).slice(0, 8),
      title: CFG.list.name(good.c),
      msgs: good.x.chain.length,
      first_user: R.text(good.x.human[0] || {}).slice(0, 80),
      reply_head: R.text(good.x.bot.find((m) => R.text(m).trim()) || {}).slice(0, 120),
    };
  return out();
};

window.__clReport = () => report('export_snippet.js', window.__cl); // 可以公開貼的報告
window.__cl = { status: 'running', log: [], done: 0, failed: [], todo: [] };
(async () => {
  const S = window.__cl;
  try {
    S.status = 'selftest';
    S.selftest = await window.__clSelfTest();
    if (!S.selftest.ok) {
      S.status = 'error: self-test failed, stopped (see window.__cl.selftest and "When the site changes" in references/sources.md)';
      return;
    }
    if (SELFTEST_ONLY) {
      S.status = 'selftest-passed';
      return;
    }
    S.status = 'running';
    const org = S.selftest.org;
    let list = [];
    for (let off = 0; ; off += 100) {
      const r = await get(CFG.LIST(org, off), S.log);
      if (!Array.isArray(r)) throw new Error('the chat list is not an array (site change?)');
      list = list.concat(r);
      if (r.length < 100) break;
      await sleep(300);
    }
    S.total = list.length;
    const k8 = {};
    for (const [snap, ids] of Object.entries(KNOWN))
      ids
        .split(' ')
        .filter(Boolean)
        .forEach((i) => (k8[i] = snap));
    S.known = Object.keys(k8).length;
    if (S.total === 0) {
      S.status = 'error: the chat list is empty, stopped (site change?)';
      return;
    }
    if (S.known && S.total < S.known * CFG.MIN_RATIO) {
      S.status = `error: the list has only ${S.total} chats but ${S.known} were uploaded before; far too few, stopped`;
      return;
    }
    const badT = list.filter((c) => !okTime(CFG.list.updated(c))).length;
    if (badT > list.length * 0.05) {
      S.status = `error: the update time of ${badT} chats is unreadable, stopped (site change?)`;
      return;
    }
    let projects = {};
    try {
      const ps = await get(CFG.PROJECTS(org), S.log);
      if (Array.isArray(ps)) projects = Object.fromEntries(ps.map((p) => [CFG.project.id(p), CFG.project.name(p)]));
    } catch (e) {
      S.log.push('project list failed: ' + e.message);
    }
    const k = (c) => String(CFG.list.id(c)).slice(0, 8);
    const todo = list.filter((c) => !(k(c) in k8) || CFG.list.updated(c) > k8[k(c)]);
    S.todo = todo.map((c) => [k(c), CFG.list.name(c), k(c) in k8 ? 'CHANGED' : 'NEW']);
    S.todoIds = todo.map((c) => CFG.list.id(c));
    const saved = {};
    (await idbAll()).forEach((x) => (saved[x.id] = x.updated_at));
    const queue = todo.filter((c) => !(CFG.list.id(c) in saved) || CFG.list.updated(c) > saved[CFG.list.id(c)]); // 上次跑到一半的不重抓
    S.resumed = todo.length - queue.length; // 進度：todo = done（已處理）= resumed（以前抓好的）+ fetched（這次抓到的）+ failed
    S.done = S.resumed;
    S.fetched = 0;
    let brokenTree = 0;
    for (const c of queue) {
      try {
        const x = chainOf(await get(CFG.READ(org, CFG.list.id(c)), S.log));
        if (!x.ok) {
          brokenTree++;
          S.failed.push([k(c), CFG.list.name(c), '[site change?] ' + x.why]);
        } else {
          await idbPut(toRecord(c, null, x.chain, projects[CFG.list.project(c)] || L.none));
          S.fetched++;
        } // 0 則訊息的空白對話照樣收，plan 會跳過
      } catch (e) {
        S.failed.push([k(c), CFG.list.name(c), e.message]);
      }
      S.done++;
      await sleep(300);
    }
    if (brokenTree >= 2) S.status = `error: the message tree of ${brokenTree} chats is broken (message fields changed?); do not upload yet`;
    else if (todo.length >= 10 && S.failed.length > todo.length / 5)
      S.status = `error: ${S.failed.length} of ${todo.length} chats failed, too many; do not upload yet`;
    else S.status = 'done';
  } catch (e) {
    S.status = 'error: ' + e.message;
  }
})();

const clRecords = async () => {
  const want = new Set(window.__cl.todoIds || []);
  return (await idbAll()).filter((x) => want.has(x.id));
};
// 打包：gzip → base64，切成 240,000 字一段（遠端工具單次輸出上限約 262KB）。輸出是 list，claude_sync.py plan 直接吃。
window.__clPackAll = async () => {
  const all = await clRecords();
  const json = JSON.stringify(all);
  const gz = await new Response(new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  const u8 = new Uint8Array(gz);
  let bin = '';
  for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  window.__clB64 = btoa(bin);
  window.__CH = 240000;
  window.__clTag = 'cl-' + new Date().toISOString().replace(/\D/g, '').slice(0, 14);
  return {
    chats: all.length,
    chars: json.length,
    b64: window.__clB64.length,
    chunks: Math.ceil(window.__clB64.length / window.__CH),
    tag: window.__clTag,
  };
};
window.__clChunk = (i) => {
  const c = 'CHUNK:' + window.__clTag + ':' + i + '|' + window.__clB64.slice(i * window.__CH, (i + 1) * window.__CH);
  return c.length < 200000 ? c + '#PAD' + '#'.repeat(200000 - c.length) : c; // 太短的段工具會直接顯示、不存檔；補 #PAD（collect_chunks.py 1.2 會切掉）
};
// 用 Claude in Chrome 時可以直接下載（內建瀏覽器不能下載）
window.__clDownload = async () => {
  const name = `claude_sync_${new Date().toISOString().slice(0, 10).replace(/-/g, '')}.json`;
  const all = await clRecords();
  window.__cl.downloadedChats = all.length;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(all)], { type: 'application/json' }));
  a.download = name;
  a.click();
  return name;
};
// AUTO_DOWNLOAD：等跑完（done，或 ChatGPT 限流暫停 paused）就自己下載；error 一律不下載（鐵則：寧可停下）
if (AUTO_DOWNLOAD && !SELFTEST_ONLY)
  (async () => {
    while (!/^(done|error|paused)/.test(String(window.__cl.status))) await new Promise((r) => setTimeout(r, 3000));
    if (/^(done|paused)/.test(window.__cl.status)) {
      window.__cl.downloaded = await window.__clDownload();
      console.log('[sync] downloaded', window.__cl.downloaded);
    } else console.warn('[sync] NOT downloaded:', window.__cl.status);
  })();
'started v' + VERSION + ': self-test first, then poll window.__cl.status / done / todo.length / failed / selftest';
