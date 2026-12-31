// 在 gemini.google.com 頁面執行（內建瀏覽器的 javascript 工具），整段包在 { } 裡送出。版本見下方 const VERSION（自我檢查和啟動訊息都用它）。訊息一律英文（給各國使用者和 agent 看）
// 只抓 NEW + CHANGED。每篇讀完立刻存進瀏覽器的 IndexedDB（gemSync），頁面重整或卡死也不會掉資料，重跑會接續。
// 用的是 Gemini 網頁內部 RPC，不是公開 API，Google 改版可能失效。
// v2.1：正式抓之前一定先跑自我檢查（window.__gemSelfTest），任何一項不過就停，不會「默默抓到 0 篇」。
// v2.2：自我檢查改成「前幾篇裡找到 1 篇完整問答就算過」（避免最新一篇剛好是空白或只傳圖片），
//       並加驗「畫面上那個回答的指標 t[3][3]」和「Canvas 欄位 c[30]」；正式跑時也統計這兩種異常。
// v2.3：最後一段太短會補 '#PAD###…'，確保工具把它存成檔案（collect_chunks.py 1.2 會切掉）。
// v2.5（2026-12-14 實測）：清單改成三種方式都翻一次再合併。原本只用「釘選」「一般」兩種，會漏掉兩類對話：
//       (1) Gemini 新型對話（清單欄位 c[21] 含 remy_actor），只出現在網頁新版側邊欄用的「全部最近對話」清單
//       (2)「一般」清單翻頁時整段跳過（作者帳號漏了 46 篇 2026-02~03 的對話，從沒同步過；之前「清單篇數浮動」也是它）
//       合併後同一篇只算一次；window.__gem.listCounts 會列出每種方式各抓到幾篇。
//       同一天實測：清單翻頁會隨機提早結束（同樣的參數，三次分別回 1000、948、700 篇），所以一輪不夠：
//       重複翻到「不再變多」而且「已上傳過的對話至少 98% 都在清單裡」為止，最多 LIST_PASSES 輪。
//       window.__gem.listPasses 記每輪合併後的篇數；known_missing 是最後仍不在清單裡的已上傳對話數。
// 把 SELFTEST_ONLY 改成 true，就只跑自我檢查，不抓資料。

const VERSION = '2.8'; // 唯一的版本號：自我檢查回報的 version、最後的 started 訊息都從這裡來
const SELFTEST_ONLY = false;
// v2.4：AUTO_DOWNLOAD = true 時，跑完會自己把結果下載成檔案（存到瀏覽器的下載資料夾）。
// 給「不能分段回傳」的平台（Antigravity、ChatGPT Work…）或使用者自己貼到 DevTools Console 時用。
// claude_sync.py snippet <來源> --auto-download 會產生填好 KNOWN、打開這個開關的版本。
const AUTO_DOWNLOAD = false;
const KNOWN = {/* 用 python claude_sync.py snippet <來源> 產生填好的版本；手動時貼上 python gemini_sync.py known 的輸出 */};

// ===== 改版時只改這一區：RPC 代號、參數格式、回傳欄位位置（實測 2026-12-08）=====
const CFG = {
  ENDPOINT: '/_/BardChatUi/data/batchexecute',
  TOKENS: { at: 'SNlM0e', bl: 'cfb2h', sid: 'FdrFJe' }, // window.WIZ_global_data 裡的變數名稱
  LIST_RPC: 'MaZiqc', // 對話清單
  READ_RPC: 'hNvQHb', // 讀一篇
  listPayload: (tok, filter) => [100, tok, filter], // 每頁 100
  readPayload: (id, tok) => [id, 1000, tok, 1, [0], [4], null, 1], // 一次最多 100 回合，有 token 就往更舊的翻
  LIST_MODES: [
    // v2.5：三種都翻，合併（篩選條件第 1 欄 = 釘選、第 10 欄 = 全部最近）
    ['recent', [null, null, 1, null, null, null, null, null, null, 1]], // 網頁新版側邊欄用的，含新型對話
    ['pinned', [1, null, 1]],
    ['unpinned', [0, null, 1]],
  ],
  list: {
    // 清單回傳 r，每篇 c
    items: (r) => (r && r[2]) || [],
    next: (r) => (r && r[1]) || null,
    id: (c) => c[0],
    title: (c) => c[1],
    pinned: (c) => !!c[2],
    ts: (c) => c[5],
    gem: (c) => c[7] || null,
  },
  read: {
    // 讀一篇回傳 r，每回合 t（由新到舊），候選回答 c
    turns: (r) => (r && r[0]) || [],
    next: (r) => (r && r[1]) || null,
    user: (t) => (t[2] && t[2][0]) || [], // u[0] = 使用者文字、u[4] = 附件
    cands: (t) => (t[3] && t[3][0]) || [],
    chosen: (t) => t[3] && t[3][3], // 畫面上顯示的是 chosen 那個候選
    time: (t) => (t[4] ? t[4][0] : null),
    reply: (c) => (c[1] && c[1][0]) || '',
    canvas: (c) => (Array.isArray(c[30]) ? c[30] : []), // Canvas：d[0] 檔名、d[2] 標題、d[32][2] 全文
    chips: (c) => (c[12] && c[12][0] && c[12][0]['57']) || [], // Canvas 晶片
  },
  ID_RE: /^c_[0-9a-f]{16}$/,
  CANVAS_MARK: /googleusercontent\.com\/immersive_entry_chip\/\d+/, // 回答裡出現這個 = 這回合有 Canvas
  PROBE_CHATS: 5, // 自我檢查最多試讀幾篇
  MIN_SEC: Date.UTC(2023, 0, 1) / 1000, // 時間合理範圍的下限（Gemini/Bard 之前不會有對話）
  LIST_PASSES: 5, // v2.5：清單最多重翻幾輪（翻頁會隨機提早結束）
  KNOWN_COVER: 0.98, // v2.5：已上傳的對話至少這麼多比例出現在清單裡，才算清單抓完整
  MIN_RATIO: 0.5, // 清單篇數 < 已上傳篇數 × 0.5 就停（正常浮動實測 647↔747）
};
// ===== 以上 =====

const idb = () =>
  new Promise((ok, no) => {
    const r = indexedDB.open('gemSync', 1);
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
const W = () => window.WIZ_global_data || {};
const okSec = (s) => typeof s === 'number' && s >= CFG.MIN_SEC && s <= Date.now() / 1000 + 2 * 86400;
const ms = (ts) => (Array.isArray(ts) && typeof ts[0] === 'number' ? ts[0] * 1000 + Math.floor((ts[1] || 0) / 1e6) : NaN);

const rpc = async (id, payload, log) => {
  const w = W();
  for (let i = 0; i < 5; i++) {
    const q = new URLSearchParams({
      rpcids: id,
      'source-path': '/app',
      bl: w[CFG.TOKENS.bl],
      'f.sid': w[CFG.TOKENS.sid],
      hl: 'zh-TW',
      _reqid: String(Math.floor(Math.random() * 900000) + 100000),
      rt: 'c',
    });
    const body = new URLSearchParams({ 'f.req': JSON.stringify([[[id, JSON.stringify(payload), null, 'generic']]]), at: w[CFG.TOKENS.at] });
    const r = await fetch(CFG.ENDPOINT + '?' + q, {
      method: 'POST',
      body,
      headers: { 'content-type': 'application/x-www-form-urlencoded;charset=UTF-8' },
    });
    if (r.status === 429 || r.status >= 500) {
      log && log.push(`${r.status} retrying ${id}`);
      await sleep(15000 * (i + 1));
      continue;
    }
    if (r.status >= 400) throw new Error(`${id} answered HTTP ${r.status} (site change, or sign-in expired)`);
    const t = await r.text();
    for (const line of t.split('\n')) {
      if (!line.startsWith('[["wrb.fr"')) continue;
      const hit = JSON.parse(line).find((x) => x[0] === 'wrb.fr' && x[1] === id);
      if (hit) return hit[2] ? JSON.parse(hit[2]) : null;
    }
    await sleep(5000 * (i + 1));
  }
  throw new Error('retries used up: ' + id + ' (not found in the response; site change?)');
};

// Canvas 的 HTML 在頁面裡先轉成純文字（DOMParser 被 TrustedTypes 擋，所以用 regex）
const strip = (h) =>
  !/^\s*<(!doctype|html)/i.test(h)
    ? h
    : h
        .replace(/<(style|script|svg|head)\b[\s\S]*?<\/\1>/gi, '')
        .replace(/<br\s*\/?>/gi, '\n')
        .replace(/<\/(p|div|li|tr|h\d|section|article|table|pre|ul|ol)>/gi, '\n')
        .replace(/<li[^>]*>/gi, '- ')
        .replace(/<h([1-3])[^>]*>/gi, (m, n) => '#'.repeat(+n) + ' ')
        .replace(/<t[dh][^>]*>/gi, ' | ')
        .replace(/<[^>]+>/g, '')
        .replace(/&nbsp;/g, ' ')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>')
        .replace(/&quot;/g, '"')
        .replace(/&#39;/g, "'")
        .replace(/&amp;/g, '&')
        .replace(/[ \t]+/g, ' ')
        .replace(/\n[ \t]+/g, '\n')
        .replace(/\n{3,}/g, '\n\n')
        .trim();
const longest = (x) => {
  let best = '';
  const walk = (y) => {
    if (typeof y === 'string') {
      if (y.length > best.length && !/^https?:\/\//.test(y)) best = y;
    } else if (Array.isArray(y)) y.forEach(walk);
  };
  walk(x);
  return best;
};
const R = CFG.read;
// an = 異常統計：chosenMiss = 找不到畫面上那個回答（會退回第一個候選）；canvasMiss = 回答提到 Canvas 但 c[30] 是空的
const extract = (turns, an) =>
  turns
    .slice()
    .reverse()
    .map((t) => {
      const u = R.user(t);
      const files = [];
      try {
        (u[4] || []).forEach((a) => ((a && a[4]) || []).forEach((f) => f && f[2] && files.push(f[2])));
      } catch (e) {}
      const cands = R.cands(t);
      const hit = cands.find((x) => x && x[0] === R.chosen(t));
      const c = hit || cands[0] || [];
      if (an && cands.length) {
        an.turns++;
        if (!hit) an.chosenMiss++;
      }
      const chips = [];
      try {
        R.chips(c).forEach((x) => chips.push({ url: x[0][0], file: x[1], title: x[3] }));
      } catch (e) {}
      const canv = [];
      R.canvas(c).forEach((d) => {
        if (Array.isArray(d)) {
          const raw = d[32] && typeof d[32][2] === 'string' ? d[32][2] : longest(d);
          const s = strip(raw);
          canv.push({ file: d[0], title: d[2], content: s, plain: s !== raw });
        }
      });
      if (an && CFG.CANVAS_MARK.test(String(R.reply(c)))) {
        an.marks++;
        if (!canv.length) an.canvasMiss++;
      }
      return {
        time: R.time(t),
        user: typeof u[0] === 'string' ? u[0] : '',
        files,
        reply: typeof R.reply(c) === 'string' ? R.reply(c) : '',
        chips,
        canv,
      };
    });
const newAn = () => ({ turns: 0, chosenMiss: 0, marks: 0, canvasMiss: 0 });
const readAll = async (id, log) => {
  let raw = [],
    tok = null,
    pages = 0;
  do {
    const r = await rpc(CFG.READ_RPC, CFG.readPayload(id, tok), log);
    raw = raw.concat(R.turns(r));
    tok = R.next(r);
    pages++;
    if (tok) await sleep(1000);
  } while (tok && pages < 30);
  const an = newAn();
  return { turns: extract(raw, an), more: !!tok, an };
};
const hasText = (turns) => turns.some((t) => (t.user || '').trim() || (t.reply || '').trim() || t.canv.length);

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

// ===== 自我檢查：任何一項不過，ok = false =====
window.__gemSelfTest = async () => {
  const checks = [];
  const add = (name, ok, detail) => {
    checks.push({ name, ok: !!ok, detail: scrub(detail) });
    return !!ok;
  };
  const out = () => ({ ok: checks.every((c) => c.ok), version: VERSION, checks, sample });
  let sample = null;
  const w = W();
  const miss = Object.entries(CFG.TOKENS)
    .filter(([, k]) => !w[k])
    .map(([n, k]) => `${n}=${k}`);
  if (
    !add(
      '1 sign-in variables',
      !miss.length,
      miss.length ? `missing ${miss.join(', ')} (not signed in, or Google renamed them)` : 'all three found',
    )
  )
    return out();
  let items = [];
  try {
    for (const [, f] of CFG.LIST_MODES) {
      items = CFG.list.items(await rpc(CFG.LIST_RPC, CFG.listPayload(null, f)));
      if (items.length) break;
    }
  } catch (e) {
    add('2 list RPC answers', false, e.message);
    return out();
  }
  if (!add('2 first list page has chats', items.length > 0, `${items.length} chats`)) return out();
  const head = items.slice(0, 5);
  const badId = head.filter((c) => !CFG.ID_RE.test(String(CFG.list.id(c))));
  add(
    '3 chat ID format',
    !badId.length,
    badId.length ? `not c_ + 16 hex digits but ${shape(CFG.list.id(badId[0]))}` : 'c_ + 16 hex digits',
  );
  const badTitle = head.filter((c) => typeof CFG.list.title(c) !== 'string');
  add(
    '4 title is text',
    !badTitle.length,
    badTitle.length ? `not text but ${shape(CFG.list.title(badTitle[0]))}` : shape(CFG.list.title(head[0])),
  );
  const badTs = head.filter((c) => !okSec((CFG.list.ts(c) || [])[0]));
  add(
    '5 time is plausible',
    !badTs.length,
    badTs.length ? `unexpected time field: ${shape(CFG.list.ts(badTs[0]))}` : new Date(ms(CFG.list.ts(head[0]))).toISOString(),
  );
  if (badId.length) return out();
  // 讀一篇：前幾篇（不在 Gemini 原生筆記本的）逐篇試，找到 1 篇「有回合、有使用者文字、有回答、時間合理」就算過。
  // 最新一篇可能剛好是空白或只傳圖片（實測 746 篇裡有 7 篇沒有使用者文字），只看 1 篇會誤判停機。
  const pool = items
    .filter((c) => CFG.ID_RE.test(String(CFG.list.id(c))) && !String(CFG.list.gem(c) || '').startsWith('notebooks/'))
    .slice(0, CFG.PROBE_CHATS);
  const tried = []; // 「chat 1」= 清單上的第 1 篇，不寫標題
  const an = newAn();
  let good = null;
  for (const c of pool) {
    let x;
    try {
      x = await readAll(CFG.list.id(c));
    } catch (e) {
      tried.push(`chat ${tried.length + 1}: ${e.message}`);
      continue;
    }
    an.turns += x.an.turns;
    an.chosenMiss += x.an.chosenMiss;
    an.marks += x.an.marks;
    an.canvasMiss += x.an.canvasMiss;
    const t = x.turns;
    const why = [];
    if (!t.length) why.push('0 turns');
    if (!t.some((z) => (z.user || '').trim())) why.push('no user text');
    if (!t.some((z) => (z.reply || '').trim() || z.canv.length)) why.push('no reply text');
    if (!(t.every((z) => z.time == null || okSec(z.time)) && t.some((z) => okSec(z.time)))) why.push('implausible turn times');
    tried.push(`chat ${tried.length + 1}: ${why.length ? why.join(', ') : 'OK'}`);
    if (!why.length) {
      good = { c, t };
      break;
    }
  }
  add('6-9 one chat reads back complete', !!good, `tried ${tried.length}: ${tried.join(' | ')}`.slice(0, 400));
  if (good) {
    const first = good.t.find((z) => (z.user || '').trim()) || {};
    const rep = good.t.find((z) => (z.reply || '').trim()) || {};
    sample = {
      id: CFG.list.id(good.c),
      title: CFG.list.title(good.c),
      turns: good.t.length,
      first_user: (first.user || '').slice(0, 80),
      reply_head: (rep.reply || '').slice(0, 120),
    };
  }
  // 10：畫面上那個回答的指標 t[3][3] 要對得到候選清單（實測 416/416 回合都對得到）。對不到時程式會默默退回第一個候選。
  add(
    '10 shown-reply pointer t[3][3]',
    an.turns > 0 && an.chosenMiss === 0,
    an.turns ? `${an.turns - an.chosenMiss}/${an.turns} turns match` : 'no turns to check',
  );
  // 11：回答裡有 Canvas 標記，c[30] 就不能是空的（實測 22/22 對得上）。試讀的幾篇剛好沒有 Canvas 時略過，正式跑時再驗。
  add(
    '11 Canvas field c[30]',
    an.canvasMiss === 0,
    an.marks
      ? `${an.marks - an.canvasMiss}/${an.marks} Canvas documents readable`
      : 'no Canvas in the chats tried; checked again during the run',
  );
  return out();
};

window.__gemReport = () => report('gemini_snippet.js', window.__gem); // 可以公開貼的報告
window.__gem = { status: 'running', log: [], done: 0, failed: [], todo: [], skipped_notebook: [] };
(async () => {
  const S = window.__gem;
  try {
    S.status = 'selftest';
    S.selftest = await window.__gemSelfTest();
    if (!S.selftest.ok) {
      S.status = 'error: self-test failed, stopped (see window.__gem.selftest and "When the site changes" in references/sources.md)';
      return;
    }
    if (SELFTEST_ONLY) {
      S.status = 'selftest-passed';
      return;
    }
    S.status = 'running';
    const list = new Map();
    S.listCounts = {};
    S.listPasses = [];
    const knownIds = new Set();
    for (const ids of Object.values(KNOWN))
      ids
        .split(' ')
        .filter(Boolean)
        .forEach((i) => knownIds.add(i));
    for (let pass = 1; pass <= CFG.LIST_PASSES; pass++) {
      const before = list.size;
      for (const [name, filter] of CFG.LIST_MODES) {
        let tok = null,
          pages = 0,
          n = 0;
        do {
          const r = await rpc(CFG.LIST_RPC, CFG.listPayload(tok, filter), S.log);
          CFG.list.items(r).forEach((c) => {
            const id = CFG.list.id(c);
            n++;
            const ts = CFG.list.ts(c);
            const prev = list.get(id);
            if (!prev || ms(ts) > ms(prev.ts))
              list.set(id, {
                id,
                title: CFG.list.title(c),
                pinned: CFG.list.pinned(c) || (prev ? prev.pinned : false),
                ts,
                gem: CFG.list.gem(c) || (prev ? prev.gem : null),
              });
          });
          tok = CFG.list.next(r);
          pages++;
          await sleep(500);
        } while (tok && pages < 50);
        S.listCounts[name] = Math.max(S.listCounts[name] || 0, n);
      }
      const covered = knownIds.size ? [...knownIds].filter((i) => list.has(i)).length / knownIds.size : 1;
      S.listPasses.push(list.size);
      S.known_missing = [...knownIds].filter((i) => !list.has(i)).length;
      if (list.size === before && covered >= CFG.KNOWN_COVER) break; // 不再變多、已知的也都在：清單完整
    }
    if (knownIds.size && S.known_missing > knownIds.size * (1 - CFG.KNOWN_COVER))
      S.log.push(
        `after ${S.listPasses.length} passes, ${S.known_missing} uploaded chats are still not in the list (deleted, or the list is incomplete)`,
      );
    S.total = list.size;
    const known = {};
    for (const [snap, ids] of Object.entries(KNOWN))
      ids
        .split(' ')
        .filter(Boolean)
        .forEach((i) => (known[i] = Date.parse(snap)));
    S.known = Object.keys(known).length;
    // 清單篇數防呆：比已上傳的少一半以上，或時間欄位算不出來，就停
    if (S.total === 0) {
      S.status = 'error: the chat list is empty, stopped (site change?)';
      return;
    }
    if (S.known && S.total < S.known * CFG.MIN_RATIO) {
      S.status = `error: the list has only ${S.total} chats but ${S.known} were uploaded before; far too few, stopped (site change, or an incomplete list)`;
      return;
    }
    const badTs = [...list.values()].filter((c) => Number.isNaN(ms(c.ts))).length;
    if (badTs > list.size * 0.05) {
      S.status = `error: the time field of ${badTs} chats is unreadable, stopped (site change?)`;
      return;
    }
    const saved = {};
    (await idbAll()).forEach((x) => (saved[x.id] = ms(x.ts)));
    let todo = [...list.values()].filter((c) => !(c.id in known) || ms(c.ts) > known[c.id]);
    S.skipped_notebook = todo.filter((c) => String(c.gem || '').startsWith('notebooks/')).map((c) => c.title); // 已在 Gemini 筆記本裡：原生同步，不重複
    todo = todo.filter((c) => !String(c.gem || '').startsWith('notebooks/'));
    S.todo = todo.map((c) => [c.id, c.title, c.id in known ? 'CHANGED' : 'NEW']);
    S.todoIds = todo.map((c) => c.id);
    const queue = todo.filter((c) => !(c.id in saved) || ms(c.ts) > saved[c.id]); // 上次跑到一半的，已存好的不重抓
    S.resumed = todo.length - queue.length; // 進度：todo = done（已處理）= resumed（以前抓好的）+ fetched（這次抓到的）+ failed
    S.done = S.resumed;
    S.fetched = 0;
    S.anomaly = { ...newAn(), canvasMissChats: [] };
    const worker = async () => {
      while (queue.length) {
        const c = queue.shift();
        try {
          let x = await readAll(c.id, S.log);
          if (!hasText(x.turns) || x.an.canvasMiss) {
            await sleep(4000);
            x = await readAll(c.id, S.log);
          } // 空的或 Canvas 對不上：重讀一次
          const A = S.anomaly;
          A.turns += x.an.turns;
          A.chosenMiss += x.an.chosenMiss;
          A.marks += x.an.marks;
          A.canvasMiss += x.an.canvasMiss;
          if (!x.turns.length) S.failed.push([c.id, c.title, 'nothing readable']);
          else if (!hasText(x.turns)) S.failed.push([c.id, c.title, `${x.turns.length} turns but no text at all (site change?)`]);
          else if (x.an.canvasMiss) {
            A.canvasMissChats.push(c.title);
            S.failed.push([
              c.id,
              c.title,
              `[site change?] the replies mention ${x.an.marks} Canvas documents, ${x.an.canvasMiss} of them unreadable`,
            ]);
          } else {
            await idbPut({ ...c, more: x.more, turns: x.turns });
            S.fetched++;
          }
        } catch (e) {
          S.failed.push([c.id, c.title, e.message]);
        }
        S.done++;
        await sleep(800);
      }
    };
    await Promise.all([worker(), worker()]); // 兩條同時讀，實測 0 次 429
    // 失敗太多也算異常：超過 1/5 就標示出來，不要當成正常完成
    const A = S.anomaly;
    if (todo.length >= 10 && S.failed.length > todo.length / 5)
      S.status = `error: ${S.failed.length} of ${todo.length} chats failed, too many (site change?); do not upload yet`;
    else if (A.turns && A.chosenMiss > A.turns * 0.05)
      S.status = `error: ${A.chosenMiss} of ${A.turns} turns do not match the shown reply (t[3][3] changed?); do not upload yet`;
    else if (A.canvasMissChats.length)
      S.status = `error: the Canvas of ${A.canvasMissChats.length} chats is unreadable (c[30] changed?); do not upload yet; see [site change?] in failed`;
    else S.status = 'done';
  } catch (e) {
    S.status = 'error: ' + e.message;
  }
})();

// 打包：只包這次 todo 的對話 → gzip → base64，切成 240,000 字一段（遠端工具單次輸出上限約 262KB）
window.__gemPackAll = async () => {
  const want = new Set(window.__gem.todoIds || []);
  const all = (await idbAll()).filter((x) => want.has(x.id));
  const json = JSON.stringify({ total: all.length, data: all });
  const gz = await new Response(new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  const u8 = new Uint8Array(gz);
  let bin = '';
  for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  window.__gemB64 = btoa(bin);
  window.__CH = 240000;
  window.__gemTag = 'gem-' + new Date().toISOString().replace(/\D/g, '').slice(0, 14); // 批次標籤：避免跟之前的分段混在一起
  return {
    chats: all.length,
    chars: json.length,
    b64: window.__gemB64.length,
    chunks: Math.ceil(window.__gemB64.length / window.__CH),
    tag: window.__gemTag,
  };
};
window.__gemChunk = (i) => {
  const c = 'CHUNK:' + window.__gemTag + ':' + i + '|' + window.__gemB64.slice(i * window.__CH, (i + 1) * window.__CH);
  return c.length < 200000 ? c + '#PAD' + '#'.repeat(200000 - c.length) : c; // 太短的段工具會直接顯示、不存檔；補 #PAD（collect_chunks.py 1.2 會切掉）
};
// v2.4：Gemini 也能直接下載（格式跟 __gemPackAll 一樣是 {total, data}，gemini_sync.py import 直接吃）
window.__gemDownload = async () => {
  const want = new Set(window.__gem.todoIds || []);
  const all = (await idbAll()).filter((x) => want.has(x.id));
  window.__gem.downloadedChats = all.length;
  const name = `gemini_sync_${new Date().toISOString().slice(0, 10).replace(/-/g, '')}.json`;
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify({ total: all.length, data: all })], { type: 'application/json' }));
  a.download = name;
  a.click();
  return name;
};
// AUTO_DOWNLOAD：等跑完（done，或 ChatGPT 限流暫停 paused）就自己下載；error 一律不下載（鐵則：寧可停下）
if (AUTO_DOWNLOAD && !SELFTEST_ONLY)
  (async () => {
    while (!/^(done|error|paused)/.test(String(window.__gem.status))) await new Promise((r) => setTimeout(r, 3000));
    if (/^(done|paused)/.test(window.__gem.status)) {
      window.__gem.downloaded = await window.__gemDownload();
      console.log('[sync] downloaded', window.__gem.downloaded);
    } else console.warn('[sync] NOT downloaded:', window.__gem.status);
  })();
'started v' + VERSION + ': self-test first, then poll window.__gem.status / done / todo.length / failed / selftest';
