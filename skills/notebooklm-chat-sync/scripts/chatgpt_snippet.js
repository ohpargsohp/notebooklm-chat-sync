// 在 chatgpt.com 頁面執行（內建瀏覽器或 Claude in Chrome 的 javascript 工具），整段包在 { } 裡送出。VERSION 1.1
// 只抓「新的」和「有更新的」ChatGPT 對話，背景執行，進度放在 window.__gpt。
// v1.1：每篇存進 IndexedDB（gptSync）、正式抓之前先自我檢查、打包分段回傳（內建瀏覽器不能下載）；
//       用 Chrome 時也可以改呼叫 window.__gptDownload() 直接下載。輸出給 chatgpt_sync.py import。
// 用的是 chatgpt.com 網頁自己的 API（不是公開 API），改版可能失效。真實帳號未實測，第一次先小量跑。
// 把 SELFTEST_ONLY 改成 true，就只跑自我檢查，不抓資料。

const SELFTEST_ONLY = false;
const KNOWN = {/* 貼上 python chatgpt_sync.py known 的輸出 */};

// ===== 改版時只改這一區 =====
const CFG = {
  SESSION: '/api/auth/session', token: s => s && s.accessToken,
  LIST: off => `/backend-api/conversations?offset=${off}&limit=100&order=updated`,
  READ: id => `/backend-api/conversation/${id}`,
  SIDEBAR: '/backend-api/gizmos/snorlax/sidebar?conversations_per_gizmo=0',      // 專案清單（推論）
  GIZMO_LIST: (g, cursor) => `/backend-api/gizmos/${g}/conversations?cursor=${cursor}`,
  list: { items: r => r && r.items, id: c => c.id, title: c => c.title, updated: c => c.update_time, gizmo: c => c.gizmo_id },
  read: {
    mapping: d => d && d.mapping, current: d => d && d.current_node,            // 只收目前顯示的分支：從 current_node 往上找 parent
    msg: n => n && n.message, parent: n => n && n.parent,
    role: m => m && m.author && m.author.role,                                   // user / assistant / tool / system
    text: m => { const c = (m && m.content) || {}; const p = c.parts || []; return p.filter(x => typeof x === 'string').join('\n') || (typeof c.text === 'string' ? c.text : ''); },
  },
  ID_RE: /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
  MIN_TIME: Date.UTC(2022, 10, 1),   // ChatGPT 2022-11 上線
  MIN_RATIO: 0.5, PROBE_CHATS: 5,
};
// ===== 以上 =====

const idb = () => new Promise((ok, no) => { const r = indexedDB.open('gptSync', 1); r.onupgradeneeded = () => r.result.createObjectStore('chats', { keyPath: 'conversation_id' }); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
const idbAll = async () => { const db = await idb(); return new Promise(ok => { const q = db.transaction('chats').objectStore('chats').getAll(); q.onsuccess = () => ok(q.result); }); };
const idbPut = async v => { const db = await idb(); return new Promise((ok, no) => { const tx = db.transaction('chats', 'readwrite'); tx.objectStore('chats').put(v); tx.oncomplete = ok; tx.onerror = () => no(tx.error); }); };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const tms = t => typeof t === 'number' ? Math.floor(t * 1000) : Date.parse(t);   // update_time 可能是秒數或 ISO 字串
const okTime = t => { const v = tms(t); return !Number.isNaN(v) && v >= CFG.MIN_TIME && v <= Date.now() + 2 * 86400e3; };
let H = null;
const auth = async () => {
  const tok = CFG.token(await fetch(CFG.SESSION).then(r => r.json()).catch(() => null));
  if (!tok) return false;
  H = { Authorization: 'Bearer ' + tok };
  const acct = (document.cookie.match(/(?:^|; )_account=([^;]+)/) || [])[1];
  if (acct && acct !== 'personal') H['ChatGPT-Account-Id'] = decodeURIComponent(acct);   // 團隊工作區（推論）
  return true;
};
const get = async (url, log) => {
  for (let i = 0; i < 6; i++) {
    const r = await fetch(url, { headers: H });
    if (r.status === 429 || r.status >= 500) { log && log.push(`${r.status} 等待重試 ${url}`); await sleep(10000 * (i + 1)); continue; }
    if (!r.ok) throw new Error(`HTTP ${r.status} ${url}（可能登入過期或改版）`);
    return r.json();
  }
  throw new Error('重試用完 ' + url + '（一直 429 就隔幾小時再跑，或改走官方匯出）');
};
const R = CFG.read;
const chainOf = d => {
  const mp = R.mapping(d); if (!mp || typeof mp !== 'object') return { ok: false, why: 'mapping 不見了', chain: [] };
  let cur = mp[R.current(d)]; if (!cur) return { ok: false, why: '找不到目前顯示的分支（current_node）', chain: [] };
  const chain = []; let guard = 0;
  while (cur && guard++ < 10000) { const m = R.msg(cur); if (m) chain.unshift(m); cur = mp[R.parent(cur)]; }
  const user = chain.filter(m => R.role(m) === 'user'), bot = chain.filter(m => R.role(m) === 'assistant');
  return { ok: true, chain, user, bot, userText: user.some(m => R.text(m).trim()), botText: bot.some(m => R.text(m).trim()) };
};

// ===== 自我檢查 =====
window.__gptSelfTest = async () => {
  const checks = []; const add = (name, ok, detail, warn) => { checks.push({ name, ok: !!ok, detail, level: warn ? 'warn' : 'stop' }); return !!ok; };
  const out = () => ({ ok: checks.every(c => c.ok || c.level === 'warn'), version: '1.1', checks, sample });
  let sample = null;
  if (!add('1 登入（accessToken）', await auth(), H ? '有' : '拿不到 accessToken（沒登入或改版）')) return out();
  let r; try { r = await get(CFG.LIST(0)); } catch (e) { add('2 清單 API 有回應', false, e.message); return out(); }
  const items = CFG.list.items(r);
  if (!add('2 清單第一頁有資料', Array.isArray(items) && items.length > 0, Array.isArray(items) ? `${items.length} 篇（伺服器說總數 ${r.total}）` : `沒有 items 陣列：${JSON.stringify(r).slice(0, 80)}`)) return out();
  const head = items.slice(0, 5);
  const badId = head.filter(c => !CFG.ID_RE.test(String(CFG.list.id(c))));
  add('3 對話 ID 格式', !badId.length, badId.length ? `不是 UUID：${JSON.stringify(badId.map(CFG.list.id)).slice(0, 120)}` : `例：${String(CFG.list.id(head[0])).slice(0, 8)}…`);
  const badTime = head.filter(c => !okTime(CFG.list.updated(c)));
  add('4 更新時間合理', !badTime.length, badTime.length ? `時間欄位異常：${JSON.stringify(CFG.list.updated(badTime[0]))}` : String(CFG.list.updated(head[0])));
  if (badId.length || badTime.length) return out();
  try { const s = await get(CFG.SIDEBAR); add('5 專案清單（只影響專案對話）', Array.isArray(s && s.items), Array.isArray(s && s.items) ? `${s.items.length} 個` : '格式不同，專案對話改用官方匯出補', true); }
  catch (e) { add('5 專案清單（只影響專案對話）', false, e.message + '；專案對話改用官方匯出補', true); }
  const tried = []; let good = null;
  for (const c of items.slice(0, CFG.PROBE_CHATS)) {
    let x; try { x = chainOf(await get(CFG.READ(CFG.list.id(c)))); } catch (e) { tried.push(`${CFG.list.title(c)}：${e.message}`); continue; }
    const why = []; if (!x.ok) why.push(x.why); else { if (!x.userText) why.push('沒有使用者文字'); if (!x.botText) why.push('沒有回答文字'); }
    tried.push(`${CFG.list.title(c)}：${why.length ? why.join('、') : 'OK'}`);
    if (!why.length) { good = { c, x }; break; }
    await sleep(1200);
  }
  add('6 讀一篇有完整問答', !!good, `試了 ${tried.length} 篇｜${tried.join('｜')}`.slice(0, 400));
  if (good) sample = { id: String(CFG.list.id(good.c)).slice(0, 8), title: CFG.list.title(good.c), msgs: good.x.chain.length,
    first_user: R.text(good.x.user.find(m => R.text(m).trim())).slice(0, 80), reply_head: R.text(good.x.bot.find(m => R.text(m).trim())).slice(0, 120) };
  return out();
};

window.__gpt = { status: 'running', log: [], done: 0, failed: [], todo: [] };
(async () => {
  const S = window.__gpt;
  try {
    S.status = 'selftest';
    S.selftest = await window.__gptSelfTest();
    if (!S.selftest.ok) { S.status = 'error: 自我檢查失敗，停止（看 window.__gpt.selftest，照 SKILL.md「網頁改版時」處理）'; return; }
    if (SELFTEST_ONLY) { S.status = 'selftest-passed'; return; }
    S.status = 'running';
    const list = new Map();
    // 1) 一般對話清單（不含封存的；封存的請用官方匯出補）
    for (let off = 0; ; off += 100) {
      const r = await get(CFG.LIST(off), S.log); const items = CFG.list.items(r);
      if (!Array.isArray(items)) throw new Error('清單沒有 items 陣列（可能改版）');
      items.forEach(c => list.set(CFG.list.id(c), { id: CFG.list.id(c), title: CFG.list.title(c), update_time: CFG.list.updated(c), gizmo_id: CFG.list.gizmo(c), _project_name: null }));
      S.log.push(`清單 offset ${off}：${items.length} 筆（伺服器說總數 ${r.total}）`);
      if (items.length < 100) break;
      await sleep(800);
    }
    // 2) 專案裡的對話（推論：專案對話不一定出現在上面的清單；失敗就跳過，改用官方匯出補）
    try {
      const side = await get(CFG.SIDEBAR, S.log);
      for (const it of side.items || []) {
        const g = (it.gizmo && it.gizmo.gizmo) || it.gizmo || {};
        if (!g.id) continue;
        const gname = (g.display && g.display.name) || g.id;
        let cursor = 0, pages = 0;
        while (cursor !== null && cursor !== undefined && pages < 50) {
          const r = await get(CFG.GIZMO_LIST(g.id, cursor), S.log);
          (r.items || []).forEach(c => list.set(c.id, { id: c.id, title: c.title, update_time: c.update_time, gizmo_id: g.id, _project_name: gname }));
          if (!(r.items || []).length) break;
          cursor = r.cursor; pages++; await sleep(800);
        }
        S.log.push(`專案「${gname}」累計清單 ${list.size} 筆`);
      }
    } catch (e) { S.log.push('專案清單跳過：' + e.message); }
    S.total = list.size;
    // 3) 跟已上傳清單比對：沒傳過的 = NEW，更新時間比快照新的 = CHANGED
    const k8 = {}; for (const [snap, ids] of Object.entries(KNOWN)) ids.split(' ').filter(Boolean).forEach(i => k8[i] = snap);
    S.known = Object.keys(k8).length;
    if (S.total === 0) { S.status = 'error: 清單抓到 0 篇，停止（可能改版）'; return; }
    if (S.known && S.total < S.known * CFG.MIN_RATIO) { S.status = `error: 清單只有 ${S.total} 篇，已上傳過 ${S.known} 篇，少太多，停止（封存的對話不在清單裡，也可能是這個原因）`; return; }
    const badT = [...list.values()].filter(c => !okTime(c.update_time)).length;
    if (badT > list.size * 0.05) { S.status = `error: ${badT} 篇的更新時間讀不出來，停止（可能改版）`; return; }
    const todo = [...list.values()].filter(c => !(c.id.slice(0, 8) in k8) || tms(c.update_time) > Date.parse(k8[c.id.slice(0, 8)]));
    S.todo = todo.map(c => [c.id.slice(0, 8), c.title, (c.id.slice(0, 8) in k8) ? 'CHANGED' : 'NEW']);
    S.todoIds = todo.map(c => c.id);
    const saved = {}; (await idbAll()).forEach(x => saved[x.conversation_id] = x._list_update_ms);
    const queue = todo.filter(c => !(c.id in saved) || tms(c.update_time) > saved[c.id]);   // 上次跑到一半的不重抓
    S.resumed = todo.length - queue.length;
    // 4) 只抓待辦的完整內容（每份間隔 1.2 秒，避免 429）
    let broken = 0;
    for (const c of queue) {
      try {
        const d = await get(CFG.READ(c.id), S.log);
        const x = chainOf(d);
        if (!x.ok) { broken++; S.failed.push([c.id.slice(0, 8), c.title, '[改版?] ' + x.why]); }
        else {
          d.conversation_id = d.conversation_id || c.id; d._project_name = c._project_name; d._list_update_ms = tms(c.update_time);
          if (!d.gizmo_id) d.gizmo_id = c.gizmo_id;
          await idbPut(d);
        }
      } catch (e) { S.failed.push([c.id.slice(0, 8), c.title, e.message]); }
      S.done++; await sleep(1200);
    }
    if (broken >= 2) S.status = `error: ${broken} 篇的對話結構讀不出來（mapping / current_node 可能改版），先別上傳`;
    else if (todo.length >= 10 && S.failed.length > todo.length / 5) S.status = `error: ${S.failed.length}/${todo.length} 篇失敗，比例過高，先別上傳`;
    else S.status = 'done';
  } catch (e) { S.status = 'error: ' + e.message; }
})();

const gptRecords = async () => { const want = new Set(window.__gpt.todoIds || []); return (await idbAll()).filter(x => want.has(x.conversation_id)); };
// 打包：gzip → base64，切成 240,000 字一段。輸出是 list，chatgpt_sync.py import 直接吃。
window.__gptPackAll = async () => {
  const all = await gptRecords(); const json = JSON.stringify(all);
  const gz = await new Response(new Blob([json]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer();
  const u8 = new Uint8Array(gz); let bin = ''; for (let i = 0; i < u8.length; i += 0x8000) bin += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000));
  window.__gptB64 = btoa(bin); window.__CH = 240000; window.__gptTag = 'gpt-' + new Date().toISOString().replace(/\D/g, '').slice(0, 14);
  return { chats: all.length, chars: json.length, b64: window.__gptB64.length, chunks: Math.ceil(window.__gptB64.length / window.__CH), tag: window.__gptTag };
};
window.__gptChunk = i => 'CHUNK:' + window.__gptTag + ':' + i + '|' + window.__gptB64.slice(i * window.__CH, (i + 1) * window.__CH);
window.__gptDownload = async () => {
  const name = `chatgpt_sync_${new Date().toISOString().slice(0, 10).replace(/-/g, '')}.json`;
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(await gptRecords())], { type: 'application/json' }));
  a.download = name; a.click(); return name;
};
'started v1.1: 先自我檢查，再輪詢 window.__gpt.status / done / todo.length / failed / selftest';
