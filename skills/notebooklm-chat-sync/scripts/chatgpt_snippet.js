// 在 chatgpt.com 頁面執行（內建瀏覽器或 Claude in Chrome 的 javascript 工具），整段包在 { } 裡送出。版本見下方 const VERSION（自我檢查和啟動訊息都用它）。訊息一律英文（給各國使用者和 agent 看）
// 只抓「新的」和「有更新的」ChatGPT 對話，背景執行，進度放在 window.__gpt。
// v1.1：IndexedDB、自我檢查、打包分段回傳。
// v1.2（實測 2026-12-08，551 篇）：
//   - 限流自動休息：連續 STREAK 篇被 429 擋就休息 COOLDOWN_MS 再續抓，最多 MAX_COOLDOWNS 次，被擋掉的會補抓。
//     不必再臨場手寫續抓腳本（臨場版容易漏掉自我檢查和結構驗證）。window.__gpt.stop = true 可以讓它在下一篇前停下。
//   - 抓的時候就瘦身再存：只留 chatgpt_sync.py convert() 會用到的欄位（實測 223 篇 138MB → 8.8MB，轉出結果逐字相同）。
//     存在新的 IndexedDB「gptSync2」，不跟 v1.1 存的原始資料混在一起。
//   - 記錄每篇打包到哪一批：__gptPackAll() 預設只打包還沒搬走的；搬完、組回、比對 SHA256 後呼叫 __gptMarkPacked(tag)。
//   - 最後一段太短會補 '#PAD###…'，確保工具把它存成檔案（collect_chunks.py 1.2 會切掉）。
// 用的是 chatgpt.com 網頁自己的 API（不是公開 API），改版可能失效。
// 把 SELFTEST_ONLY 改成 true，就只跑自我檢查，不抓資料。

const VERSION = '1.6'; // 唯一的版本號：自我檢查回報的 version、最後的 started 訊息都從這裡來
const SELFTEST_ONLY = false;
// v1.3：AUTO_DOWNLOAD = true 時，跑完會自己把結果下載成檔案（存到瀏覽器的下載資料夾）。
// 給「不能分段回傳」的平台（Antigravity、ChatGPT Work…）或使用者自己貼到 DevTools Console 時用。
// claude_sync.py snippet <來源> --auto-download 會產生填好 KNOWN、打開這個開關的版本。
const AUTO_DOWNLOAD = false;
const KNOWN = {/* 用 python claude_sync.py snippet <來源> 產生填好的版本；手動時貼上 python chatgpt_sync.py known 的輸出 */};

// ===== 改版或調整節奏時只改這一區 =====
const CFG = {
  SESSION: '/api/auth/session',
  token: (s) => s && s.accessToken,
  LIST: (off) => `/backend-api/conversations?offset=${off}&limit=100&order=updated`,
  READ: (id) => `/backend-api/conversation/${id}`,
  SIDEBAR: '/backend-api/gizmos/snorlax/sidebar?conversations_per_gizmo=0', // 專案清單
  GIZMO_LIST: (g, cursor) => `/backend-api/gizmos/${g}/conversations?cursor=${cursor}`,
  list: { items: (r) => r && r.items, id: (c) => c.id, title: (c) => c.title, updated: (c) => c.update_time, gizmo: (c) => c.gizmo_id },
  read: {
    mapping: (d) => d && d.mapping,
    current: (d) => d && d.current_node, // 只收目前顯示的分支：從 current_node 往上找 parent
    msg: (n) => n && n.message,
    parent: (n) => n && n.parent,
    role: (m) => m && m.author && m.author.role, // user / assistant / tool / system
    text: (m) => {
      const c = (m && m.content) || {};
      const p = c.parts || [];
      return p.filter((x) => typeof x === 'string').join('\n') || (typeof c.text === 'string' ? c.text : '');
    },
  },
  // 跟 chatgpt_sync.py 的 SKIP_TYPES 一致：這些訊息轉換時一定被丟掉
  SKIP_TYPES: [
    'thoughts',
    'reasoning_recap',
    'user_editable_context',
    'model_editable_context',
    'system_error',
    'tether_browsing_display',
    'execution_output',
  ],
  ID_RE: /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
  MIN_TIME: Date.UTC(2022, 10, 1), // ChatGPT 2022-11 上線
  MIN_RATIO: 0.5,
  PROBE_CHATS: 5,
  DB: 'gptSync2',
  PACE_MS: 3000, // 每篇間隔（實測 3 秒仍會被限流，但比 1.2 秒好）
  STREAK: 5, // 連續幾篇被 429 擋就休息
  COOLDOWN_MS: 40 * 60 * 1000, // 休息多久（實測 40 分鐘後可再抓約 48–90 篇）
  MAX_COOLDOWNS: 8,
  CHUNK: 240000,
  PAD_TO: 200000, // 分段大小；短於 PAD_TO 的段補 #PAD
};
// ===== 以上 =====

const idb = () =>
  new Promise((ok, no) => {
    const r = indexedDB.open(CFG.DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore('chats', { keyPath: 'conversation_id' });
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
const tms = (t) => (typeof t === 'number' ? Math.floor(t * 1000) : Date.parse(t)); // update_time 可能是秒數或 ISO 字串
const okTime = (t) => {
  const v = tms(t);
  return !Number.isNaN(v) && v >= CFG.MIN_TIME && v <= Date.now() + 2 * 86400e3;
};
let H = null;
const auth = async () => {
  const tok = CFG.token(
    await fetch(CFG.SESSION)
      .then((r) => r.json())
      .catch(() => null),
  );
  if (!tok) return false;
  H = { Authorization: 'Bearer ' + tok };
  const acct = (document.cookie.match(/(?:^|; )_account=([^;]+)/) || [])[1];
  if (acct && acct !== 'personal') H['ChatGPT-Account-Id'] = decodeURIComponent(acct); // 團隊工作區（推論）
  return true;
};
// 回傳 JSON；被 429/5xx 擋時記一筆 log 並重試，S.limited 記這一篇有沒有被擋過（用來判斷要不要休息）
const get = async (url, S) => {
  for (let i = 0; i < 6; i++) {
    const r = await fetch(url, { headers: H });
    if (r.status === 401) {
      await auth();
      continue;
    }
    if (r.status === 429 || r.status >= 500) {
      if (S) {
        S.log.push(`${r.status} retrying ${url}`);
        S.limited = true;
      }
      await sleep(10000 * (i + 1));
      continue;
    }
    if (!r.ok) throw new Error(`HTTP ${r.status} ${url}(sign-in expired, or the site changed)`);
    return r.json();
  }
  throw new Error('retries used up: ' + url);
};
const R = CFG.read;
const chainOf = (d) => {
  const mp = R.mapping(d);
  if (!mp || typeof mp !== 'object') return { ok: false, why: 'mapping is missing', chain: [] };
  let cur = mp[R.current(d)];
  if (!cur) return { ok: false, why: 'cannot find the currently shown branch (current_node)', chain: [] };
  const chain = [];
  let guard = 0;
  while (cur && guard++ < 10000) {
    const m = R.msg(cur);
    if (m) chain.unshift(m);
    cur = mp[R.parent(cur)];
  }
  const user = chain.filter((m) => R.role(m) === 'user'),
    bot = chain.filter((m) => R.role(m) === 'assistant');
  return { ok: true, chain, user, bot, userText: user.some((m) => R.text(m).trim()), botText: bot.some((m) => R.text(m).trim()) };
};

// ===== 瘦身：規則跟 chatgpt_sync.py convert() 一模一樣，改一邊就要改另一邊，並重做「前後各轉一次比對」 =====
const SKIP = new Set(CFG.SKIP_TYPES);
const keepMsg = (m) => {
  if (!m) return false;
  const md = m.metadata || {};
  if (md.is_visually_hidden_from_conversation) return false;
  const role = R.role(m),
    r = m.recipient || 'all';
  if (role === 'assistant' && r.startsWith('canmore.')) return true; // Canvas
  if ((role === 'user' || role === 'assistant') && r === 'all')
    return !SKIP.has((m.content || {}).content_type) || (md.attachments || []).length > 0; // 被丟的類型若帶附件，convert 仍會留附件那行
  return false;
};
const slimPart = (p) =>
  p && typeof p === 'object' ? { content_type: p.content_type, ...(typeof p.text === 'string' ? { text: p.text } : {}) } : p;
const slimMsg = (m) => {
  if (!keepMsg(m)) return null;
  const c = m.content || {};
  const md = m.metadata || {};
  return {
    author: { role: R.role(m) },
    recipient: m.recipient,
    create_time: m.create_time,
    content: {
      content_type: c.content_type,
      text: c.text,
      language: c.language,
      title: c.title,
      url: c.url,
      parts: Array.isArray(c.parts) ? c.parts.map(slimPart) : undefined,
    },
    metadata: { attachments: (md.attachments || []).map((a) => ({ name: a.name })) },
  };
};
const slim = (d) => {
  const mp = R.mapping(d) || {};
  const out = {};
  let cur = R.current(d),
    guard = 0;
  while (cur && mp[cur] && !out[cur] && guard++ < 10000) {
    out[cur] = { parent: R.parent(mp[cur]), message: slimMsg(R.msg(mp[cur])) };
    cur = R.parent(mp[cur]);
  }
  return {
    conversation_id: d.conversation_id || d.id,
    id: d.id,
    title: d.title,
    create_time: d.create_time,
    update_time: d.update_time,
    gizmo_id: d.gizmo_id,
    current_node: R.current(d),
    mapping: out,
  };
};
window.__gptSlim = slim;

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
window.__gptSelfTest = async () => {
  const checks = [];
  const add = (name, ok, detail, warn) => {
    checks.push({ name, ok: !!ok, detail: scrub(detail), level: warn ? 'warn' : 'stop' });
    return !!ok;
  };
  const out = () => ({ ok: checks.every((c) => c.ok || c.level === 'warn'), version: VERSION, checks, sample });
  let sample = null;
  if (!add('1 signed in (accessToken)', await auth(), H ? 'yes' : 'no accessToken (not signed in, or the site changed)')) return out();
  let r;
  try {
    r = await get(CFG.LIST(0));
  } catch (e) {
    add('2 list API answers', false, e.message);
    return out();
  }
  const items = CFG.list.items(r);
  if (
    !add(
      '2 first list page has chats',
      Array.isArray(items) && items.length > 0,
      Array.isArray(items) ? `${items.length} chats (server total ${r.total})` : `no items array but ${shape(r)}`,
    )
  )
    return out();
  const head = items.slice(0, 5);
  const badId = head.filter((c) => !CFG.ID_RE.test(String(CFG.list.id(c))));
  add('3 chat ID format', !badId.length, badId.length ? `not a UUID but ${shape(CFG.list.id(badId[0]))}` : 'UUID');
  const badTime = head.filter((c) => !okTime(CFG.list.updated(c)));
  add(
    '4 update time is plausible',
    !badTime.length,
    badTime.length ? `unexpected time field: ${shape(CFG.list.updated(badTime[0]))}` : String(CFG.list.updated(head[0])),
  );
  if (badId.length || badTime.length) return out();
  try {
    const s = await get(CFG.SIDEBAR);
    add(
      '5 project list (only affects project chats)',
      Array.isArray(s && s.items),
      Array.isArray(s && s.items) ? `${s.items.length} projects` : 'unexpected shape; use the official export for project chats',
      true,
    );
  } catch (e) {
    add('5 project list (only affects project chats)', false, e.message + '; use the official export for project chats', true);
  }
  const tried = []; // 「chat 1」= 清單上的第 1 篇，不寫標題
  let good = null;
  for (const c of items.slice(0, CFG.PROBE_CHATS)) {
    let x;
    try {
      x = chainOf(await get(CFG.READ(CFG.list.id(c))));
    } catch (e) {
      tried.push(`chat ${tried.length + 1}: ${e.message}`);
      continue;
    }
    const why = [];
    if (!x.ok) why.push(x.why);
    else {
      if (!x.userText) why.push('no user text');
      if (!x.botText) why.push('no reply text');
    }
    tried.push(`chat ${tried.length + 1}: ${why.length ? why.join(', ') : 'OK'}`);
    if (!why.length) {
      good = { c, x };
      break;
    }
    await sleep(1200);
  }
  add('6 one chat reads back complete', !!good, `tried ${tried.length}: ${tried.join(' | ')}`.slice(0, 400));
  if (good)
    sample = {
      id: String(CFG.list.id(good.c)).slice(0, 8),
      title: CFG.list.title(good.c),
      msgs: good.x.chain.length,
      first_user: R.text(good.x.user.find((m) => R.text(m).trim())).slice(0, 80),
      reply_head: R.text(good.x.bot.find((m) => R.text(m).trim())).slice(0, 120),
    };
  return out();
};

window.__gptReport = () => report('chatgpt_snippet.js', window.__gpt); // 可以公開貼的報告
window.__gpt = { status: 'running', log: [], done: 0, failed: [], todo: [], stop: false, cooldowns: 0, gizmoNames: {} };
(async () => {
  const S = window.__gpt;
  try {
    S.status = 'selftest';
    S.selftest = await window.__gptSelfTest();
    if (!S.selftest.ok) {
      S.status = 'error: self-test failed, stopped (see window.__gpt.selftest and "When the site changes" in references/sources.md)';
      return;
    }
    if (SELFTEST_ONLY) {
      S.status = 'selftest-passed';
      return;
    }
    S.status = 'listing';
    const list = new Map();
    // 1) 一般對話清單（不含封存的；封存的請用官方匯出補）
    for (let off = 0; ; off += 100) {
      const r = await get(CFG.LIST(off), S);
      const items = CFG.list.items(r);
      if (!Array.isArray(items)) throw new Error('the list has no items array (site change?)');
      items.forEach((c) =>
        list.set(CFG.list.id(c), {
          id: CFG.list.id(c),
          title: CFG.list.title(c),
          update_time: CFG.list.updated(c),
          gizmo_id: CFG.list.gizmo(c),
          _project_name: null,
        }),
      );
      if (items.length < 100) break;
      await sleep(800);
    }
    // 2) 專案：名稱一律從這裡來（實測：專案對話也都在上面的清單裡，這裡主要補專案名稱）
    try {
      const side = await get(CFG.SIDEBAR, S);
      for (const it of side.items || []) {
        const g = (it.gizmo && it.gizmo.gizmo) || it.gizmo || {};
        if (!g.id) continue;
        const gname = (g.display && g.display.name) || g.id;
        S.gizmoNames[g.id] = gname;
        let cursor = 0,
          pages = 0;
        while (cursor !== null && cursor !== undefined && pages < 50) {
          const r = await get(CFG.GIZMO_LIST(g.id, cursor), S);
          (r.items || []).forEach((c) =>
            list.set(c.id, { id: c.id, title: c.title, update_time: c.update_time, gizmo_id: g.id, _project_name: gname }),
          );
          if (!(r.items || []).length) break;
          cursor = r.cursor;
          pages++;
          await sleep(800);
        }
      }
    } catch (e) {
      S.log.push('project list skipped: ' + e.message);
    }
    for (const c of list.values()) if (!c._project_name && S.gizmoNames[c.gizmo_id]) c._project_name = S.gizmoNames[c.gizmo_id];
    S.total = list.size;
    // 3) 跟已上傳清單比對：沒傳過的 = NEW，更新時間比快照新的 = CHANGED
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
      S.status = `error: the list has only ${S.total} chats but ${S.known} were uploaded before; far too few, stopped (archived chats are not in the list, which can also cause this)`;
      return;
    }
    const badT = [...list.values()].filter((c) => !okTime(c.update_time)).length;
    if (badT > list.size * 0.05) {
      S.status = `error: the update time of ${badT} chats is unreadable, stopped (site change?)`;
      return;
    }
    const todo = [...list.values()].filter((c) => !(c.id.slice(0, 8) in k8) || tms(c.update_time) > Date.parse(k8[c.id.slice(0, 8)]));
    S.todo = todo.map((c) => [c.id.slice(0, 8), c.title, c.id.slice(0, 8) in k8 ? 'CHANGED' : 'NEW']);
    S.todoIds = todo.map((c) => c.id);
    const saved = {};
    (await idbAll()).forEach((x) => (saved[x.conversation_id] = x._list_update_ms));
    const queue = todo.filter((c) => !(c.id in saved) || tms(c.update_time) > saved[c.id]); // 上次跑到一半的不重抓
    S.resumed = todo.length - queue.length; // 進度：todo = done（已處理）= resumed（以前抓好的）+ fetched（這次抓到的）+ failed
    S.done = S.resumed;
    S.fetched = 0;
    // 4) 逐篇抓：驗證結構 → 瘦身 → 存；被限流就休息
    S.status = 'fetching';
    let broken = 0,
      streak = 0;
    for (let k = 0; k < queue.length; k++) {
      if (S.stop) {
        S.status = 'stopped (fetched chats are saved; run the same script again to continue)';
        return;
      }
      const c = queue[k];
      S.limited = false;
      try {
        const d = await get(CFG.READ(c.id), S);
        const x = chainOf(d);
        if (!x.ok) {
          broken++;
          S.failed.push([c.id.slice(0, 8), c.title, '[site change?] ' + x.why]);
        } else {
          const s = slim(d);
          s.conversation_id = s.conversation_id || c.id;
          s._project_name = c._project_name;
          s._list_update_ms = tms(c.update_time);
          if (!s.gizmo_id) s.gizmo_id = c.gizmo_id;
          s._packed = null;
          await idbPut(s);
          S.fetched++;
        }
      } catch (e) {
        S.failed.push([c.id.slice(0, 8), c.title, e.message]);
      }
      S.done++;
      streak = S.limited ? streak + 1 : 0;
      if (streak >= CFG.STREAK) {
        if (S.cooldowns >= CFG.MAX_COOLDOWNS) {
          S.status = `paused-429: still rate-limited after ${CFG.MAX_COOLDOWNS} rests, stopped for now (fetched chats are saved)`;
          return;
        }
        S.cooldowns++;
        streak = 0;
        S.status = `cooldown ${S.cooldowns}: rate-limited, resting ${CFG.COOLDOWN_MS / 60000} minutes (since ${new Date().toLocaleTimeString()})`;
        S.failed = S.failed.filter((f) => !/retries used up/.test(f[2])); // 因限流失敗的，休息後補抓
        await sleep(CFG.COOLDOWN_MS);
        S.status = 'fetching';
        const have = new Set((await idbAll()).map((x) => x.conversation_id));
        const again = queue
          .slice(0, k + 1)
          .filter((q, i, all) => all.indexOf(q) === i && !have.has(q.id) && !S.failed.some((f) => f[0] === q.id.slice(0, 8)));
        queue.splice(k + 1, 0, ...again);
        S.done -= again.length; // 會再抓一次，先不算處理過
      }
      await sleep(CFG.PACE_MS);
    }
    if (broken >= 2)
      S.status = `error: the structure of ${broken} chats is unreadable (mapping / current_node changed?); do not upload yet`;
    else if (todo.length >= 10 && S.failed.length > todo.length / 5)
      S.status = `error: ${S.failed.length} of ${todo.length} chats failed, too many; do not upload yet`;
    else S.status = 'done';
  } catch (e) {
    S.status = 'error: ' + e.message;
  }
})();

// ===== 打包與搬運 =====
// 預設只打包「還沒搬走」的（_packed 是空的）；{ all: true } 打包這次 todo 的全部。
// 打包只是「待確認」：組回、比對 SHA256 成功後，才呼叫 __gptMarkPacked(tag) 記成已搬走。
const gptRecords = async (opt = {}) => {
  const all = await idbAll();
  if (opt.all) {
    const want = new Set(window.__gpt.todoIds || []);
    return all.filter((x) => want.has(x.conversation_id));
  }
  return all.filter((x) => !x._packed);
};
window.__gptPackAll = async (opt = {}) => {
  const recs = await gptRecords(opt);
  const json = JSON.stringify(recs);
  const gz = await new Response(new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  const u8 = new Uint8Array(gz);
  let bin = '';
  for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  window.__gptB64 = btoa(bin);
  window.__gptTag = 'gpt-' + new Date().toISOString().replace(/\D/g, '').slice(0, 14);
  window.__gptPendingIds = recs.map((x) => x.conversation_id);
  return {
    chats: recs.length,
    chars: json.length,
    b64: window.__gptB64.length,
    chunks: Math.ceil(window.__gptB64.length / CFG.CHUNK),
    tag: window.__gptTag,
  };
};
window.__gptChunk = (i) => {
  const c = 'CHUNK:' + window.__gptTag + ':' + i + '|' + window.__gptB64.slice(i * CFG.CHUNK, (i + 1) * CFG.CHUNK);
  return c.length < CFG.PAD_TO ? c + '#PAD' + '#'.repeat(CFG.PAD_TO - c.length) : c; // 太短的段不會被存成檔案
};
window.__gptMarkPacked = async (tag) => {
  if (tag !== window.__gptTag) return `wrong tag (the current package is ${window.__gptTag}); nothing marked`;
  const want = new Set(window.__gptPendingIds || []);
  let n = 0;
  for (const x of await idbAll())
    if (want.has(x.conversation_id)) {
      x._packed = tag;
      await idbPut(x);
      n++;
    }
  return `marked ${n} chats as ${tag}`;
};
window.__gptDownload = async (opt = {}) => {
  const name = `chatgpt_sync_${new Date().toISOString().slice(0, 10).replace(/-/g, '')}.json`;
  const all = await gptRecords(opt);
  window.__gpt.downloadedChats = all.length;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(all)], { type: 'application/json' }));
  a.download = name;
  a.click();
  return name;
};
// AUTO_DOWNLOAD：等跑完（done，或 ChatGPT 限流暫停 paused）就自己下載；error 一律不下載（鐵則：寧可停下）
// v1.5：{ all: true } = 這次 todo 的全部；以前沒帶，沒標記「已搬走」的舊對話每次都會跟著一起下載
if (AUTO_DOWNLOAD && !SELFTEST_ONLY)
  (async () => {
    while (!/^(done|error|paused)/.test(String(window.__gpt.status))) await new Promise((r) => setTimeout(r, 3000));
    if (/^(done|paused)/.test(window.__gpt.status)) {
      window.__gpt.downloaded = await window.__gptDownload({ all: true });
      console.log('[sync] downloaded', window.__gpt.downloaded);
    } else console.warn('[sync] NOT downloaded:', window.__gpt.status);
  })();
'started v' + VERSION + ': self-test first, then poll window.__gpt.status / done / todo.length / failed / cooldowns';
